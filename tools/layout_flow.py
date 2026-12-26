"""「卒業までの流れ」（flow）の体裁づくり。文章は変えず、色つきの枠・カードに組み直す。
import_wp.py（取り込み時）と、data/imported_pages.json への直接の適用の、両方から使う。"""
import re

def layout(body):
    m = re.search(r'^<section>卒業までの流れ\s*<h2>CURRICULUM</h2>\s*<p>\s*(.*?)\s*</p>\s*(<p>.*?</p>)\s*(<p>.*?</p>)\s*(.*?)\s*勉強もプライベートも安心\s*<h2>SYSTEM</h2>\s*(<img.*?>)\s*(.*)</section>\s*$', body, re.S)
    if not m: return body
    catch, p1, p2, steps, sysimg, rest = m.groups()
    out = ['<section class="adm adm-life" id="curriculum"><h2>CURRICULUM <small>卒業までの流れ</small></h2>',
           '<p class="adm-catch">%s</p>' % catch, p1, p2]
    cls = {'1年': 'fs-1', '2年': 'fs-2', '3年': 'fs-3', '進路': 'fs-c'}
    for lab in ('1年', '2年', '3年', '進路'):
        r = re.search(r'%s\s*(<img[^>]*>)\s*<h3>(.*?)</h3>\s*(.*?)(?=(?:2年|3年|進路|$)\s*<img|$)' % lab, steps, re.S) if lab != '進路' else re.search(r'進路\s*(<img[^>]*>)\s*<h3>(.*?)</h3>\s*(.*)$', steps, re.S)
        img, h3, txt = r.groups()
        out.append('<article class="fstep %s"><div class="fstep-img">%s</div><div class="fstep-body"><span class="fstep-label">%s</span><h3>%s</h3>%s</div></article>' % (cls[lab], img.replace('photo small', 'photo'), lab, h3, txt.strip()))
    out.append('</section>')
    out.append('<section class="adm adm-flow" id="system"><h2>SYSTEM <small>勉強もプライベートも安心</small></h2>')
    out.append(sysimg)
    for t in re.finditer(r'(?:^|(?<=>))\s*(国家試験対策|進路指導|学生ファーストの教育相談体制)\s*\n(.*?)(?=(?<=>)\s*(?:国家試験対策|進路指導|学生ファーストの教育相談体制)\s*\n|\Z)', rest, re.S):
        out.append('<div class="fcard"><h3>%s</h3>%s</div>' % (t.group(1), t.group(2).strip()))
    out.append('</section>')
    return '\n'.join(out)
