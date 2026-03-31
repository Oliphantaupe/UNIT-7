import os

_model_id = os.environ.get('HF_MODEL_ID', '')
_ready = bool(_model_id)
_pipeline = None


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        from transformers import pipeline
        import torch
        device = 0 if torch.cuda.is_available() else -1
        print(f'  loading hf model: {_model_id} (device={device})')
        _pipeline = pipeline('text-generation', model=_model_id, device=device)
    return _pipeline


def generate_style_seed(title, subreddit, corpus_neighbors):
    """
    Generate a UNIT-7 style seed sentence using the fine-tuned model.
    Loads the model on first call (cached for subsequent calls).
    Returns '' on failure or if HF_MODEL_ID not configured.
    """
    if not _ready:
        return ''

    neighbor_lines = '\n'.join(
        f'- {t} (r/{s})'
        for t, s in zip(corpus_neighbors['titles'], corpus_neighbors['subreddits'])
    )
    prompt = (
        f'### Post: {title}\n'
        f'### Source: r/{subreddit}\n'
        f'### Similar posts in training data:\n{neighbor_lines}\n'
        f'### UNIT-7:\n'
    )
    try:
        pipe = _get_pipeline()
        result = pipe(
            prompt,
            max_new_tokens=60,
            temperature=1.0,
            do_sample=True,
            pad_token_id=pipe.tokenizer.eos_token_id,
        )
        generated = result[0]['generated_text']
        if '### UNIT-7:\n' in generated:
            generated = generated.split('### UNIT-7:\n')[-1].strip()
        generated = generated.split('\n')[0].strip()
        return generated[:200]
    except Exception as e:
        print(f'  hf model call failed: {e}')
        return ''
