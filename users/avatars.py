from enum import StrEnum
from io import BytesIO
from secrets import choice
from uuid import uuid4

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont


class Background(StrEnum):
    BLUE = "#426589"
    GREEN = "#526B5B"
    PURPLE = "#755A80"
    BROWN = "#845843"
    TEAL = "#386B70"


BACKGROUNDS = tuple(Background)
AVATAR_SIZE = (256, 256)
LETTER_RATIO = 0.75
FONT_NAMES = ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf")


def initial_font(size):
    for name in FONT_NAMES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def generate_avatar(first_name, size=AVATAR_SIZE):
    initial = ((first_name or "").strip() or "?")[0].upper()[:1]
    image = Image.new("RGB", size, choice(BACKGROUNDS))
    draw = ImageDraw.Draw(image)
    limit = min(size) * LETTER_RATIO
    font_size = max(1, int(limit))
    while True:
        font = initial_font(font_size)
        left, top, right, bottom = draw.textbbox((0, 0), initial, font=font)
        extent = max(right - left, bottom - top)
        if extent <= limit or font_size == 1:
            break
        font_size = max(1, int(font_size * limit / extent))
    position = ((image.width - right - left) // 2, (image.height - bottom - top) // 2)
    draw.text(position, initial, font=font, fill="white")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return ContentFile(buffer.getvalue(), name=f"{uuid4().hex}.png")
