#!/usr/bin/env python3
"""募集要項の表（画像）から、印刷・ダウンロード用のPDFを作る（A4、1ページ）。
使い方: python3 -I tools/make_admission_pdf.py <画像のフォルダ> <出力フォルダ>
  画像は、<名前>.webp。横長（幅≧高さ）はA4横、縦長はA4縦。作成ソフト等の情報は付けず、タイトルだけを付ける。"""
import sys, io
from pathlib import Path
from PIL import Image
from pypdf import PdfReader, PdfWriter

TITLES = {'schedule-honko': '試験日程等（本校試験）', 'okinawa': '地方試験（沖縄会場）の案内', 'selection-method': '選抜方法',
          'apply-documents': '出願に必要な書類', 'apply-payment': '受験料の振込先・出願先', 'exam-info': '入学試験の内容・会場・時間',
          'result-notice': '結果の通知について', 'enrollment-procedure': '入学手続き等（学費・納入日程）',
          'tuition-support': '本校独自の学費支援制度', 'higher-ed-support': '高等教育の修学支援新制度',
          'jasso-loan': '日本学生支援機構 奨学金（貸与型）'}
DPI = 200
A4 = (int(210 / 25.4 * DPI), int(297 / 25.4 * DPI))   # 縦
MARGIN = int(10 / 25.4 * DPI)

def main(src, out):
    src, out = Path(src), Path(out); out.mkdir(parents=True, exist_ok=True)
    for name, title in TITLES.items():
        im = Image.open(src / (name + '.webp')).convert('RGB')
        page = A4 if im.width < im.height else (A4[1], A4[0])
        box = (page[0] - 2 * MARGIN, page[1] - 2 * MARGIN)
        k = min(box[0] / im.width, box[1] / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        canvas = Image.new('RGB', page, 'white')
        canvas.paste(im, ((page[0] - im.width) // 2, MARGIN))     # 上に寄せる
        buf = io.BytesIO(); canvas.save(buf, 'PDF', resolution=DPI, quality=88)
        w = PdfWriter(clone_from=PdfReader(io.BytesIO(buf.getvalue())))
        w.add_metadata({'/Title': title})
        w.metadata  # noqa
        with open(out / (name + '.pdf'), 'wb') as f: w.write(f)
        print(name, (out / (name + '.pdf')).stat().st_size // 1024, 'KB')

if __name__ == '__main__': main(*sys.argv[1:3])
