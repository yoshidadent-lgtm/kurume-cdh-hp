#!/usr/bin/env python3
"""静的サイトの生成。data/ と templates/ から HTML・sitemap.xml・robots.txt・404.html を作る。
使い方: python3 tools/build.py（Python標準ライブラリのみ）"""
import json, html, datetime, pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
site = json.loads((ROOT/'data/site.json').read_text(encoding='utf-8'))
pages = json.loads((ROOT/'data/pages.json').read_text(encoding='utf-8'))
_imp = ROOT/'data/imported_pages.json'
if _imp.exists(): pages += json.loads(_imp.read_text(encoding='utf-8'))
oc = json.loads((ROOT/'data/opencampus.json').read_text(encoding='utf-8')) if (ROOT/'data/opencampus.json').exists() else {}
news = json.loads((ROOT/'data/news.json').read_text(encoding='utf-8')) if (ROOT/'data/news.json').exists() else []
_nm = ROOT/'data/news_manual.json'     # 手で足すお知らせ（取り込み直しても消えない）
if _nm.exists(): news = sorted(news + json.loads(_nm.read_text(encoding='utf-8')), key=lambda n: n['date'], reverse=True)
news = sorted(news, key=lambda n: not n.get('pinned'))   # pinned: true のお知らせは、日付に関わらず先頭に固定（並びは保たれる）
tpl = lambda n: (ROOT/'templates'/n).read_text(encoding='utf-8')
YEAR = str(datetime.date.today().year)
e = html.escape

def news_html(R, limit=5):
    if not news: return '<p>お知らせはありません。</p>'
    return '<ul class="news">' + ''.join('<li%s><span>%s</span> <a href="%snews/%s/">%s</a></li>' % (' class="pin"' if n.get('pinned') else '', n['date'].replace('-', '.'), R, n['id'], ('<b class="pin-mark">重要</b>' if n.get('pinned') else '') + e(n['title'])) for n in news[:limit]) + '</ul>'

def describe(body, fallback):
    # 本文の最初の部分から、説明文（約110文字）を作る。取れなければ、サイト全体の説明文。
    txt = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[^>]*>.*?</\1>', '', body, flags=re.S)))).strip()
    txt = re.sub(r'（準備中）[^。]*。', '', txt).replace('【要確認', '').strip()
    return (txt[:108] + '…') if len(txt) > 110 else (txt or fallback)

import hashlib
def _asset_version():
    # CSS・JSの内容から作る短い番号。ファイルを変えると番号が変わり、ブラウザが古い保存を使い続けるのを防ぐ。
    h = hashlib.md5()
    for rel in ('assets/css/style.css', 'assets/js/menu.js'):
        f = ROOT / rel
        if f.exists(): h.update(f.read_bytes())
    return h.hexdigest()[:8]
ASSETV = _asset_version()

def render(slug, title, lead, body, depth, canon_path):
    R = '../' * depth
    nav = ''.join('<a href="%s%s/"%s>%s</a>' % (R, s, ' aria-current="page"' if s == slug else '', e(t)) for s, t in site['nav'])
    cta = site.get('cta')
    if cta: nav += '<a class="cta" href="%s%s/">%s</a>' % (R, cta['slug'], e(cta['label']))
    mbar = ('<nav class="mbar" aria-label="クイックメニュー"><a class="mb-oc" href="%sopencampus/">オープンキャンパス</a>'
            '<a href="%sresults/">合格発表</a><a href="tel:%s">電話</a></nav>' % (R, R, re.sub(r'[^0-9]', '', site['tel'])))
    page = tpl('header.html') + body + tpl('footer.html')
    al = site.get('alert')   # 緊急告知の帯（トップページだけ。data/site.json の alert。enabled を false にすると消える）
    if al and al.get('enabled') and not slug:
        band = ('<div class="alert-band" role="region" aria-label="%s"><div class="wrap"><strong class="alert-label">%s</strong>'
                '<span class="alert-text">%s</span><a class="alert-link" href="%s%s">%s</a></div></div>\n'
                % (e(al['label']), e(al['label']), e(al['text']), R, al['link'], e(al.get('link_label', '詳しくはこちら'))))
        page = page.replace('<header class="site-header">', band + '<header class="site-header">', 1)
    page = page.replace('{{NEWS}}', news_html(R))
    full = site['name_ja'] if not slug else '%s | %s' % (title, site['name_ja'])
    rep = {'{{TITLE}}': e(full), '{{ROBOTS}}': ('<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">\n' if site.get('noindex') else ''), '{{DESC}}': e(describe(body, site['description']) if slug not in ('',) else site['description']), '{{CANON}}': site['origin'] + canon_path,
           '{{BODYCLASS}}': ('home' if not slug else 'page'), '{{OC_DATE}}': e(oc.get('date', '')), '{{OC_TIME}}': e(oc.get('time', '')), '{{OC_CAP}}': e(oc.get('capacity', '')), '{{OC_DEADLINE}}': e(oc.get('deadline', '')), '{{NAV}}': nav, '{{MBAR}}': mbar, '{{FNAV}}': ' / '.join('<a href="%s%s/">%s</a>' % (R, s, e(n)) for s, n in site.get('footer_nav', [])), '{{NAME_JA}}': e(site['name_ja']), '{{ASSETV}}': ASSETV, '{{AFFIL}}': e(site.get('affiliation', '')), '{{NAME_EN}}': e(site['name_en']),
           '{{H1}}': e(title if slug else site['name_en']), '{{LEAD}}': e(lead), '{{ADDRESS}}': e(site['address']),
           '{{TEL}}': e(site['tel']), '{{YEAR}}': YEAR, '{{R}}': R}
    for k, v in rep.items():
        page = page.replace(k, v)
    for k in ('{{OC_DATE}}', '{{OC_TIME}}', '{{OC_CAP}}', '{{OC_DEADLINE}}'):   # 見出しなどに入った分も、置き換える
        page = page.replace(k, rep[k])
    return page.replace('href=""', 'href="./"')

