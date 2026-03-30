import os
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip

FONT_THOUGHT = 'fonts/SpaceMono-Regular.ttf'
FONT_LOG = 'fonts/IBMPlexMono-Regular.ttf'
BG_COLOR = '#0a0a0a'
TEXT_COLOR = '#f0f0f0'


def _load_font(path, size):
    try:
        return ImageFont.truetype(path, size=size)
    except Exception:
        return ImageFont.load_default()


def make_thought_card(text):
    img = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw = ImageDraw.Draw(img)
    font = _load_font(FONT_THOUGHT, 52)
    font_small = _load_font(FONT_THOUGHT, 28)

    wrapped = textwrap.fill(text, width=26)
    draw.multiline_text(
        (540, 520), wrapped,
        fill=TEXT_COLOR, font=font,
        anchor='mm', align='center', spacing=28
    )
    draw.text((80, 970), '> _', fill=TEXT_COLOR, font=font_small)

    path = os.path.join(tempfile.gettempdir(), 'thought_card.jpg')
    img.save(path, quality=95)
    return path


def make_system_log(text):
    text = text.replace('```', '').strip()
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = textwrap.wrap(line, width=36)
        if parts:
            lines.append('> ' + parts[0])
            for cont in parts[1:]:
                lines.append('  ' + cont)
    lines = lines[:10]

    img = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw = ImageDraw.Draw(img)
    font = _load_font(FONT_LOG, 36)

    draw.multiline_text(
        (60, 120), '\n'.join(lines),
        fill=TEXT_COLOR, font=font, spacing=20
    )
    draw.text((60, 950), '> _', fill=TEXT_COLOR, font=font)

    path = os.path.join(tempfile.gettempdir(), 'system_log.jpg')
    img.save(path, quality=95)
    return path


THUMBNAIL_LABELS = {
    'thought_card': 'thought',
    'system_log':   'log',
    'cursed_image': 'data',
    'milestone':    '',
}


def make_thumbnail(content_type, milestone_number=None):
    label = THUMBNAIL_LABELS.get(content_type, '?')
    if content_type == 'milestone':
        label = str(milestone_number) if milestone_number else 'milestone'

    text = f'> {label}'
    img = Image.new('RGB', (1080, 1080), color=BG_COLOR)
    draw = ImageDraw.Draw(img)

    # Scale font down until text fits within 90% of canvas width
    size = 280
    max_width = int(1080 * 0.90)
    while size > 40:
        font = _load_font(FONT_LOG, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            break
        size -= 10

    draw.text((540, 540), text, fill=TEXT_COLOR, font=font, anchor='mm')

    path = os.path.join(tempfile.gettempdir(), f'thumbnail_{content_type}.jpg')
    img.save(path, quality=95)
    return path


def make_reel(image_path, duration=6):
    clip = ImageClip(image_path, duration=duration)
    video_path = os.path.join(tempfile.gettempdir(), 'reel.mp4')
    clip.write_videofile(
        video_path,
        fps=24,
        codec='libx264',
        audio=False,
        logger=None,
        preset='ultrafast'
    )
    return video_path
