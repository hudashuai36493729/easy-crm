# -*- coding: utf-8 -*-
"""Easy CRM v4 Logo 导出：Phosphor/Fluent 握手剪影 + 品牌渐变底 + 四角星。

- 评审稿: docs/logo_v2/v4_*.png
- 正式资源: static/img/{logo.png,favicon.png,favicon.ico}
- 作品集:  D:\作品集\材料\Easy CRM logo.png

依赖 glyph_raw.png（主图栅格，svg 640）与 glyph_raw_compact.png（favicon 紧凑栅格，svg 780）。
"""
import os
import sys

from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

from make_logo_v3 import S, build_gradient_tile, star  # noqa: E402

OUT_DIR = os.path.join(BASE_DIR, "docs", "logo_v2")
IMG_DIR = os.path.join(BASE_DIR, "static", "img")
MATERIAL_DIR = r"D:\作品集\材料"


def compose(glyph_name):
    glyph = Image.open(os.path.join(OUT_DIR, glyph_name)).convert("RGBA")
    big = glyph.resize((S, S), Image.LANCZOS)
    white = Image.new("RGBA", (S, S), (255, 255, 255, 255))
    white.putalpha(big.getchannel("A"))

    out = build_gradient_tile()
    out.alpha_composite(white)
    star(out, 800, 238, 50)
    return out.resize((1024, 1024), Image.LANCZOS)


def main():
    master = compose("glyph_raw.png")
    master.save(os.path.join(OUT_DIR, "v4_master.png"))
    for s, name in ((512, "v4_512"), (128, "v4_128"), (48, "v4_48"), (32, "v4_32"), (16, "v4_16")):
        master.resize((s, s), Image.LANCZOS).save(os.path.join(OUT_DIR, name + ".png"))

    compact = compose("glyph_raw_compact.png")
    compact.save(os.path.join(OUT_DIR, "v4_compact.png"))

    os.makedirs(IMG_DIR, exist_ok=True)
    master.resize((512, 512), Image.LANCZOS).save(os.path.join(IMG_DIR, "logo.png"))
    compact.resize((64, 64), Image.LANCZOS).save(os.path.join(IMG_DIR, "favicon.png"))
    compact.resize((256, 256), Image.LANCZOS).save(
        os.path.join(IMG_DIR, "favicon.ico"),
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    os.makedirs(MATERIAL_DIR, exist_ok=True)
    master.save(os.path.join(MATERIAL_DIR, "Easy CRM logo.png"))
    compact.resize((256, 256), Image.LANCZOS).save(
        os.path.join(MATERIAL_DIR, "Easy CRM favicon.ico"),
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("exported v4 assets")


if __name__ == "__main__":
    main()