def write(rel, text):
    f = ROOT / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text, encoding='utf-8')

urls = []
for p in pages:
    s = p['slug']; depth = 1 if s else 0
    write((s + '/index.html') if s else 'index.html', render(s, p['title'], p['lead'], p['body'], depth, '/' + (s + '/' if s else '')))
    urls.append(site['origin'] + '/' + (s + '/' if s else ''))

# お知らせ（一覧と各記事）
write('news/index.html', render('news', 'お知らせ', '', '<section class="adm adm-life" id="news"><h2>お知らせ <small>NEWS</small></h2>' + news_html('../', 100) + '</section>', 1, '/news/'))
urls.append(site['origin'] + '/news/')
for n in news:
    write('news/%s/index.html' % n['id'], render('news', n['title'], n['date'].replace('-', '.'), '<section class="news-card">%s</section><p class="news-back"><a class="btn" href="../">お知らせ一覧へ</a></p>' % n['body'], 2, '/news/%s/' % n['id']))
    urls.append(site['origin'] + '/news/%s/' % n['id'])

# 404（どの階層からでも表示できるよう、サイトの根元を絶対パスで指す）
bp = site['base_path']
nf = render('404', 'ページが見つかりません', 'お探しのページは、移動または削除された可能性があります。',
            '<p><a class="btn" href="{{R}}">トップページへ戻る</a></p>', 0, '/404.html')
nf = nf.replace('href="assets/', 'href="%s/assets/' % bp).replace('src="assets/', 'src="%s/assets/' % bp)
nf = nf.replace('href="favicon', 'href="%s/favicon' % bp).replace('src="favicon', 'src="%s/favicon' % bp).replace('href="apple-touch-icon', 'href="%s/apple-touch-icon' % bp)
nf = nf.replace('href="about/', 'href="%s/about/' % bp)
for s, _ in site['nav']:
    nf = nf.replace('href="%s/"' % s, 'href="%s/%s/"' % (bp, s))
nf = nf.replace('href=""', 'href="%s/"' % bp).replace('href="privacy/"', 'href="%s/privacy/"' % bp)
write('404.html', nf)

if site.get('noindex'):
    # 検索に載せない間：サイトマップは作らず、robots.txt で巡回も断る（各ページには noindex も入る）
    sm = ROOT / 'sitemap.xml'
    if sm.exists(): sm.unlink()
    write('robots.txt', 'User-agent: *\nDisallow: /\n')
else:
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + ''.join('<url><loc>%s</loc></url>\n' % u for u in urls) + '</urlset>\n')
    write('robots.txt', 'User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n' % site['origin'])
print('生成しました：%d ページ（検索：%s）' % (len(urls), '載せない（noindex）' if site.get('noindex') else '許可'))

# 公開前の警告：本文に「【要確認」「（準備中）」が残っていないか
import re as _re
_left = {}
for _f in ROOT.rglob('index.html'):
    if 'templates' in _f.parts: continue
    _h = _f.read_text(encoding='utf-8')
    for _k in ('【要確認', '（準備中）'):
        _n = len(_re.findall(_re.escape(_k), _h))
        if _n: _left.setdefault(_k, []).append('%s(%d)' % (_f.parent.name or 'top', _n))
for _k, _v in _left.items(): print('注意：%s が残っているページ：%s' % (_k, '、'.join(_v)))
