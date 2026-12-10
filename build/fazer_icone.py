"""Desenha o ícone do anão (anaochat.ico) com Pillow. Uso: python build/fazer_icone.py"""
from pathlib import Path
from PIL import Image, ImageDraw

S = 512
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
k = S / 100
def e(x0, y0, x1, y1, c): d.ellipse([x0 * k, y0 * k, x1 * k, y1 * k], fill=c)
def poly(pts, c): d.polygon([(x * k, y * k) for x, y in pts], fill=c)
e(8, 8, 92, 92, "#D6F0E4")                       # fundo (verde Favela)
d.pieslice([22 * k, 60 * k, 78 * k, 112 * k], 180, 360, fill="#2f6b3a")  # corpo
e(26, 24, 74, 72, "#f2c39b")                     # cara
d.pieslice([24 * k, 16 * k, 76 * k, 64 * k], 180, 360, fill="#8a8f98")    # capacete
poly([(22, 40), (10, 28), (26, 36)], "#e8e0c8")  # chifres
poly([(78, 40), (90, 28), (74, 36)], "#e8e0c8")
poly([(28, 52), (34, 82), (50, 90), (66, 82), (72, 52), (62, 64), (50, 66), (38, 64)], "#b5651d")  # barba
e(45, 52, 55, 60, "#e39b78")                     # nariz
d.line([38 * k, 47 * k, 45 * k, 47 * k], fill="#222", width=int(3 * k))
d.line([55 * k, 47 * k, 62 * k, 47 * k], fill="#222", width=int(3 * k))
out = Path(__file__).resolve().parent / "anaochat.ico"
im.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ícone:", out)
