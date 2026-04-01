import os

_model_id = os.environ.get('HF_MODEL_ID', '')
_ready = bool(_model_id)
_pipeline = None


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        import torch
        from transformers import pipeline

        device = 0 if torch.cuda.is_available() else -1
        dtype = torch.float16 if device == 0 else None
        print(f'  loading hf model: {_model_id} (device={device})')
        _pipeline = pipeline(
            'text-generation',
            model=_model_id,
            torch_dtype=dtype,
            trust_remote_code=True,
            device_map='auto' if device == 0 else None,
        )
    return _pipeline


def generate_style_seed(title, subreddit, corpus_neighbors):
    """
    Generate a UNIT-7 style seed sentence using the fine-tuned Phi-3.5 Mini model.
    Loads the model on first call (cached for subsequent calls in the same process).
    Returns '' on failure or if HF_MODEL_ID not configured.
    Note: requires GPU — gracefully degrades to '' on CPU-only environments (Render).
    """
    if not _ready:
        return ''

    import torch
    if not torch.cuda.is_available():
        return ''  # skip on Render (CPU-only) — Gemini handles caption without seed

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
            return_full_text=False,
        )
        generated = result[0]['generated_text'].strip()
        # Take only the first sentence / line
        generated = generated.split('\n')[0].strip()
        generated = generated.split('###')[0].strip()
        return generated[:200]
    except Exception as e:
        print(f'  hf model call failed: {e}')
        return ''
