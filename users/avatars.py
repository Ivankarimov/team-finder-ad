from io import BytesIO
from secrets import choice
from uuid import uuid4

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

BACKGROUNDS = ("#426589", "#526B5B", "#755A80", "#845843", "#386B70")


def initial_font():
    for name in ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, 136)
        except OSError:
            continue
    return ImageFont.load_default(size=136)


def generate_avatar(first_name):
    initial = (first_name.strip() or "?")[0].upper()[:1]
    image = Image.new("RGB", (256, 256), choice(BACKGROUNDS))
    draw = ImageDraw.Draw(image)
    font = initial_font()
    left, top, right, bottom = draw.textbbox((0, 0), initial, font=font)
    position = ((image.width - right - left) // 2, (image.height - bottom - top) // 2)
    draw.text(position, initial, font=font, fill="white")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return ContentFile(buffer.getvalue(), name=f"{uuid4().hex}.png")
