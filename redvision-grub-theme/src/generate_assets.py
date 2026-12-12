import os
import sys
import zlib
import struct

out_dir = sys.argv[1]
os.makedirs(out_dir, exist_ok=True)

def save_png(path, w, h, rows, rgba=False):
    raw = bytearray()
    for r in rows:
        raw.append(0)
        raw.extend(r)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6 if rgba else 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))

W, H = 1920, 1080
rows = []
for y in range(H):
    if y < 4:
        rows.append(bytes([255, 44, 44]) * W)
    else:
        ratio = max(0.0, 1.0 - (y / (H * 0.45)))
        rows.append(bytes([int(18 + 26 * ratio), int(18 + 4 * ratio), int(18 + 4 * ratio)]) * W)
save_png(os.path.join(out_dir, "background.png"), W, H, rows, rgba=False)

sel_h = 38
c_rows = [bytes([255, 44, 44, 160]) * 16 if y in (0, sel_h - 1) else bytes([255, 44, 44, 48]) * 16 for y in range(sel_h)]
save_png(os.path.join(out_dir, "select_c.png"), 16, sel_h, c_rows, rgba=True)
save_png(os.path.join(out_dir, "select_w.png"), 6, sel_h, [bytes([255, 44, 44, 255]) * 6] * sel_h, rgba=True)
e_rows = [bytes([255, 44, 44, 48]) * 5 + bytes([255, 44, 44, 160]) for _ in range(sel_h)]
save_png(os.path.join(out_dir, "select_e.png"), 6, sel_h, e_rows, rgba=True)
