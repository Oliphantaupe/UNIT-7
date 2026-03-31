#!/usr/bin/env python3
"""
analytics/finetune.py

Fine-tunes DistilGPT-2 on UNIT-7's synthetic training data.
Trains locally on GPU (4080), saves model, optionally uploads to HuggingFace Hub.

Run after generate_training_data.py.

Usage:
  python analytics/finetune.py
  python analytics/finetune.py --epochs 5 --batch-size 32
  python analytics/finetune.py --push-to-hub your-username/unit7-distilgpt2
"""

import argparse
import os
from pathlib import Path

from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    DataCollatorForLanguageModeling,
    Trainer,
    TrainingArguments,
)

DEFAULT_MODEL      = 'distilgpt2'
DEFAULT_TRAIN      = 'data/training_data_train.jsonl'
DEFAULT_VAL        = 'data/training_data_val.jsonl'
DEFAULT_OUTPUT_DIR = 'models/unit7-distilgpt2'
DEFAULT_EPOCHS     = 3
DEFAULT_BATCH      = 16
DEFAULT_LR         = 5e-5
MAX_LENGTH         = 128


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
    parser = argparse.ArgumentParser(description='Fine-tune DistilGPT-2 on UNIT-7 training data')
    parser.add_argument('--model', default=DEFAULT_MODEL,
                        help=f'Base model (default: {DEFAULT_MODEL})')
    parser.add_argument('--train', default=DEFAULT_TRAIN)
    parser.add_argument('--val', default=DEFAULT_VAL)
    parser.add_argument('--output-dir', default=DEFAULT_OUTPUT_DIR)
    parser.add_argument('--epochs', type=int, default=DEFAULT_EPOCHS)
    parser.add_argument('--batch-size', type=int, default=DEFAULT_BATCH)
    parser.add_argument('--lr', type=float, default=DEFAULT_LR)
    parser.add_argument('--push-to-hub', default=None,
                        help='HuggingFace Hub repo ID to push to after training (e.g. username/unit7-distilgpt2)')
    args = parser.parse_args()

    print(f'base model:  {args.model}')
    print(f'train file:  {args.train}')
    print(f'val file:    {args.val}')
    print(f'output dir:  {args.output_dir}')
    print(f'epochs:      {args.epochs}')
    print(f'batch size:  {args.batch_size}')
    print(f'lr:          {args.lr}')
    print()

    # Load tokenizer + model
    print('loading tokenizer and model...')
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    tokenizer.pad_token = tokenizer.eos_token  # GPT-2 has no pad token by default
    model = AutoModelForCausalLM.from_pretrained(args.model)
    model.resize_token_embeddings(len(tokenizer))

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

    push = args.push_to_hub is not None
    training_args = TrainingArguments(
        output_dir=str(output_path),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        learning_rate=args.lr,
        warmup_ratio=0.05,
        weight_decay=0.01,
        eval_strategy='epoch',
        save_strategy='epoch',
        load_best_model_at_end=True,
        metric_for_best_model='eval_loss',
        logging_steps=50,
        fp16=True,                   # 4080 supports fp16
        dataloader_num_workers=2,
        report_to='none',            # no wandb
        push_to_hub=push,
        hub_model_id=args.push_to_hub if push else None,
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

    print(f'\nsaving model to {args.output_dir}...')
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)

    if push:
        print(f'pushing to HuggingFace Hub: {args.push_to_hub}...')
        trainer.push_to_hub()
        print(f'model available at: https://huggingface.co/{args.push_to_hub}')

    print('\ndone.')
    print()
    print('to test locally:')
    print(f'  python -c "')
    print(f'  from transformers import pipeline')
    print(f'  p = pipeline(\'text-generation\', model=\'{args.output_dir}\')')
    print(f'  print(p(\'### Post: when you finally understand\\n### Source: r/meirl\\n### UNIT-7:\\n\', max_new_tokens=60)[0][\'generated_text\'])')
    print(f'  "')
    if push:
        print()
        print('to add HF_MODEL_ID and HF_API_TOKEN to your .env and Render config:')
        print(f'  HF_MODEL_ID={args.push_to_hub}')


if __name__ == '__main__':
    main()
