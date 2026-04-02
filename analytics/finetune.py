#!/usr/bin/env python3
"""
analytics/finetune.py

LoRA fine-tunes Phi-3.5 Mini Instruct on UNIT-7's synthetic training data.
Trains locally on GPU (4080 — 16GB VRAM, fits in fp16 comfortably).
Saves LoRA adapter, then optionally merges + pushes full model to HuggingFace Hub.

Run after generate_training_data.py.

Usage:
  python analytics/finetune.py
  python analytics/finetune.py --epochs 3 --batch-size 4
  python analytics/finetune.py --push-to-hub Oliphantaupe/unit7-phi35-mini
"""

import argparse
from pathlib import Path

import torch
from datasets import load_dataset
from peft import LoraConfig, TaskType, get_peft_model
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    DataCollatorForLanguageModeling,
    Trainer,
    TrainingArguments,
)

BASE_MODEL     = 'microsoft/Phi-3.5-mini-instruct'
DEFAULT_TRAIN  = 'data/training_data_train.jsonl'
DEFAULT_VAL    = 'data/training_data_val.jsonl'
DEFAULT_OUT    = 'models/unit7-phi35-mini'
DEFAULT_EPOCHS = 3
DEFAULT_BATCH  = 4    # gradient accumulation 8 → effective batch 32
GRAD_ACCUM     = 8
DEFAULT_LR     = 2e-4
MAX_LENGTH     = 192  # enough for the full prompt + 2-sentence observation

# LoRA config — target all projection layers in Phi-3.5's attention + MLP
LORA_CONFIG = LoraConfig(
    task_type=TaskType.CAUSAL_LM,
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    bias='none',
    target_modules=['qkv_proj', 'o_proj', 'gate_up_proj', 'down_proj'],
)


def tokenize(examples, tokenizer):
    out = tokenizer(
        examples['text'],
        truncation=True,
        max_length=MAX_LENGTH,
        padding='max_length',
    )
    out['labels'] = out['input_ids'].copy()
    return out


def main():
    parser = argparse.ArgumentParser(description='LoRA fine-tune Phi-3.5 Mini on UNIT-7 data')
    parser.add_argument('--train', default=DEFAULT_TRAIN)
    parser.add_argument('--val', default=DEFAULT_VAL)
    parser.add_argument('--output-dir', default=DEFAULT_OUT)
    parser.add_argument('--epochs', type=int, default=DEFAULT_EPOCHS)
    parser.add_argument('--batch-size', type=int, default=DEFAULT_BATCH)
    parser.add_argument('--lr', type=float, default=DEFAULT_LR)
    parser.add_argument('--push-to-hub', default=None,
                        help='HuggingFace Hub repo to push merged model to (e.g. Oliphantaupe/unit7-phi35-mini)')
    args = parser.parse_args()

    print(f'base model:  {BASE_MODEL}')
    print(f'train file:  {args.train}')
    print(f'val file:    {args.val}')
    print(f'output dir:  {args.output_dir}')
    print(f'epochs:      {args.epochs}')
    print(f'batch size:  {args.batch_size} (grad accum {GRAD_ACCUM} -> effective {args.batch_size * GRAD_ACCUM})')
    print(f'lr:          {args.lr}')
    print(f'lora r:      {LORA_CONFIG.r}  alpha: {LORA_CONFIG.lora_alpha}')
    print()

    if not torch.cuda.is_available():
        print('WARNING: no GPU detected — training will be very slow on CPU')

    # Load tokenizer
    print('loading tokenizer...')
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, trust_remote_code=True)
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = 'right'  # required for fp16 causal LM training

    # Load model in fp16
    print('loading base model in fp16...')
    model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL,
        torch_dtype=torch.float16,
        trust_remote_code=True,
        device_map='auto',
    )
    model.config.use_cache = False  # required for gradient checkpointing

    # Apply LoRA
    print('applying LoRA...')
    model = get_peft_model(model, LORA_CONFIG)
    model.enable_input_require_grads()  # required for gradient checkpointing with PEFT
    model.print_trainable_parameters()
    print()

    # Load dataset
    print('loading dataset...')
    dataset = load_dataset('json', data_files={
        'train': args.train,
        'validation': args.val,
    })
    print(f'  train: {len(dataset["train"])} examples')
    print(f'  val:   {len(dataset["validation"])} examples')

    # Tokenize
    print('tokenizing...')
    tokenized = dataset.map(
        lambda ex: tokenize(ex, tokenizer),
        batched=True,
        remove_columns=['text'],
    )

    data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)

    # Training args
    output_path = Path(args.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=str(output_path),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=GRAD_ACCUM,
        learning_rate=args.lr,
        warmup_ratio=0.05,
        weight_decay=0.01,
        eval_strategy='epoch',
        save_strategy='epoch',
        load_best_model_at_end=True,
        metric_for_best_model='eval_loss',
        logging_steps=50,
        fp16=True,
        gradient_checkpointing=True,
        optim='adamw_torch',
        dataloader_num_workers=2,
        report_to='none',
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized['train'],
        eval_dataset=tokenized['validation'],
        data_collator=data_collator,
        tokenizer=tokenizer,
    )

    print('\nstarting training...')
    trainer.train()

    # Save LoRA adapter
    adapter_path = output_path / 'lora_adapter'
    print(f'\nsaving LoRA adapter to {adapter_path}...')
    model.save_pretrained(str(adapter_path))
    tokenizer.save_pretrained(str(adapter_path))

    if args.push_to_hub:
        print(f'\nmerging LoRA weights into base model...')
        merged = model.merge_and_unload()

        print(f'pushing merged model to HuggingFace Hub: {args.push_to_hub}...')
        merged.push_to_hub(args.push_to_hub, private=True)
        tokenizer.push_to_hub(args.push_to_hub, private=True)
        print(f'model available at: https://huggingface.co/{args.push_to_hub}')

    print('\ndone.')
    print()
    print('to test locally:')
    print(f'  python -c "')
    print(f'  from transformers import pipeline')
    print(f'  p = pipeline(\'text-generation\', model=\'{args.output_dir}/lora_adapter\')')
    print(f'  print(p(\'### Post: when you finally understand\\n### Source: r/meirl\\n### UNIT-7:\\n\', max_new_tokens=60)[0][\'generated_text\'])')
    print(f'  "')
    if args.push_to_hub:
        print()
        print('set in .env and Render config:')
        print(f'  HF_MODEL_ID={args.push_to_hub}')


if __name__ == '__main__':
    main()
