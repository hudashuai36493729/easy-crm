# -*- coding: utf-8 -*-
"""拼接 Logo 评审预览图（白底：大图 + 多尺寸 + 字标锁定组合）。"""
import os

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(BASE, "docs", "logo_v2")

W, H = 1240, 620
BG = (255, 255, 255)
DARK = (30, 34, 48)
GRAY = (120, 128, 145)


def font(size, bold=True):
    path = os.path.join(os.environ["WINDIR"], "Fonts", "msyhbd.ttc" if bold else "msyh.ttc")
    return ImageFont.truetype(path, size, index=0)


def main():
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)

    master = Image.open(os.path.join(DIR, "v4_master.png")).convert("RGBA")
    sheet.paste(master.resize((512, 512), Image.LANCZOS), (44, 40), master.resize((512, 512), Image.LANCZOS))

    # 多尺寸
    x = 620
    label_f = font(20, bold=False)
    for s, y in ((128, 48), (48, 214), (32, 300), (16, 366)):
        img = master.resize((s, s), Image.LANCZOS)
        sheet.paste(img, (x, y), img)
        d.text((x + s + 18, y + s // 2 - 12), f"{s} px", font=label_f, fill=GRAY)

    # 字标锁定组合
    lock = master.resize((88, 88), Image.LANCZOS)
    sheet.paste(lock, (620, 452), lock)
    d.text((730, 448), "Easy", font=font(44), fill=DARK)
    d.text((846, 448), "CRM", font=font(44), fill=(99, 102, 241))
    d.text((732, 505), "轻量 · 高效 · 客户关系管理", font=font(20, bold=False), fill=GRAY)

    out = os.path.join(DIR, "v4_review.png")
    sheet.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
