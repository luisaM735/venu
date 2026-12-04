"""Generate a small synthetic menu-photo test set for FR-02 (photo reading).

Each image looks like a menu section: a header, one dish name, a short
description, and a price. The reader must return ONLY the dish name.

These are rendered fonts, not real photos or real handwriting. They give a
repeatable baseline; real phone photos (data/test-sets/photo-reading/real/)
are the stronger evidence. Requires macOS system fonts and Pillow.

Pillow here has no complex-script shaping (libraqm), so Thai vowel marks that
stack on a consonant render incorrectly. The Thai sample therefore uses
ลาบ (larb), which has no combining marks.

Run from the repo root:
    backend/.venv/bin/python scripts/make_synthetic_menu_photos.py
"""

import csv
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[1] / "data" / "test-sets" / "photo-reading" / "synthetic"
F = "/System/Library/Fonts/"
S = "/System/Library/Fonts/Supplemental/"

PAPER = ((246, 238, 222), (40, 34, 30))  # background, ink
BOARD = ((38, 52, 44), (238, 238, 230))  # chalkboard, chalk

# (file stem, dish name, category, font path, theme, blur, rotation degrees)
ITEMS = [
    ("latin-01", "Pad Thai", "printed_latin", S + "Georgia.ttf", PAPER, 0, 0),
    ("latin-02", "Coq au vin", "printed_latin", F + "Supplemental/Didot.ttc", PAPER, 0, 2),
    ("latin-03", "Shakshuka", "printed_latin", F + "Supplemental/Futura.ttc", PAPER, 0.6, -3),
    ("latin-04", "Pupusa", "printed_latin", F + "Supplemental/Baskerville.ttc", PAPER, 0, 0),
    ("latin-05", "Crème brûlée", "printed_latin", S + "Times New Roman.ttf", PAPER, 0.8, 4),
    ("latin-06", "Pão de queijo", "printed_latin", S + "Georgia Italic.ttf", PAPER, 0, -2),
    ("nonlatin-01", "ลาบ", "printed_non_latin", F + "Supplemental/Thonburi.ttc", PAPER, 0, 0),
    ("nonlatin-02", "麻婆豆腐", "printed_non_latin", F + "Supplemental/Hiragino Sans GB.ttc", PAPER, 0, 2),
    ("nonlatin-03", "김치찌개", "printed_non_latin", F + "AppleSDGothicNeo.ttc", PAPER, 0.5, -2),
    ("nonlatin-04", "Μουσακάς", "printed_non_latin", S + "Arial Unicode.ttf", PAPER, 0, 3),
    ("handstyle-01", "Shakshuka", "handwriting_style", S + "Chalkduster.ttf", BOARD, 0.5, -2),
    ("handstyle-02", "Coq au vin", "handwriting_style", S + "Bradley Hand Bold.ttf", PAPER, 0, 3),
    ("handstyle-03", "Pupusa", "handwriting_style", F + "Noteworthy.ttc", PAPER, 0, -4),
    ("handstyle-04", "Bouillabaisse", "handwriting_style", F + "Supplemental/SnellRoundhand.ttc", PAPER, 0.4, 2),
    ("handstyle-05", "Pad Thai", "handwriting_style", F + "MarkerFelt.ttc", BOARD, 0.8, 5),
    # Negative cases: the correct answer is "no readable dish name" (expected_text empty).
    ("negative-01", "", "negative", S + "Georgia.ttf", PAPER, 0, 0),  # menu with no dish line
    ("negative-02", "Bouillabaisse", "negative_blurred", S + "Georgia.ttf", PAPER, 14, 0),  # far too blurry
]

HEADER_FONT = S + "Georgia Bold.ttf"
BODY_FONT = S + "Georgia Italic.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if not Path(path).exists():  # some fonts live in either folder depending on macOS version
        alt = path.replace("Supplemental/", "") if "Supplemental/" in path else path.replace(F, S)
        path = alt
    return ImageFont.truetype(path, size)


def render(name: str, font_path: str, theme, blur: float, rotation: float, seed: int) -> Image.Image:
    rng = random.Random(seed)
    bg, ink = theme
    img = Image.new("RGB", (1200, 800), bg)
    draw = ImageDraw.Draw(img)

    # light texture so it isn't a perfectly flat image
    for _ in range(4000):
        x, y = rng.randrange(1200), rng.randrange(800)
        shade = rng.randint(-12, 12)
        draw.point((x, y), fill=tuple(max(0, min(255, c + shade)) for c in bg))

    draw.text((80, 70), "— MAINS —", font=font(HEADER_FONT, 40), fill=ink)
    draw.text((80, 230), name, font=font(font_path, 110), fill=ink)
    draw.text((80, 420), "slow-cooked, served with house bread", font=font(BODY_FONT, 38), fill=ink)
    draw.text((960, 250), "$18", font=font(HEADER_FONT, 60), fill=ink)
    draw.text((80, 620), "— DESSERTS —", font=font(HEADER_FONT, 34), fill=ink)

    img = img.rotate(rotation, resample=Image.BICUBIC, expand=False, fillcolor=bg)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "labels.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "expected_text", "category", "font", "blur", "rotation"])
        for i, (stem, name, category, font_path, theme, blur, rot) in enumerate(ITEMS):
            file = f"{stem}.jpg"
            render(name, font_path, theme, blur, rot, seed=i).save(OUT / file, quality=85)
            expected = "" if category.startswith("negative") else name
            writer.writerow([file, expected, category, Path(font_path).stem, blur, rot])
    print(f"Wrote {len(ITEMS)} images + labels.csv to {OUT}")


if __name__ == "__main__":
    main()
