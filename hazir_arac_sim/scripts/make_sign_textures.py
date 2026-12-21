#!/usr/bin/env python3
import math
import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "models", "hazir_arac_assets", "materials", "textures",
)
S = 512
W = 1024

RED = (204, 24, 28, 255)
BLUE = (18, 76, 168, 255)
WHITE = (250, 250, 250, 255)
BLACK = (20, 20, 22, 255)
BG = (110, 114, 120, 255)


def get_font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def save_sign(img, name):
    os.makedirs(OUT_DIR, exist_ok=True)
    img.convert("RGB").resize((S, S), Image.LANCZOS).save(
        os.path.join(OUT_DIR, f"sign_{name}.png")
    )


def draw_centered_text(d, text, size, color, cx=W // 2, cy=W // 2):
    font = get_font(size)
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]), text, fill=color, font=font)


def arc_band_poly(cx, cy, r_in, r_out, a_start_deg, a_end_deg, steps=40):
    pts = []
    for k in range(steps + 1):
        a = math.radians(a_start_deg + (a_end_deg - a_start_deg) * k / steps)
        pts.append((cx + r_out * math.cos(a), cy + r_out * math.sin(a)))
    for k in range(steps, -1, -1):
        a = math.radians(a_start_deg + (a_end_deg - a_start_deg) * k / steps)
        pts.append((cx + r_in * math.cos(a), cy + r_in * math.sin(a)))
    return pts


def draw_no_turn(direction):
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    d.ellipse([30, 30, W - 30, W - 30], fill=RED)
    d.ellipse([126, 126, W - 126, W - 126], fill=WHITE)
    if direction == "right":
        d.rectangle([380, 390, 456, 730], fill=BLACK)
        d.rectangle([380, 355, 625, 431], fill=BLACK)
        d.polygon([(590, 265), (755, 393), (590, 521)], fill=BLACK)
        d.pieslice([380, 355, 535, 510], 180, 270, fill=BLACK)
    else:
        d.rectangle([568, 390, 644, 730], fill=BLACK)
        d.rectangle([399, 355, 644, 431], fill=BLACK)
        d.polygon([(434, 265), (269, 393), (434, 521)], fill=BLACK)
        d.pieslice([489, 355, 644, 510], 270, 360, fill=BLACK)
    d.line([(215, 215), (W - 215, W - 215)], fill=RED, width=78)
    d.ellipse([30, 30, W - 30, W - 30], outline=RED, width=96)
    return img


def main():
    # 1. DUR
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    oct_p = lambda r: [
        (W / 2 + r * math.cos(math.radians(22.5 + 45 * k)),
         W / 2 + r * math.sin(math.radians(22.5 + 45 * k)))
        for k in range(8)
    ]
    d.polygon(oct_p(490), fill=WHITE)
    d.polygon(oct_p(452), fill=RED)
    draw_centered_text(d, "DUR", 290, WHITE)
    save_sign(img, "dur")

    # 2. GIRILMEZ
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    d.ellipse([30, 30, W - 30, W - 30], fill=WHITE)
    d.ellipse([58, 58, W - 58, W - 58], fill=RED)
    d.rounded_rectangle([165, 425, W - 165, W - 425], radius=16, fill=WHITE)
    save_sign(img, "girilmez")

    # 3-4. SAGA / SOLA DONULMEZ
    save_sign(draw_no_turn("right"), "saga_donulmez")
    save_sign(draw_no_turn("left"), "sola_donulmez")

    # 5. ILERI MECBURI
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    d.ellipse([30, 30, W - 30, W - 30], fill=WHITE)
    d.ellipse([60, 60, W - 60, W - 60], fill=BLUE)
    d.rectangle([454, 410, 570, 815], fill=WHITE)
    d.polygon([(512, 170), (745, 455), (279, 455)], fill=WHITE)
    save_sign(img, "ileri_mecburi")

    # 6. DONEL KAVSAK (KGM ucgen, duzgun yay poligonlari)
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    d.polygon([(W / 2, 55), (W - 45, W - 85), (45, W - 85)], fill=RED)
    d.polygon([(W / 2, 210), (W - 185, W - 165), (185, W - 165)], fill=WHITE)
    cx, cy = W / 2, 650
    for base_ang in (30, 150, 270):
        a_end = base_ang + 74
        d.polygon(arc_band_poly(cx, cy, 98, 130, base_ang, a_end), fill=BLACK)
        ha = math.radians(a_end)
        hx, hy = cx + 114 * math.cos(ha), cy + 114 * math.sin(ha)
        tx, ty = -math.sin(ha), math.cos(ha)
        nx, ny = math.cos(ha), math.sin(ha)
        tip = (hx + tx * 46, hy + ty * 46)
        b1 = (hx - tx * 10 + nx * 36, hy - ty * 10 + ny * 36)
        b2 = (hx - tx * 10 - nx * 36, hy - ty * 10 - ny * 36)
        d.polygon([tip, b1, b2], fill=BLACK)
    save_sign(img, "donel_kavsak")

    # 7. YAYA GECIDI
    img = Image.new("RGBA", (W, W), BLUE)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([34, 34, W - 34, W - 34], radius=55, outline=WHITE, width=28)
    d.polygon([(W / 2, 130), (W - 120, W - 140), (120, W - 140)], fill=WHITE)
    for k in range(5):
        zx = 285 + k * 96
        d.polygon([(zx, 775), (zx + 55, 775), (zx + 68, 845), (zx - 10, 845)], fill=BLACK)
    d.ellipse([482, 392, 562, 472], fill=BLACK)
    d.line([(522, 456), (495, 622)], fill=BLACK, width=44)
    d.line([(510, 505), (425, 588)], fill=BLACK, width=28)
    d.line([(515, 505), (595, 588)], fill=BLACK, width=28)
    d.line([(495, 616), (415, 760)], fill=BLACK, width=34)
    d.line([(500, 616), (585, 760)], fill=BLACK, width=34)
    save_sign(img, "yaya_gecidi")

    # 8. DURAK (mavi D)
    img = Image.new("RGBA", (W, W), BLUE)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([34, 34, W - 34, W - 34], radius=55, outline=WHITE, width=32)
    draw_centered_text(d, "D", 620, WHITE, cx=W // 2, cy=W // 2 - 20)
    save_sign(img, "durak")

    # 9. PARK EDILEBILIR (P)
    img = Image.new("RGBA", (W, W), BLUE)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([34, 34, W - 34, W - 34], radius=55, outline=WHITE, width=32)
    draw_centered_text(d, "P", 640, WHITE, cx=W // 2, cy=W // 2 - 15)
    save_sign(img, "park")

    # 10. PARK YASAK
    img = Image.new("RGBA", (W, W), BG)
    d = ImageDraw.Draw(img)
    d.ellipse([30, 30, W - 30, W - 30], fill=WHITE)
    d.ellipse([54, 54, W - 54, W - 54], fill=BLUE)
    d.line([(205, 205), (W - 205, W - 205)], fill=RED, width=96)
    d.ellipse([54, 54, W - 54, W - 54], outline=RED, width=106)
    save_sign(img, "park_yasak")

    print(f"OK: 10 KGM levha dokusu uretildi -> {OUT_DIR}")


if __name__ == "__main__":
    main()
