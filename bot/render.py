import gc
import os
import tempfile
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import CompositeVideoClip, ImageClip, VideoFileClip

MAX_IMAGE_PX = 1080  # cap source images before feeding to moviepy

FONT = 'fonts/IBMPlexMono-Regular.ttf'
BG_COLOR = '#0a0a0a'
TEXT_COLOR = '#f0f0f0'

MARGIN_X = 80
MARGIN_TOP = 100
CURSOR_RESERVE = 100  # pixels reserved at bottom for "> _"


def _load_font(size):
    try:
        return ImageFont.truetype(FONT, size=size)
    except Exception:
        return ImageFont.load_default()


def _auto_fit(draw, lines, max_w, max_h, size_max=36, size_min=18):
    """Return (font, line_height) at the largest size where all lines fit."""
    for size in range(size_max, size_min - 1, -2):
        font = _load_font(size)
        line_h = int(size * 1.6)
        if len(lines) * line_h > max_h:
            continue
        widths = [draw.textlength(line, font=font) for line in lines]
        if max(widths, default=0) <= max_w:
            return font, line_h
    font = _load_font(size_min)
    return font, int(size_min * 1.6)


def _render_terminal(lines, filename):
    """
    Shared renderer for thought cards and system logs.
    Left-aligned IBM Plex Mono, auto-fit font size, never overflows.
    """
    img = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw = ImageDraw.Draw(img)

    max_w = 1080 - 2 * MARGIN_X
    max_h = 1080 - MARGIN_TOP - CURSOR_RESERVE

    font, line_h = _auto_fit(draw, lines, max_w, max_h)
    font_cursor = _load_font(24)

    y = MARGIN_TOP
    for line in lines:
        draw.text((MARGIN_X, y), line, fill=TEXT_COLOR, font=font)
        y += line_h

    draw.text((MARGIN_X, 1080 - 64), '> _', fill=TEXT_COLOR, font=font_cursor)

    path = os.path.join(tempfile.gettempdir(), filename)
    img.save(path, quality=95)
    return path


def _sentence_lines(text, font, max_w, draw):
    """
    Wrap text sentence by sentence.
    First wrapped line of each sentence gets '> ', continuation lines get '  '.
    """
    import re
    char_w = draw.textlength('W', font=font)
    prefix_chars = max(10, int((max_w - draw.textlength('> ', font=font)) / char_w))
    cont_chars   = max(10, int((max_w - draw.textlength('  ', font=font)) / char_w))

    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    lines = []
    for sentence in sentences:
        if not sentence:
            continue
        wrapped = textwrap.wrap(sentence, width=prefix_chars)
        if not wrapped:
            lines.append('> ' + sentence)
            continue
        lines.append('> ' + wrapped[0])
        for cont in textwrap.wrap(' '.join(wrapped[1:]), width=cont_chars):
            lines.append('  ' + cont)
    return lines


def make_thought_card(text):
    img_tmp = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw_tmp = ImageDraw.Draw(img_tmp)
    font_est = _load_font(28)
    max_w = 1080 - 2 * MARGIN_X

    lines = _sentence_lines(text, font_est, max_w, draw_tmp)
    return _render_terminal(lines, 'thought_card.jpg')


def make_system_log(text):
    text = text.replace('```', '').strip()
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        lines.append('> ' + line[:55])  # each entry is one line, short by prompt constraint
    lines = lines[:8]
    return _render_terminal(lines, 'system_log.jpg')


THUMBNAIL_LABELS = {
    'thought_card':  'thought.',
    'system_log':    'log.',
    'reddit_video':  'observation.',
}


def make_thumbnail(content_type):
    label = THUMBNAIL_LABELS.get(content_type, 'unknown.')

    img = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw = ImageDraw.Draw(img)
    font_label = _load_font(72)
    font_small = _load_font(28)

    draw.text((540, 540), f'> {label}', fill=TEXT_COLOR, font=font_label, anchor='mm')
    draw.text((MARGIN_X, 1016), '> _', fill=TEXT_COLOR, font=font_small)

    path = os.path.join(tempfile.gettempdir(), f'thumbnail_{content_type}.jpg')
    img.save(path, quality=95)
    return path


