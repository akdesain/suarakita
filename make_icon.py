from pathlib import Path
from PIL import Image, ImageDraw

base = Path(__file__).resolve().parent
static_dir = base / "static"
static_dir.mkdir(exist_ok=True)

def render_icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.05)
    rad = int(size * 0.24)
    # Warm terracotta-coral background (human-interest brand color)
    draw.rounded_rectangle([pad, pad, size - pad, size - pad], radius=rad, fill=(217, 93, 57, 255))
    inner_pad = int(size * 0.09)
    draw.rounded_rectangle([inner_pad, inner_pad, size - inner_pad, size - inner_pad], radius=int(size * 0.20), fill=(228, 108, 72, 255))

    # Warm cream microphone + soundwaves
    cream = (255, 250, 244, 255)
    soft = (255, 228, 214, 230)
    cx = size // 2
    # Mic capsule
    mw = int(size * 0.24)
    mh_top = int(size * 0.22)
    mh_bot = int(size * 0.57)
    draw.rounded_rectangle([cx - mw // 2, mh_top, cx + mw // 2, mh_bot], radius=mw // 2, fill=cream)
    # Cradle arc
    cw = int(size * 0.42)
    sw = max(4, int(size * 0.055))
    draw.arc([cx - cw // 2, int(size * 0.34), cx + cw // 2, int(size * 0.68)], start=0, end=180, fill=cream, width=sw)
    # Stem & base
    draw.line([cx, int(size * 0.67), cx, int(size * 0.79)], fill=cream, width=sw)
    draw.line([cx - int(size * 0.14), int(size * 0.79), cx + int(size * 0.14), int(size * 0.79)], fill=cream, width=sw)
    # Warm soundwaves
    ww = max(3, int(size * 0.032))
    draw.arc([int(size * 0.17), int(size * 0.28), int(size * 0.34), int(size * 0.53)], start=130, end=230, fill=soft, width=ww)
    draw.arc([int(size * 0.66), int(size * 0.28), int(size * 0.83), int(size * 0.53)], start=310, end=50, fill=soft, width=ww)
    return img

ico_img = render_icon(256)
ico_img.save(base / "suarakita.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
render_icon(192).save(static_dir / "icon-192.png", format="PNG")
render_icon(512).save(static_dir / "icon-512.png", format="PNG")
print("Generated SuaraKita icons: suarakita.ico, icon-192.png, icon-512.png")
