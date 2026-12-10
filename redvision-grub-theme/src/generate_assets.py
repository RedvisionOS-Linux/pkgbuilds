import os
from PIL import Image, ImageDraw

out_dir = os.sys.argv[1]
os.makedirs(out_dir, exist_ok=True)

# 1. Фон 1920x1080 в фирменных цветах Redvision OS (#121212 с мягким красным свечением сверху)
W, H = 1920, 1080
bg = Image.new("RGB", (W, H), (18, 18, 18))
draw = ImageDraw.Draw(bg)

for y in range(H):
    ratio = max(0.0, 1.0 - (y / (H * 0.45)))
    r = int(18 + 26 * ratio)
    g = int(18 + 4 * ratio)
    b = int(18 + 4 * ratio)
    draw.line([(0, y), (W, y)], fill=(r, g, b))

# Тонкая акцентная полоска сверху
draw.rectangle([0, 0, W, 4], fill=(255, 44, 44))
bg.save(os.path.join(out_dir, "background.png"), "PNG")

# 2. Элементы рамки выделения пункта меню (select_c.png, select_w.png, select_e.png)
sel_h = 38
sel_c = Image.new("RGBA", (16, sel_h), (255, 44, 44, 48))
d_c = ImageDraw.Draw(sel_c)
d_c.line([(0, 0), (15, 0)], fill=(255, 44, 44, 160), width=1)
d_c.line([(0, sel_h - 1), (15, sel_h - 1)], fill=(255, 44, 44, 160), width=1)
sel_c.save(os.path.join(out_dir, "select_c.png"), "PNG")

sel_w = Image.new("RGBA", (6, sel_h), (255, 44, 44, 255))
sel_w.save(os.path.join(out_dir, "select_w.png"), "PNG")

sel_e = Image.new("RGBA", (6, sel_h), (255, 44, 44, 48))
d_e = ImageDraw.Draw(sel_e)
d_e.line([(5, 0), (5, sel_h - 1)], fill=(255, 44, 44, 160), width=1)
sel_e.save(os.path.join(out_dir, "select_e.png"), "PNG")