def _make_overlay(w, h, post_title=None):
    """
    RGBA overlay: semi-transparent title bar at top + UNIT-7 badge bottom-right.
    post_title is the original Reddit post title; pass None to skip the title bar.
    """
    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_title = _load_font(max(16, w // 54))

    if post_title:
        bar_h = int(font_title.size * 2.8)
        draw.rectangle([(0, 0), (w, bar_h)], fill=(0, 0, 0, 168))
        label = post_title.lower()
        max_chars = max(20, (w - 48) // max(1, int(draw.textlength('a', font=font_title))))
        if len(label) > max_chars:
            label = label[:max_chars - 1] + '…'
        draw.text((24, bar_h // 2), f'> {label}', fill=(210, 210, 210, 230),
                  font=font_title, anchor='lm')

    return overlay


def _composite_overlay(img: Image.Image, post_title=None) -> Image.Image:
    """Composite the UNIT-7 overlay onto a PIL image. Returns RGB."""
    base = img.convert('RGBA')
    overlay = _make_overlay(*base.size, post_title=post_title)
    return Image.alpha_composite(base, overlay).convert('RGB')


def extract_video_frames(video_path, count=8):
    """
    Extract `count` evenly-spaced frames from a video as PIL Images.
    Uses ffmpeg directly — more reliable than moviepy on Windows.
    """
    import subprocess

    # Get duration via ffprobe
    probe = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=noprint_wrappers=1:nokey=1', video_path],
        capture_output=True, text=True
    )
    try:
        duration = float(probe.stdout.strip())
    except Exception:
        duration = 10.0

    frames = []
    for i in range(count):
        t = duration * i / max(count - 1, 1)
        t = min(t, duration - 0.1)
        frame_path = os.path.join(tempfile.gettempdir(), f'unit7_frame_{i}.jpg')
        subprocess.run(
            ['ffmpeg', '-y', '-ss', str(t), '-i', video_path,
             '-vframes', '1', '-q:v', '2', frame_path],
            capture_output=True
        )
        if os.path.exists(frame_path) and os.path.getsize(frame_path) > 0:
            frames.append(Image.open(frame_path).copy())

    if not frames:
        raise RuntimeError(f"ffmpeg could not extract any frames from {video_path}")

    return frames


def process_video_reel(video_path, post_title=None, max_duration=30):
    """
    Prepare a Reddit video for Instagram Reels:
    - Trim to max_duration seconds
    - Center-crop to 9:16 (1080x1920)
    - Overlay UNIT-7 title bar + signature
    Returns path to the processed MP4.
    """
    clip = VideoFileClip(video_path)

    if clip.duration > max_duration:
        clip = clip.subclip(0, max_duration)

    w, h = clip.size
    target_ratio = 9 / 16  # width / height
    current_ratio = w / h

    if current_ratio > target_ratio:
        new_w = int(h * target_ratio)
        x1 = (w - new_w) // 2
        clip = clip.crop(x1=x1, width=new_w)
    elif current_ratio < target_ratio:
        new_h = int(w / target_ratio)
        y1 = (h - new_h) // 2
        clip = clip.crop(y1=y1, height=new_h)

    clip = clip.resize((1080, 1920))

    # Composite UNIT-7 overlay (title bar + signature)
    overlay_img = _make_overlay(1080, 1920, post_title=post_title)
    overlay_arr = np.array(overlay_img)
    rgb   = overlay_arr[:, :, :3]
    alpha = overlay_arr[:, :, 3] / 255.0
    overlay_clip = ImageClip(rgb, duration=clip.duration)
    mask_clip    = ImageClip(alpha, ismask=True, duration=clip.duration)
    overlay_clip = overlay_clip.set_mask(mask_clip)
    clip = CompositeVideoClip([clip, overlay_clip])

    out_path = os.path.join(tempfile.gettempdir(), 'reddit_reel.mp4')
    clip.write_videofile(
        out_path, fps=24, codec='libx264', audio_codec='aac',
        logger=None, preset='ultrafast'
    )
    clip.close()
    del clip
    gc.collect()
    return out_path


def make_reel(image_path, post_title=None, duration=6):
    img = Image.open(image_path)

    # Cap resolution to avoid OOM on large source images
    if max(img.size) > MAX_IMAGE_PX:
        img.thumbnail((MAX_IMAGE_PX, MAX_IMAGE_PX), Image.LANCZOS)

    img = _composite_overlay(img, post_title=post_title)

    tmp = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
    img.save(tmp.name, quality=90)
    tmp.close()
    del img
    gc.collect()

    video_path = os.path.join(tempfile.gettempdir(), 'reel.mp4')
    clip = ImageClip(tmp.name, duration=duration)
    clip.write_videofile(
        video_path,
        fps=24,
        codec='libx264',
        audio=False,
        logger=None,
        preset='ultrafast'
    )
    clip.close()
    del clip
    gc.collect()
    return video_path
