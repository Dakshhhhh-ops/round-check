"""Contact sheet of out/v2chk/*.jpeg -> out/v2_sheet.jpg (3 per row, 640 px each, frame number labelled)."""
import sys, glob, re
from PIL import Image, ImageDraw
src = sys.argv[1] if len(sys.argv) > 1 else "out/v2chk"
dst = sys.argv[2] if len(sys.argv) > 2 else "out/v2_sheet.jpg"
fs = sorted(glob.glob(f"{src}/*.jpeg"), key=lambda p: int(re.findall(r"(\d+)", p)[-1]))
w, h, cols = 640, 360, 3
rows = (len(fs) + cols - 1) // cols
sheet = Image.new("RGB", (w * cols, h * rows), "black")
for i, p in enumerate(fs):
    im = Image.open(p).resize((w, h))
    d = ImageDraw.Draw(im); n = int(re.findall(r"(\d+)", p)[-1])
    d.rectangle([0, 0, 150, 26], fill="black"); d.text((6, 6), f"f{n} {n/30:.1f}s", fill="yellow")
    sheet.paste(im, ((i % cols) * w, (i // cols) * h))
sheet.save(dst, quality=88)
print(dst, len(fs))
