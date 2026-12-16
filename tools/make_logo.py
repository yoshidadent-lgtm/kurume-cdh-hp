#!/usr/bin/env python3
"""ロゴの元の画像から、サイトで使う画像を作る。
使い方: python3 -I tools/make_logo.py
  入力: docs/logo/logo-wide-original.webp（横長：マーク＋学校名）、docs/logo/mark-original.webp（マークだけ、透明）
  出力: assets/images/logo-wide.webp（ヘッダー用）、favicon.ico、favicon-32.png、apple-touch-icon.png
  マークの元の画像は、歯の中に、半透明のしみ（顔を消した跡）があるので、歯の中を白で塗って消す。"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent

def make_wide():
    a = np.asarray(Image.open(ROOT / 'docs/logo/logo-wide-original.webp').convert('RGB')).astype(float)
    a = np.clip(a * 255 / 253, 0, 255)                      # ほぼ白（254）の背景を、真っ白に
    ys, xs = np.where(a.min(axis=2) < 235)
    pad = 14
    x0, y0, x1, y1 = max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, a.shape[1]), min(ys.max() + pad, a.shape[0])
    im = Image.fromarray(a[y0:y1, x0:x1].astype('uint8'))
    im = im.resize((960, round(960 * im.height / im.width)), Image.LANCZOS)
    im.save(ROOT / 'assets/images/logo-wide.webp', 'WEBP', quality=90, method=6)
    print('logo-wide.webp', im.size)

def clean_mark():
    a = np.asarray(Image.open(ROOT / 'docs/logo/mark-original.webp').convert('RGBA')).astype(int)
    mn = a[:, :, :3].min(2); ch = a[:, :, :3].max(2) - mn
    light = ((mn >= 170) & (ch <= 28)) | (a[:, :, 3] < 250)
    lab, _ = ndi.label(light)
    h, w = a.shape[:2]
    core = ndi.binary_erosion(lab == lab[int(h * 0.4), int(w * 0.475)], iterations=1)   # 歯の中（しみを含む）
    a[core] = [255, 255, 255, 255]
    # ほぼ透明の点（ゴミ）を除き、余白をそろえた正方形に
    mask = a[:, :, 3] > 8
    lab, n = ndi.label(mask); sizes = ndi.sum(mask, lab, range(1, n + 1)); keep = lab == (1 + int(np.argmax(sizes)))
    a[~keep] = [0, 0, 0, 0]
    ys, xs = np.where(keep)
    im = Image.fromarray(a.clip(0, 255).astype('uint8'), 'RGBA').crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    s = max(im.size); side = round(s * 1.08)
    sq = Image.new('RGBA', (side, side), (0, 0, 0, 0)); sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    return sq

def make_icons():
    sq = clean_mark()
    sq.resize((32, 32), Image.LANCZOS).save(ROOT / 'favicon-32.png')
    sq.save(ROOT / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
    ap = Image.new('RGBA', (180, 180), 'white'); ap.alpha_composite(sq.resize((180, 180), Image.LANCZOS))
    ap.convert('RGB').save(ROOT / 'apple-touch-icon.png')
    print('icons done')

if __name__ == '__main__':
    make_wide(); make_icons()
