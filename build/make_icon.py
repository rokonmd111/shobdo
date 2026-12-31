from PIL import Image, ImageDraw, ImageFont
import os
h = os.path.dirname(os.path.abspath(__file__))
im = Image.new("RGBA", (1024, 1024)); d = ImageDraw.Draw(im)
d.rounded_rectangle((32, 32, 992, 992), 230, fill="#f0a32b")
f = ImageFont.truetype(h + "/../src/ui/fonts/HindSiliguri-SemiBold.ttf", 700)
x0, y0, x1, y1 = d.textbbox((0, 0), "শ", font=f)
d.text((512 - (x0 + x1) / 2, 512 - (y0 + y1) / 2), "শ", font=f, fill="#2a1a02")
im.resize((256, 256), Image.LANCZOS).save(h + "/shobdo.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
im.resize((256, 256), Image.LANCZOS).save(h + "/shobdo.png")
