# -*- coding: utf-8 -*-
"""Easy CRM v2 Logo 生成器：以「握手」为灵感的品牌标（评审稿）。

设计语言（沿用原 UI 风格）：
  - 品牌渐变 #6366f1 -> #8b5cf6 圆角方块底（135° 对角渐变，圆角 100@1024）
  - 白色几何「握手」图形：两条圆头手臂自左下/右下伸入；后方手（右）带
    三个指节鼓包 + 拇指；前方手（左）覆盖其上 + 拇指；两手交握处留斜向
    细缝；右上角小四角星延续原标品牌记号
  - 4 倍尺寸绘制后 LANCZOS 缩放抗锯齿

用法: python scripts/make_logo_v3.py   （评审稿输出到 docs/logo_v2/，不改网页资源）
"""
import os

from PIL import Image, ImageDraw

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "docs", "logo_v2")

S = 4096
K = S / 1024.0
C1 = (99, 102, 241)
C2 = (139, 92, 246)
WHITE = (255, 255, 255, 255)


def px(v):
    return int(round(v * K))


def build_gradient_tile():
    """135° 渐变（2S 大画布旋转后中心裁剪，四角无空洞）+ 圆角方块 alpha。"""
    big = Image.new("RGBA", (2 * S, 2 * S))
    gd = ImageDraw.Draw(big)
    for i in range(2 * S):
        t = i / (2 * S - 1)
        col = tuple(int(C1[k] + (C2[k] - C1[k]) * t) for k in range(3)) + (255,)
        gd.line([(i, 0), (i, 2 * S)], fill=col)
    big = big.rotate(45, resample=Image.BILINEAR, expand=True)
    w, h = big.size
    grad = big.crop(((w - S) // 2, (h - S) // 2, (w + S) // 2, (h + S) // 2))
    tile = Image.new("L", (S, S), 0)
    ImageDraw.Draw(tile).rounded_rectangle(
        [px(20), px(20), px(1004), px(1004)], radius=px(100), fill=255
    )
    out = grad.copy()
    out.putalpha(tile)
    return out


def bar(canvas, p1, p2, width):
    d = ImageDraw.Draw(canvas)
    d.line([p1, p2], fill=WHITE, width=px(width))
    r = px(width) // 2
    for p in (p1, p2):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=WHITE)


def rrect(canvas, cx, cy, w, h, radius, angle):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        [px(cx - w / 2), px(cy - h / 2), px(cx + w / 2), px(cy + h / 2)],
        radius=px(radius), fill=WHITE,
    )
    layer = layer.rotate(angle, resample=Image.BICUBIC, center=(px(cx), px(cy)))
    canvas.alpha_composite(layer)


def star(canvas, cx, cy, R, r_ratio=0.30):
    r2 = R * r_ratio
    ImageDraw.Draw(canvas).polygon([
        (px(cx), px(cy - R)), (px(cx + r2), px(cy - r2)),
        (px(cx + R), px(cy)), (px(cx + r2), px(cy + r2)),
        (px(cx), px(cy + R)), (px(cx - r2), px(cy + r2)),
        (px(cx - R), px(cy)), (px(cx - r2), px(cy - r2)),
    ], fill=WHITE)


ANG = -11  # 双手倾斜角


def build_logo():
    out = build_gradient_tile()
    hands = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # ---- 两条手臂 ----
    bar(hands, (px(150), px(688)), (px(392), px(636)), 72)
    bar(hands, (px(874), px(688)), (px(632), px(636)), 72)

    # ---- 后方手（右）----
    rrect(hands, 566, 540, 206, 152, 48, ANG)
    # 指节鼓包（顶部，两颗）
    d = ImageDraw.Draw(hands)
    for cx, cy, r in ((545, 460, 26), (600, 450, 26)):
        d.ellipse([px(cx - r), px(cy - r), px(cx + r), px(cy + r)], fill=WHITE)
    # 后方手拇指（顶部偏右伸出）
    rrect(hands, 612, 420, 46, 84, 23, ANG)

    # ---- 前方手（左，覆盖在上）----
    rrect(hands, 448, 552, 200, 150, 46, ANG)
    # 前方手拇指
    rrect(hands, 448, 426, 46, 84, 23, ANG)

    # ---- 两手之间的斜缝（沿前手右缘切开，止于手臂之上）----
    seam = Image.new("L", (S, S), 0)
    sd = ImageDraw.Draw(seam)
    p1, p2 = (px(496), px(430)), (px(592), px(652))
    sd.line([p1, p2], fill=255, width=px(12))
    for p in (p1, p2):
        sd.ellipse([p[0] - px(6), p[1] - px(6), p[0] + px(6), p[1] + px(6)], fill=255)
    a = hands.getchannel("A")
    a = Image.composite(a, Image.new("L", (S, S), 0), seam.point(lambda v: 255 - v))
    hands.putalpha(a)

    out.alpha_composite(hands)
    star(out, 800, 238, 50)
    return out


def save_previews(master):
    os.makedirs(OUT_DIR, exist_ok=True)
    master.save(os.path.join(OUT_DIR, "v3_master.png"))
    master.save(os.path.join(OUT_DIR, "preview.png"))
    for s, name in ((512, "v3_512"), (128, "v3_128"), (48, "v3_48"), (32, "v3_32"), (16, "v3_16")):
        master.resize((s, s), Image.LANCZOS).save(os.path.join(OUT_DIR, name + ".png"))
    print("saved", OUT_DIR)


def main():
    master = build_logo().resize((1024, 1024), Image.LANCZOS)
    save_previews(master)


if __name__ == "__main__":
    main()
