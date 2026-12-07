# -*- coding: utf-8 -*-
"""Easy CRM Logo 生成器：生成主 Logo（透明底）与网页所需尺寸资源。

设计语言：与网页一致的品牌渐变（#6366f1 -> #8b5cf6）圆角方块 + 白色几何 "E" 字母
         + 右上角四角星（"轻盈高效" 的点缀）。
输出：
  - D:\\作品集\\材料\\Easy CRM logo.png   （1024 透明底，作品集用）
  - static/img/logo.png                   （512，网页侧边栏/登录页用）
  - static/img/favicon.png / favicon.ico  （浏览器图标）
"""
import os

from PIL import Image, ImageDraw

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATERIAL_DIR = r"D:\作品集\材料"
STATIC_DIR = os.path.join(BASE_DIR, "static", "img")

# ---- 4 倍尺寸绘制，再 LANCZOS 缩放抗锯齿 ----
S = 4096
C1 = (99, 102, 241)    # #6366f1
C2 = (139, 92, 246)    # #8b5cf6
WHITE = (255, 255, 255, 255)

tile_box = (320, 320, 3776, 3776)
tile_radius = 400   # Pillow 13 大半径(760)渲染异常，改用 400（=100@1024，约 11.6% 圆角）

# 1) 对角渐变底
grad = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(grad)
for i in range(S):
    t = i / (S - 1)
    col = tuple(int(C1[k] + (C2[k] - C1[k]) * t) for k in range(3)) + (255,)
    gd.line([(i, 0), (i, S)], fill=col)

# 2) 圆角方块蒙版（取 alpha 通道做 L 模式蒙版）
mask = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(mask).rounded_rectangle(tile_box, radius=tile_radius, fill=WHITE)

out = grad.copy()
out.putalpha(mask.getchannel("A"))   # 渐变 + 圆角 alpha（Pillow 12 下 paste+RGBA 蒙版不生效，改 putalpha）

# 3) 白色几何 "E"（竖杠 + 三横杠，圆头）
d = ImageDraw.Draw(out)
RAD = 192
d.rounded_rectangle([1184, 1200, 1568, 2896], radius=RAD, fill=WHITE)            # 竖杠 300..724
d.rounded_rectangle([1184, 1200, 2336, 1584], radius=RAD, fill=WHITE)            # 上横
d.rounded_rectangle([1184, 1856, 2192, 2240], radius=RAD, fill=WHITE)            # 中横（略短）
d.rounded_rectangle([1184, 2512, 2336, 2896], radius=RAD, fill=WHITE)            # 下横

# 4) 右上角四角星点缀
cx, cy, R = 2816, 1248, 384
r2 = int(R * 0.30)
d.polygon([
    (cx, cy - R), (cx + r2, cy - r2), (cx + R, cy), (cx + r2, cy + r2),
    (cx, cy + R), (cx - r2, cy + r2), (cx - R, cy), (cx - r2, cy - r2),
], fill=WHITE)

# 5) 缩放输出
master = out.resize((1024, 1024), Image.LANCZOS)

os.makedirs(MATERIAL_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

master.save(os.path.join(MATERIAL_DIR, "Easy CRM logo.png"))
master.resize((512, 512), Image.LANCZOS).save(os.path.join(STATIC_DIR, "logo.png"))
master.resize((64, 64), Image.LANCZOS).save(os.path.join(STATIC_DIR, "favicon.png"))
master.save(os.path.join(STATIC_DIR, "favicon.ico"),
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)])

print("OK: Easy CRM logo.png ->", MATERIAL_DIR)
print("OK: static/img/logo.png, favicon.png, favicon.ico ->", STATIC_DIR)
