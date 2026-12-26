#!/usr/bin/env python3
"""WordPress エクスポートXMLから、公開ページ・公開投稿だけを data/ に取り込む。
使い方: python3 -I tools/import_wp.py <XMLのパス>
- 非公開（private）、パスワード付き、下書きは取り込まない。XML自体はリポジトリに置かない。
- 旧テーマ専用の記号（[call_php] など）は「（準備中）」に置き換える。画像・iframe・script は取り込まない。"""
import sys, re, json, pathlib, html, xml.etree.ElementTree as ET
from html.parser import HTMLParser
ROOT = pathlib.Path(__file__).resolve().parent.parent
ns = {'wp': 'http://wordpress.org/export/1.2/', 'content': 'http://purl.org/rss/1.0/modules/content/'}
# 旧スラッグ → 新スラッグ（ホームは別途、手で作る）
SLUG = {'school': 'about', 'dental-hygienist': 'dental-hygienist', 'flow': 'flow', 'employment': 'career', 'admission': 'admission',
        'curriculum': 'curriculum', 'access': 'access', 'contact': 'contact', 'opencampus-contact': 'opencampus',
        'document-request': 'document-request', 'school-tour': 'school-tour', 'document': 'document', 'reunion_mail': 'alumni',
        'equipment': 'facilities', 'interview': 'interview', 'faq': 'faq', 'page-2465': 'dormitory', 'page-2482': 'results'}
# 旧サイトの画像 → 新サイトで使う画像（ユーザーから受領したもののみ）。ここにない画像は取り込まない。
IMGMAP = {  # 旧パス: (新パス, alt, 幅, 高さ, class)
    'images/dental-hygn/job_img01.jpg': ('assets/images/dental-hygienist/job-prevention-2.webp', '歯科予防処置の実習。歯石を取り除く学生', 500, 417, 'photo'),
    'images/dental-hygn/job_img02.jpg': ('assets/images/dental-hygienist/job-assistant-2.webp', '歯科診療補助の実習。診療を見学し、補助を学ぶ学生', 500, 417, 'photo'),
    'images/dental-hygn/job_img03.jpg': ('assets/images/dental-hygienist/job-guidance-3.webp', '歯科保健指導の実習。歯の模型を手に、ブラシで説明する学生', 500, 417, 'photo'),
    'images/dental-hygn/job_img04.jpg': ('assets/images/dental-hygienist/job-oralcare-4.jpg', '口腔健康管理の実習。高齢者の人形に、口腔ケアを行う学生', 500, 417, 'photo'),
    # 「卒業までの流れ」。対応は、旧サイトの並び順（flow_02t〜05t）からの推定。要確認。
    'images/admission/flow_05t.jpg': ('assets/images/flow/year1-3.webp', '1年次の授業の様子', 800, 600, 'photo small'),
    'images/admission/flow_02t.jpg': ('assets/images/flow/year2-2.webp', '2年次の実習の様子', 800, 600, 'photo small'),
    'images/admission/flow_04t.jpg': ('assets/images/flow/year3-2.webp', '3年次の授業の様子', 800, 600, 'photo small'),
    'images/admission/flow_03t.jpg': ('assets/images/flow/career-2.webp', '式典で証書を受け取る学生の様子', 800, 600, 'photo small'),
    'images/dental-hyg_img02.png': ('assets/images/flow/school-life.webp', '学校行事（ボウリング大会・修学旅行・スポーツ大会）の様子', 1000, 500, 'photo'),
    'images/canpus_image1.png': ('assets/images/opencampus/opencampus.webp', 'オープンキャンパスの様子', 1002, 387, 'photo'),
    # 学校案内と歯科衛生士についての、両方で使う画像
    'images/dental-hyg_img01.png': ('assets/images/shared/dental-hygienist-collage.webp', '卒業生の戴帽式、学校行事、実習の様子を集めた写真', 1000, 500, 'photo'),
    'images/dental-hygn/whats_img01.jpg': ('assets/images/shared/students-suits.jpg', 'スーツ姿の本校の学生', 480, 400, 'photo med'),
    # 学校案内。「学校の特長」の写真は、旧サイトの本文の並び順（01〜04）と、受領した順が一致するものと推定。要確認。
    'images/school/dr_photo.jpg': ('assets/images/about/principal-2.webp', '学校長 首藤 俊介', 480, 576, 'photo principal'),
    'images/school/school_point_img01.jpg': ('assets/images/about/point-01-tools-2.webp', '実習室の歯科用ユニット。器具を並べたトレーが、ユニットの台に載っている', 480, 380, 'photo med'),
    'images/school/school_point_img02.jpg': ('assets/images/about/point-02-2.webp', '実習で、口の中を診る学生と、記録をとる学生', 480, 380, 'photo med'),
    'images/school/school_point_img03.jpg': ('assets/images/about/point-03-2.webp', '歯科衛生学シリーズの教科書', 480, 380, 'photo med'),
    'images/school/school_point_img04.jpg': ('assets/images/about/point-04-kaigo-2.webp', '介護職員初任者研修の実習の様子。ベッドでの介助を学ぶ学生たち', 480, 380, 'photo med'),
    'images/school/point_02.svg': ('assets/images/about/stat-offers-2.svg', '新卒有効求人倍率 23.1倍（全衛協 2026年6月発表）', 400, 138, 'stat'),
    'images/school/point_01.svg': ('assets/images/about/stat-employment.svg', '卒業後の進路決定率 100%', 400, 138, 'stat'),
    # 女子指定寮のチラシ（外部広告）。旧サイトでは、本文でなくアイキャッチ・ギャラリー側にあった可能性があるため、APPEND で置く。
}
# ページ末尾に足す文章（旧サイトの iframe の地図は、外部読み込みになるため、リンクに替える）
PREPEND = {'opencampus': '''<section><h2>次回のオープンキャンパス</h2>
<table class="info">
<tr><th>日程</th><td><strong>{{OC_DATE}}</strong></td></tr>
<tr><th>時間</th><td>{{OC_TIME}}</td></tr>
<tr><th>参加費</th><td>無料（服装は自由です）</td></tr>
<tr><th>定員</th><td>各回{{OC_CAP}}</td></tr>
<tr><th>お申込み</th><td>{{OC_DEADLINE}}にお申し込みください。</td></tr>
</table>
<h3>こんなことができます</h3>
<ul>
<li>友人や保護者の方との参加も、大歓迎です。</li>
<li>寮の見学ができます（ご希望の方）。</li>
<li>オープンキャンパスにご参加いただくと、受験料が1万円免除になります。</li>
<li>リピーターの方には、面接指導などの特典があります。</li>
</ul>
<h3>当日のスケジュール</h3>
<ul class="schedule">
<li><strong>10:30〜　受付・全体説明会</strong><br>学校紹介や入試・学費等についての説明を行います。</li>
<li><strong>11:00〜　体験実習</strong><br>スケーリングやシーラント、歯のストラップづくりなどの体験を行います。</li>
<li><strong>12:00〜　在校生との懇談会</strong><br>在校生との楽しい懇談会です。リアルな学生生活が聞けます。</li>
<li><strong>13:00〜　閉会</strong><br>閉会後に、希望者に対して、個別相談や学生寮の見学を実施します。</li>
</ul>
<h3>体験プログラム</h3>
<ul>
<li><strong>スケーリング：</strong>模型の歯石をとって、ピカピカにしてみよう！</li>
<li><strong>シーラント：</strong>歯をプラスチック樹脂で埋めてみよう！　作ったものは持ち帰れるよ！</li>
<li><strong>型取り（歯のストラップづくり）：</strong>専用の材料を使って、歯のストラップを作ってみよう！</li>
<li><strong>レジン充填：</strong>虫歯部分を削って、その部分にレジン（白い樹脂）を埋め込んでみよう！</li>
</ul>
<h3>オープンキャンパスのチラシ</h3>
<div class="flyers">
<a href="{{R}}assets/images/opencampus/flyer-1.webp"><img src="{{R}}assets/images/opencampus/flyer-1.webp" alt="オープンキャンパスのチラシ（表）。2026-2027年度の開催日、時間、定員、特典、アクセス。内容は、このページの上の表と文章をご覧ください。" loading="lazy" width="1075" height="1520"></a>
<a href="{{R}}assets/images/opencampus/flyer-2.webp"><img src="{{R}}assets/images/opencampus/flyer-2.webp" alt="オープンキャンパスのチラシ（裏）。当日のスケジュール、体験プログラム、本校の7つの強み。" loading="lazy" width="1075" height="1520"></a>
</div>
<p><a href="{{R}}assets/pdf/opencampus-flyer-2026-2027.pdf" target="_blank" rel="noopener">チラシ（PDF・2ページ）を開く</a></p>
</section>'''}
APPEND = {'results': '''<section><p><img class="photo" src="{{R}}assets/images/results/2026-12.webp" alt="令和9年度入学生 一般選抜（1回）・社会人選抜（2回）・総合型選抜（4回） 入学試験結果。合格番号は、2401、2403。" loading="lazy" width="2000" height="1125"></p>
<h3>令和9年度入学生 一般選抜（1回）・社会人選抜（2回）・総合型選抜（4回） 入学試験結果</h3></section>''', 'dormitory': '''<section><p><a href="{{R}}assets/images/dormitory/villa-mary-flyer.jpg"><img class="photo flyer" src="{{R}}assets/images/dormitory/villa-mary-flyer.jpg" alt="女子指定寮 Villa Mary（ヴィラマリア）のチラシ。内容は、下の文章をご覧ください。" loading="lazy" width="1414" height="2000"></a></p>
<p><small>画像をクリックすると、大きく表示されます。（2024年のチラシです。最新の内容は、管理会社へお問い合わせください。）</small></p></section>
<section><h3>チラシの内容（文字での案内）</h3>
<table class="info">
<tr><th>寮名</th><td>Villa Mary（ヴィラマリア）</td></tr>
<tr><th>所在地</th><td>福岡県久留米市日吉町29-5</td></tr>
<tr><th>交通</th><td>学校まで徒歩約12分／西鉄久留米駅まで徒歩5分／福岡（天神）まで電車で約30分</td></tr>
<tr><th>家賃（月額）</th><td>41,500円（夕食付・平日のみ）／34,000円（食事なし）</td></tr>
<tr><th>建物・設備</th><td>SRC（鉄骨鉄筋コンクリート）13階建、オートロック、防犯カメラ、24時間機械警備体制（ALSOK）、駐輪場あり、インターネット利用可、男性の出入り禁止、風呂・トイレ別</td></tr>
<tr><th>備え付けの家具・家電</th><td>冷蔵庫、洗濯機、電子レンジ、照明、テーブル、ベッド、エアコン</td></tr>
<tr><th>見学・お問い合わせ</th><td>西日本産業（株）　TEL 0942-39-3211　福岡県久留米市花畑3丁目3-3（定休日：毎週水曜日）。モデルルームの見学ができます。</td></tr>
</table>
<p>【この物件は、本校が所有している寮ではありません。管理会社へ委託している寮になります。】</p></section>''', 'access': '''<section><h3>最寄駅・空港からのアクセス（図の内容）</h3><ul>
<li>福岡空港 → 久留米インター：45分 → 学校：車で15分</li>
<li>JR鹿児島本線 博多駅 → JR久留米駅：特急で30分 → 学校：徒歩20分、車で5分</li>
<li>西鉄大牟田線 福岡（天神）駅 → 西鉄久留米駅：特急で30分 → 学校：徒歩20分、車で5分</li>
<li>西鉄大牟田線 大牟田駅 → 西鉄久留米駅：特急で30分</li>
<li>西鉄櫛原駅 → 学校：徒歩10分</li></ul>
<p><a class="btn" href="https://www.google.com/maps/search/?api=1&amp;query=%E4%B9%85%E7%95%99%E7%B1%B3%E6%AD%AF%E7%A7%91%E8%A1%9B%E7%94%9F%E5%B0%82%E9%96%80%E5%AD%A6%E6%A0%A1%20%E7%A6%8F%E5%B2%A1%E7%9C%8C%E4%B9%85%E7%95%99%E7%B1%B3%E5%B8%82%E6%AB%9B%E5%8E%9F%E7%94%BA98" target="_blank" rel="noopener noreferrer">Googleマップで見る</a></p></section>'''}
NEWS_APPEND = {'3022': '''<p><a href="{{R}}assets/images/news/parking-map-2026.webp"><img class="photo" src="{{R}}assets/images/news/parking-map-2026.webp" alt="本校駐車場の案内図。駐車場は①②の2か所。詳しくは下の文章をご覧ください。" loading="lazy" width="2000" height="1414"></a></p>
<ul><li>お車でお越しの際には、駐車場がありますので、お気をつけてご来校ください。</li>
<li>道幅が狭いので、ご注意ください。</li>
<li>7:00〜9:00、16:00〜18:00 の時間帯は、図の赤い矢印の向きのみの一方通行です。</li></ul>'''}
TITLES = {'page-2465': '女子指定寮のご案内'}  # 旧サイトの管理用の名前（外部広告（女子寮））を、公開向けの見出しに替える
KEEP = {'p','h2','h3','h4','h5','ul','ol','li','table','thead','tbody','tr','th','td','a','strong','b','em','br','dl','dt','dd','blockquote'}
DROP = {'script','style','iframe','img','form','input','button','select','textarea','svg','noscript','video','audio'}
# 申込みフォーム（旧：Contact Form 7）の場所に出す案内。フォームが用意できたら、リンクに差し替える。
FORM_NOTICE = ('<p class="notice"><strong>オンラインのお申込みフォームは、準備中です。</strong><br>'
               '恐れ入りますが、お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）、'
               'または FAX（0942-32-7052）で、お申込み・お問い合わせください。</p>')
JOB_NOTICE = ('<p class="notice"><strong>求人票の様式は、準備中です。</strong><br>'
              'お問い合わせは、久留米歯科衛生専門学校 求人係（電話 <a href="tel:0942346116">0942-34-6116</a>）まで、お願いします。</p>')
PENDING = '<p class="pending">（準備中）この部分は、新サイトで作り直します。</p>'

class Clean(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.out = []; self.skip = 0; self.stack = []
    def handle_starttag(self, t, a):
        if t == 'img':
            m = IMGMAP.get(dict(a).get('src') or '')
            if m and not self.skip: self.out.append('<img class="%s" src="{{R}}%s" alt="%s" loading="lazy" width="%d" height="%d">' % (m[4], m[0], m[1], m[2], m[3]))
            return
        if t in DROP: self.skip += 1 if t not in ('img','input') else 0; return
        if self.skip: return
        if t == 'h1': t = 'h2'
        if t in KEEP:
            at = ''
            if t == 'a':
                h = dict(a).get('href') or ''
                if h.startswith(('http://', 'https://', 'mailto:', 'tel:')) or h.startswith('[hurl]'):
                    at = ' href="%s"' % html.escape(fixlink(h)) + (' target="_blank" rel="noopener noreferrer"' if h.startswith('http') and 'kurume-dental.or.jp' not in h else '')
            self.out.append('<%s%s>' % (t, at)); self.stack.append(t) if t not in ('br',) else None
    def handle_endtag(self, t):
        if t in DROP: self.skip = max(0, self.skip - 1) if t not in ('img','input') else self.skip; return
        if self.skip: return
        if t == 'h1': t = 'h2'
        if t in KEEP and t != 'br': self.out.append('</%s>' % t)
    def handle_startendtag(self, t, a):
        if t == 'br' and not self.skip: self.out.append('<br>')
    def handle_data(self, d):
        if not self.skip: self.out.append(re.sub(r'\n\s*\n', '<br><br>', html.escape(d)))

LOCAL_FILES = {'2025main.pdf': 'assets/pdf/hogosha-2025-main.pdf', '2025submain.pdf': 'assets/pdf/hogosha-2025-submain.pdf', '1P-2P2025.pdf': 'assets/pdf/hogosha-2025-1p-2p.pdf', '3P-4P2025.pdf': 'assets/pdf/hogosha-2025-3p-4p.pdf', '5P-6P2025.pdf': 'assets/pdf/hogosha-2025-5p-6p.pdf', '7P-8P2025.pdf': 'assets/pdf/hogosha-2025-7p-8p.pdf', '9P-10P2025.pdf': 'assets/pdf/hogosha-2025-9p-10p.pdf', 'admission2026001.pdf': 'assets/pdf/admission-2026-essay-topics.pdf', 'ParkingMap2026ver2.png': 'assets/images/news/parking-map-2026.webp'}

def fixlink(h):
    h = h.replace('[hurl]', '')
    for k, v in LOCAL_FILES.items():
        if h.endswith('/' + k): return '{{R}}' + v
    m = re.match(r'https?://(?:www\.)?kurume-dental\.or\.jp/kdhs/?(.*)$', h)
    if m or not h.startswith(('http', 'mailto', 'tel')):
        path = (m.group(1) if m else h).strip('/').split('/')[-1]
        return '{{R}}' + SLUG.get(path, path) + '/' if path in SLUG else ('{{R}}' if not path else h)
    return h

# NextGEN Gallery（[ngg ... ids="N"]）→ 受領した写真のギャラリー。ids と受領したフォルダの対応（旧サイトの本文の並び順と、ZIPの名前の番号が一致）
NGG = {'1': ('shinsatsu', '診察室'), '3': ('hall', '多目的大ホール'), '4': ('library', '2F図書室'), '5': ('kiso', '4F基礎実習室'), '6': ('shinkan', '教室')}

# テーマ側（[call_php file=...]）にあった文章のうち、ユーザーから受け取ったもの。ファイル名 → HTML
PROVIDED = {'principal-message': '''<p>歯科衛生士は国家資格であり社会より求められる職業です。<br>
高齢化社会の到来により、口腔内の管理が体全体の健康の維持、健康寿命の延長に繋がることが認識されています。一般歯科のみならず、介護の現場でも歯科衛生士の重要性、需要は増加しています。</p>
<p>久留米歯科衛生専門学校では時代に即したカリキュラム、最新の設備、歯科医師会立を生かした経験ある講師陣、豊富な実習病院、学びやすい学費の設定で歯科衛生士を志す皆さんを受け入れております。</p>
<p>本校では将来、仕事に誇りを持ち充実した生活を送れるように、必要な知識を深め、人としての信頼を得ることが出来る人材を育成することが私どもの使命と考えており、歯科衛生士という国家資格を取得し将来活躍するための基礎力と実践力の取得を目指します。</p>'''}

def doc_img(name, alt):
    # 募集要項の表は、画像を埋め込まず、PDFへのリンク（ボタン）で案内する（本文と二重に見えるため。2026-12-14）。
    # PDF（assets/pdf/admission/）は、tools/make_admission_pdf.py で画像から作る。alt は使わない。
    u = '{{R}}assets/pdf/admission/%s.pdf' % name
    return '<p class="doc-link"><a class="btn doc-btn" href="%s" target="_blank" rel="noopener">%sを見る<small>（PDF・別の画面で開きます）</small></a></p>' % (u, DOC_LABEL[name])

DOC_LABEL = {'schedule-honko': '試験日程等（本校試験）', 'okinawa': '地方試験（沖縄会場）の案内', 'selection-method': '選抜方法', 'apply-documents': '出願に必要な書類', 'apply-payment': '受験料の振込先・出願先', 'exam-info': '入学試験の内容・会場・時間', 'result-notice': '結果の通知について', 'enrollment-procedure': '入学手続き等（学費・納入日程）', 'tuition-support': '本校独自の学費支援制度', 'higher-ed-support': '高等教育の修学支援新制度', 'jasso-loan': '日本学生支援機構 奨学金（貸与型）'}

# 入試ページの [call_php file=...] のうち、募集要項（令和9年度）のPDFから作った画像。ファイル名 → 画像。
ADMISSION_IMG = {
    'admission_file2': [('schedule-honko', '試験日程等（本校試験）の表。学校推薦型選抜（指定校推薦・高校推薦）、総合型選抜（1〜5回）、一般選抜（1・2回）、社会人選抜（1〜3回）ごとの、試験日、願書受付期間、試験科目、合格発表、入学手続きの日程。受付は9時から9時40分、試験開始は10時から。')],
    'admission_file3': [('selection-method', '選抜方法の表。入試区分ごとに、推薦書、調査書、面接（口頭試問を含む）、作文、事前提出課題、学力試験（国語）などの結果を総合的に評価します。')],
    'admission_file10': [('okinawa', '地方試験（沖縄会場）の案内。1回は9月20日（日）のAO選抜、2回は11月15日（日）の学校推薦型選抜・総合型選抜・社会人選抜。試験科目は面接（口頭試問を含む）。会場は那覇尚学院 別館（那覇市泊2丁目16-3）。願書受付期間、合格発表、入学手続きの表つき。')],
    'admission_file4': [('apply-documents', '出願に必要な書類の表。入学願書、調査書、推薦書、自己推薦書、事前提出課題、エントリーシート、照合票、受験票、返信封筒について、入試区分ごとの要否と内容。'),
                        ('apply-payment', '入学試験受験料の振込先（西日本シティ銀行 久留米営業部、普通 1927076、名義 久留米歯科衛生専門学校）、出願先（〒830-0013 福岡県久留米市櫛原町98 久留米歯科衛生専門学校）、受験票の交付について。')],
    'admission_file5': [('exam-info', '入学試験の表。入試区分ごとの入試内容、会場（本校 口腔保健センター棟、沖縄は那覇尚学院 別館）、受付時間、試験開始時間。')],
    'admission_file6': [('result-notice', '結果の通知について。合格発表当日に本校ホームページに合格者の受験番号を掲載し、本人宛に合否通知書を郵送します。電話での合否の照会は、すべてお断りしています。')],
    'admission_file7': [('enrollment-procedure', '入学手続き等。学費等（入学金、授業料、実習費、一括徴収金、毎月校納金）の納入時期と金額の表、納入の日程、制服購入費、その他必要経費、備考。')],
    'admission_file8': [('tuition-support', '本校独自の学費支援制度。受験料特待制度、特待制度（家族特典、歯科助手講習会受講特典、社会人選抜特典、地方試験特典）、奨学金制度、申請等について。本校へのお問い合わせ先つき。')],
    'admission_file9': [('higher-ed-support', '高等教育の修学支援新制度について。授業料・入学金の減免と給付型奨学金（返還義務なし）の支給。支援額、申請の時期。')],
    'admission_file11': [('jasso-loan', '日本学生支援機構 奨学金（貸与型）。第一種（無利子）・第二種（有利子）の貸与額、申込みの時期、支給開始。')],
}
for _k, _v in ADMISSION_IMG.items():
    PROVIDED[_k] = ''.join(doc_img(n, a) for n, a in _v)
# 文章で受け取った・読み取った部分
# ユーザーから受領（旧サイトの管理画面の内容。2026-11-20）。文言は、受領したとおり。
# 学校案内の「カリキュラム」（school-curriculum）。ユーザーから受領（旧サイトの管理画面の内容、2026-11-20）。
PROVIDED['school-curriculum'] = '''<h4>一般教育</h4>
<p>幅広い視野と教養を身につけるため、人文科学・社会科学・自然科学・ 外国語をカリキュラムに組み込んでいます。<br>
また、OA化時代に対応するICT学習、歯科医師のアシスタントとしての秘書教育など一般 社会でも優秀な人材となるよう教育しています。</p>
<p><strong>［科目］</strong><br>心理学・倫理学・生物学・化学・英会話・情報処理論</p>
<h4>専門教育</h4>
<p>現在の歯科医療は社会の要望に応えて、その内容が高度化・精密化しています。<br>
本校では、優秀な教員に加え大学教授陣の指導のもと、豊富な実習・講義により社会ですぐに役立つ実践力を身に付けます。</p>
<p>1年生に歯科医学に関する 基礎から徐々に専門的な歯科知識と技術を習得し、2・3年生には校内の除石実習、 校外では大学付属病院・歯科医院・老人保健施設などで臨床実習を行います。 介護職員初任者研修資格習得やコンピュータによる実習など、より深く実践的に学びます。歯科衛生士の質の向上および地位の向上に努め、国家試験合格を目指します。</p>
<p><strong>［科目］</strong><br>歯科衛生士概論・解剖学・口腔解剖学・組織学・生理学・病理学・微生物学・薬理学・口腔衛生学・公衆衛生学・栄養指導・衛生行政・社会福祉・歯科臨床概論・歯科保存修復学・歯科補綴学・口腔外科学・小児歯科学・歯科矯正学・歯科予防処置・歯科診療補助・歯科保健指導・臨床実習</p>'''
# PDFの一覧（リンク）。ファイルの大きさとページ数は、ファイルから数える。
def pdf_list(rows):
    from pypdf import PdfReader
    import os
    out = []
    for path, title in rows:
        f = ROOT / path; kb = os.path.getsize(f) / 1024
        size = ('%.1fMB' % (kb / 1024)) if kb >= 1024 else ('%dKB' % round(kb))
        out.append('<li><a href="{{R}}%s" target="_blank" rel="noopener">%s</a>（PDF・%dページ・%s）</li>' % (path, title, len(PdfReader(f).pages), size))
    return '<ul class="files">%s</ul>' % ''.join(out)

# 学校案内「大学等修学支援法による公開情報」（school_file）。2026-12-26 から、PDFの一覧は専用ページ（data/pages.json の disclosure、手で管理）に移した。ここの _DISCLOSURE_LIST は、PDFを足すときの元の一覧（書き出しには使わない）。ユーザーから受領したPDF。貸借対照表は、手書きのメモ・蛍光ペンのある写しだったため、保留。
PROVIDED['school_file'] = '<p>大学等修学支援法に基づく公開情報（資料10点）は、専用のページにまとめています。</p>\n<p class="doc-link"><a class="btn" href="{{R}}disclosure/">公開情報のページを見る</a></p>'
_DISCLOSURE_LIST = pdf_list([
    ('assets/pdf/disclosure/01-faculties-overview.pdf', '確認申請を行う年度において設置している学部等の一覧・学校概要'),
    ('assets/pdf/disclosure/02-practical-experience-teachers.pdf', '実務経験のある教員等の授業科目一覧'),
    ('assets/pdf/disclosure/03-form-2.pdf', '様式第2号（実務経験のある教員等による授業科目の配置、外部人材の意見、成績評価の方針、財務・経営情報、学生の支援状況など）'),
    ('assets/pdf/disclosure/04-syllabus.pdf', '授業計画（教授要綱）'),
    ('assets/pdf/disclosure/05-graduation-policy.pdf', '卒業認定に関する方針'),
    ('assets/pdf/disclosure/06-grade-distribution-r7.pdf', '客観的な指標に基づく成績の分布状況を示す資料（令和7年度 第1学年）'),
    ('assets/pdf/disclosure/07-business-report-r7.pdf', '事業報告書（令和7年度）一般社団法人久留米歯科医師会'),
    ('assets/pdf/disclosure/08-audit-report-r7.pdf', '監査報告（令和7年度）一般社団法人久留米歯科医師会'),
    ('assets/pdf/disclosure/09-profit-loss-r5-r7.pdf', '損益計算書（令和5〜7年度）久留米歯科衛生専門学校'),
    ('assets/pdf/disclosure/10-net-assets-statement-r5-r7.pdf', '正味財産増減計算書内訳表（令和5〜7年度）'),
])
# 求人・見学実習ページ「見学実習資料」（recruitng_file3）
PROVIDED['recruitng_file'] = JOB_NOTICE     # 新卒者の求人票の様式（未受領）
PROVIDED['recruitng_file2'] = JOB_NOTICE    # 既卒者の求人票の様式（未受領）
PROVIDED['recruitng_file3'] = pdf_list([
    ('assets/pdf/forms/visit-practice-request.pdf', '本校学生の見学実習について（お願い）'),
    ('assets/pdf/forms/visit-practice-application.pdf', '見学実習生申込書'),
])
PROVIDED['admission_qualifications'] = '''<ul>
<li>高等学校卒業者及び同等の資格を有する者、または2027年（令和9年）3月に高等学校卒業見込みの方</li>
<li>文部科学大臣が指定した方</li></ul>'''
PROVIDED['qualifications_repeat_method'] = '''<ul>
<li>入学後の専門的な知識・技術を学ぶために必要な学習意欲と基礎的な学力、技能を有している人</li>
<li>本校の教育理念と目標を理解し、校訓である「清さ、正しさ、優しさ」を大切にして、主体的・積極的に学び、自分自身を成長させようとする意欲と情熱を有している人</li>
<li>他者を思いやり、コミュニケーションをとおして相互理解に努め、積極的に他者と協働する意欲・態度を有している人</li>
<li>医療人、歯科衛生士としての自覚を持ち、生涯にわたり口腔保健の向上をとおして地域社会に貢献する意欲と情熱を有している人</li></ul>'''
PROVIDED['admission_file'] = '''<h4>指定校推薦入学試験の出願方法</h4><ul>
<li>2027年（令和9年）3月高等学校卒業見込みの方</li>
<li>在学中の学業成績が評定平均値3.2以上の方（3年1学期終了まで）</li>
<li>3年間の欠席が20日以内の方（3年1学期終了まで）</li></ul>
<h4>高校推薦入学試験の出願方法</h4><ul>
<li>2027年（令和9年）3月高等学校卒業見込みの方</li>
<li>在学中の学業成績が評定平均値3.0以上の方（3年1学期終了まで）</li></ul>
<h4>自己推薦入学試験の出願方法</h4><ul>
<li>生徒会役員、部活責任者、ボランティア活動や地域活動などを続けている方</li>
<li>趣味や特技、文学、音楽、スポーツ等で自己アピールできる方</li>
<li>社会人としての経験があり、専門職への興味を持つ方</li>
<li>本校のオープンキャンパスや学校見学に参加するなど、強い関心を持ち入学を希望される方</li></ul>'''
PROVIDED['qualifications_repeat_method_5'] = '''<ol><li>入学予定者に対して、令和9年2月上旬頃、本校への登校日を設けます。（詳細については、後日入学予定者宛に連絡します）</li>
<li>当日は制服・実習服・シューズ等の採寸、心構えや身だしなみなど「入学前ガイダンス」を行います。</li></ol>'''

def gallery_html(gid):
    from PIL import Image
    d, name = NGG[gid]; base = ROOT / 'assets/images/facilities' / d
    items = []
    for f in sorted(base.glob('[0-9][0-9].jpg')):
        w, h = Image.open(f).size; t = Image.open(base / ('thumb-' + f.name)).size
        items.append('<a href="{{R}}assets/images/facilities/%s/%s"><img src="{{R}}assets/images/facilities/%s/thumb-%s" alt="%sの様子（%s）" loading="lazy" width="%d" height="%d"></a>'
                     % (d, f.name, d, f.name, name, f.stem.lstrip('0'), t[0], t[1]))
    return '<div class="gallery">%s</div>' % ''.join(items)

def clean(src):
    galleries = {}
    src = src.replace('[hurl]', 'https://kurume-dental.or.jp/kdhs/')   # 旧テーマの内部リンクの印。他の仮記号と間違えて消されないよう、先に変換する
    def _p(m):
        k = '@@PROVIDED-%s@@' % m.group(1)
        if m.group(1) in PROVIDED: galleries[k] = PROVIDED[m.group(1)]; return k
        return m.group(0)
    src = re.sub(r"\[call_php\s+file=[\"']([^\"']+)[\"']\s*\]", _p, src)
    def _g(m):
        k = '@@GALLERY%s@@' % m.group(1)
        if m.group(1) in NGG: galleries[k] = gallery_html(m.group(1)); return k
        return m.group(0)
    src = re.sub(r'\[ngg[^\]]*?ids="(\d+)"[^\]]*\]', _g, src)
    src = re.sub(r"\[call_php[^\]]*\]", '@@PENDING@@', src)
    src = re.sub(r"\[contact-form-7[^\]]*\]", '@@FORM@@', src)
    src = re.sub(r"\[(?:ngg|gallery|[a-z_]+)[^\]]*\]", '@@PENDING@@', src)
    c = Clean(); c.feed(src); out = ''.join(c.out).replace('@@PENDING@@', PENDING).replace('@@FORM@@', FORM_NOTICE)
    for k, v in galleries.items(): out = out.replace(k, v)
    out = re.sub(r'<(ul|ol)>\s*(<(?:ul|ol)>)', r'\2', out); out = re.sub(r'(</(?:ul|ol)>)\s*</(?:ul|ol)>', r'\1', out)   # 旧サイトの <ul> の中に <ul> が入る形を直す
    out = re.sub(r'((?:\s*<a href="[^"]*">[^<]{1,24}</a>){3,})',
                 lambda m: '<p class="btnrow">%s</p>' % re.sub(r'<a href=', '<a class="btn sub" href=', m.group(1).strip()), out)
    # 見出し・リスト・表などの前後にある、余分な改行（<br>）を取る（旧サイトの文章に多い）
    out = re.sub(r'(?:<br>\s*)+(?=<(?:h[2-6]|ul|ol|p|table|div|section)\b)', '', out)
    out = re.sub(r'(</(?:h[2-6]|ul|ol|p|table|div|section)>)\s*(?:<br>\s*)+', r'\1', out)
    out = re.sub(r'(?:<br>\s*)+$', '', out.strip())
    out = re.sub(r'<(ul|ol)>\s*</\1>', '', out)                                                    # 空のリスト
    out = re.sub(r'<(\w+)>\s*</\1>', '', out)                      # 空タグ
    out = re.sub(r'<p>\s*(<p class="pending">.*?</p>)\s*</p>', r'\1', out, flags=re.S)
    if '<li>' not in out: out = re.sub(r'</?(ul|ol)>', '', out)
    out = re.sub(r'(?:<br>\s*){3,}', '<br><br>', out)
    out = re.sub(r'<p>\s*(<br>\s*)*</p>', '', out)
    out = re.sub(r'<(ul|ol)>((?:(?!<li>).)*?)</\1>', r'<p>\2</p>', out, flags=re.S)  # li のない ul
    # 文字のみ（ブロックタグなし）の塊を段落に
    if not re.search(r'<(p|h\d|ul|ol|table|dl)\b', out): out = '<p>%s</p>' % out
    return out.strip()

# ページごとの差し替え（2026-12-14：学校案内の1枚目を、3枚の写真を並べた形に）
PAGE_FIXES = {'dental-hygienist': [('<img class="photo med" src="{{R}}assets/images/shared/students-suits.jpg" alt="スーツ姿の本校の学生" loading="lazy" width="480" height="400">', '<figure class="fig-wide"><img src="{{R}}assets/images/about/about-students-ai.webp" alt="校舎の前に並んで笑顔を見せる、4人の女子学生。実習の白衣と、通学の服装（AI生成の画像）" loading="lazy" width="960" height="540"><figcaption class="imgnote">imageAI</figcaption></figure>'),
                     ('<img class="photo" src="{{R}}assets/images/shared/dental-hygienist-collage.webp" alt="卒業生の戴帽式、学校行事、実習の様子を集めた写真" loading="lazy" width="1000" height="500">', '<ul class="photo-trio"><li><img src="{{R}}assets/images/dental-hygienist/intro-1-ceremony.webp" alt="戴帽式で、ろうそくを手に誓いの言葉を読む学生と、列をつくって見守る学生たち" loading="lazy" width="640" height="480"></li><li><img src="{{R}}assets/images/dental-hygienist/intro-2-festa.webp" alt="歯の健康フェスタで、表彰を見守る本校の学生たち" loading="lazy" width="640" height="480"></li><li><img src="{{R}}assets/images/dental-hygienist/intro-3-lecture.webp" alt="外部の講師による特別講義を受ける学生たち" loading="lazy" width="640" height="480"></li></ul>'),
                     # 「歯科衛生士の魅力 BEST8」を番号つきの一覧に（文章は変えない。2026-12-14）
                     ('<h2>歯科衛生士の魅力 BEST8</h2>\n\n  \n    <p>\n国家資格がとれる</p>\n<p>国家資格として将来性のある社会的に保証された一生有利な資格！</p>\n\n  \n  \n    <p>\n求人が多い</p>\n<p>一般的な歯科医療では慢性的な<br>衛生士不足。社会からも求められる安定した就職率。</p>\n\n  <p>\n復職しやすい</p>\n<p>結婚や出産後など、生活環境が変わっても、ライフスタイルに合わせて働けるので女性に嬉しい職業です。</p>\n\n  \n  \n    <p>\n夜勤が無い</p>\n<p>看護師と違って<br>夜間勤務がありません。</p>\n\n  <p>\n歯科医院で<br><br>アルバイトが可能</p>\n<p>在学中であっても歯科医院での<br>アルバイトが可能です。</p>\n\n  <p>\n学費が安い</p>\n<p>国家資格の学費としては割安。</p>\n\n  <p>\n奨学金制度あり</p>\n<p>奨学金制度もありますので、<br>自力で通うことができます。</p>\n\n  <p>\n即戦力になれる</p>\n<p>歯科衛生士は実習制度が多いので<br>卒業後すぐ即戦力として働けます。</p>',
                      '<h2>歯科衛生士の魅力 <span class="best8-mark">BEST<b>8</b></span></h2><ol class="best8"><li><strong class="best-title">国家資格がとれる</strong><span>国家資格として将来性のある社会的に保証された一生有利な資格！</span></li><li><strong class="best-title">求人が多い</strong><span>一般的な歯科医療では慢性的な<br>衛生士不足。社会からも求められる安定した就職率。</span></li><li><strong class="best-title">復職しやすい</strong><span>結婚や出産後など、生活環境が変わっても、ライフスタイルに合わせて働けるので女性に嬉しい職業です。</span></li><li><strong class="best-title">夜勤が無い</strong><span>看護師と違って<br>夜間勤務がありません。</span></li><li><strong class="best-title">歯科医院でアルバイトが可能</strong><span>在学中であっても歯科医院での<br>アルバイトが可能です。</span></li><li><strong class="best-title">学費が安い</strong><span>国家資格の学費としては割安。</span></li><li><strong class="best-title">奨学金制度あり</strong><span>奨学金制度もありますので、<br>自力で通うことができます。</span></li><li><strong class="best-title">即戦力になれる</strong><span>歯科衛生士は実習制度が多いので<br>卒業後すぐ即戦力として働けます。</span></li></ol>')],
              'about': [('<img class="photo" src="{{R}}assets/images/shared/dental-hygienist-collage.webp" alt="卒業生の戴帽式、学校行事、実習の様子を集めた写真" loading="lazy" width="1000" height="500">', '<ul class="photo-trio"><li><img src="{{R}}assets/images/about/about-1-kids.webp" alt="園児の歯みがきを手伝う、本校の学生" loading="lazy" width="640" height="480"></li><li><img src="{{R}}assets/images/about/about-2-practice.webp" alt="校内の実習室で、歯石の除去を練習する学生" loading="lazy" width="640" height="480"></li><li><img src="{{R}}assets/images/about/about-3-ceremony.webp" alt="式典で挨拶をする学校長。手前は参列する学生" loading="lazy" width="640" height="480"></li></ul>'),
                      ('<img class="photo med" src="{{R}}assets/images/shared/students-suits.jpg" alt="スーツ姿の本校の学生" loading="lazy" width="480" height="400">', '<figure class="fig-wide"><img src="{{R}}assets/images/about/about-students-ai.webp" alt="校舎の前に並んで笑顔を見せる、4人の女子学生。実習の白衣と、通学の服装（AI生成の画像）" loading="lazy" width="960" height="540"><figcaption class="imgnote">imageAI</figcaption></figure>'),
                      # 介護の写真を、「介護職員初任者研修」の見出しの下へ（元は、1つ前の「学費」の下にあった）
                      ('<img class="photo med" src="{{R}}assets/images/about/point-04-kaigo-2.webp" alt="介護職員初任者研修の実習の様子。ベッドでの介助を学ぶ学生たち" loading="lazy" width="480" height="380">', ''), ('<p>認定資格取得で就職にも有利。</p>', '<p>認定資格取得で就職にも有利。</p><img class="photo med" src="{{R}}assets/images/about/point-04-kaigo-2.webp" alt="介護職員初任者研修の実習の様子。ベッドでの介助を学ぶ学生たち" loading="lazy" width="480" height="380">')]}

# カリキュラム：学年ごとの枠・学年ナビ・科目の一覧に（文章は変えない。2026-12-14）
PAGE_FIXES['curriculum'] = [('<section><h2>カリキュラム</h2>', '<section><h2>カリキュラム</h2>\n<nav class="year-nav" aria-label="学年へ移動"><a class="y1" href="#year1"><b>1</b>年生</a><a class="y2" href="#year2"><b>2</b>年生</a><a class="y3" href="#year3"><b>3</b>年生</a></nav>'), ('一般教育\n\n<p>', '<h3 class="cur-sub">一般教育</h3>\n<p>'), ('専門教育\n\n<p>', '<h3 class="cur-sub">専門教育</h3>\n<p>'), ('<p>\n<strong>［科目］</strong><br>\n心理学・倫理学・生物学・化学・英会話・情報処理論</p>', '<p class="subj-label"><strong>［科目］</strong></p><ul class="subjects"><li>心理学</li><li>倫理学</li><li>生物学</li><li>化学</li><li>英会話</li><li>情報処理論</li></ul>'), ('<p>\n<strong>［科目］</strong><br>\n歯科衛生士概論・解剖学・口腔解剖学・組織学・生理学・病理学・微生物学・薬理学・口腔衛生学・公衆衛生学・栄養指導・衛生行政・社会福祉・歯科臨床概論・歯科保存修復学・歯科補綴学・口腔外科学・小児歯科学・歯科矯正学・歯科予防処置・歯科診療補助・歯科保健指導・臨床実習</p>', '<p class="subj-label"><strong>［科目］</strong></p><ul class="subjects"><li>歯科衛生士概論</li><li>解剖学</li><li>口腔解剖学</li><li>組織学</li><li>生理学</li><li>病理学</li><li>微生物学</li><li>薬理学</li><li>口腔衛生学</li><li>公衆衛生学</li><li>栄養指導</li><li>衛生行政</li><li>社会福祉</li><li>歯科臨床概論</li><li>歯科保存修復学</li><li>歯科補綴学</li><li>口腔外科学</li><li>小児歯科学</li><li>歯科矯正学</li><li>歯科予防処置</li><li>歯科診療補助</li><li>歯科保健指導</li><li>臨床実習</li></ul>'), ('1年生のカリキュラム\n    \n    <h2>FIRST YEAR CURRICULUM</h2>\n<p>\n1年生は医学に関する基礎から徐々に<br>専門的な歯科知識と技術を習得\n </p>1年生の主なカリキュラム\n\n<p>授業時間は１コマ９０分で午前２コマ（９：００～１２：１０\u3000休憩１０分）<br>\n午後２コマ（１３：００～１６：１０\u3000休息１０分）の４教科を１日で行いますが、令和２年度より１年生は、<br>基本水曜日の午後は休講（すべてではありません）となります。</p>2年生のカリキュラム\n    \n    <h2>SECOND YEAR CURRICULUM</h2>\n<p>\n2年生は口腔内の除石実習や患者様と<br>実際に触れ合う臨床実習を行いより専門知識を養う\n </p>\n<p>２年生では専門分野が中心となり、より高度な授業が多くなります。<br>\nまた「介護職員初任者研修」も９月から１０月にかけて校内にて実施され、修了書を授与されます。</p>2年生の主なカリキュラム\n\n<p>２年生では講義（座学）は１１科目で実習がメインになりますが、１０月より３月まで歯科医師会の会員診療所を中心に、<br>臨床実習を行います。</p>3年生のカリキュラム\n    \n    <h2>THIRD YEAR CURRICULUM</h2>\n<p>\n3年生は歯科衛生士の質の向上および地位の向上に努め、<br>国家試験全員合格を目指します\n </p>\n<p>国家試験は毎年３月初旬の日曜日に行われ、２２０問を午前・午後で各１１０問出題されます。<br>合格発表は３月下旬で合格率は全校平均で９６％前後です。</p>3年生の主なカリキュラム\n\n<p>３年生では４月から臨床実習が始まり７月まで続きます。講義（座学）は少なく１２科目のみです。<br>夏休み明けからは国家試験に向けての特別講義や、校内模擬試験、医歯薬出版の全国模擬試験が繰り返し実施され、<br>３月初旬の国試に備えます。\xad</p>', '<section class="year y1" id="year1"><h2><span class="year-no">1</span>1年生のカリキュラム <small>FIRST YEAR CURRICULUM</small></h2>\n<p class="year-catch">1年生は医学に関する基礎から徐々に<br>専門的な歯科知識と技術を習得</p>\n<h3>1年生の主なカリキュラム</h3>\n<p>授業時間は１コマ９０分で午前２コマ（９：００～１２：１０\u3000休憩１０分）<br>\n午後２コマ（１３：００～１６：１０\u3000休息１０分）の４教科を１日で行いますが、令和２年度より１年生は、<br>基本水曜日の午後は休講（すべてではありません）となります。</p></section>\n<section class="year y2" id="year2"><h2><span class="year-no">2</span>2年生のカリキュラム <small>SECOND YEAR CURRICULUM</small></h2>\n<p class="year-catch">2年生は口腔内の除石実習や患者様と<br>実際に触れ合う臨床実習を行いより専門知識を養う</p>\n<p>２年生では専門分野が中心となり、より高度な授業が多くなります。<br>\nまた「介護職員初任者研修」も９月から１０月にかけて校内にて実施され、修了書を授与されます。</p>\n<h3>2年生の主なカリキュラム</h3>\n<p>２年生では講義（座学）は１１科目で実習がメインになりますが、１０月より３月まで歯科医師会の会員診療所を中心に、<br>臨床実習を行います。</p></section>\n<section class="year y3" id="year3"><h2><span class="year-no">3</span>3年生のカリキュラム <small>THIRD YEAR CURRICULUM</small></h2>\n<p class="year-catch">3年生は歯科衛生士の質の向上および地位の向上に努め、<br>国家試験全員合格を目指します</p>\n<p>国家試験は毎年３月初旬の日曜日に行われ、２２０問を午前・午後で各１１０問出題されます。<br>合格発表は３月下旬で合格率は全校平均で９６％前後です。</p>\n<h3>3年生の主なカリキュラム</h3>\n<p>３年生では４月から臨床実習が始まり７月まで続きます。講義（座学）は少なく１２科目のみです。<br>夏休み明けからは国家試験に向けての特別講義や、校内模擬試験、医歯薬出版の全国模擬試験が繰り返し実施され、<br>３月初旬の国試に備えます。\xad</p></section>\n')]

# 入試について：見出しの帯・目次・出願資格の3枠・節の区切り（文章は変えない。2026-12-14）
PAGE_FIXES['admission'] = [('<section>募集要項\n    \n    <h2>RECRUIT</h2>', '<section class="adm adm-recruit" id="recruit"><h2>募集要項 <small>RECRUIT</small></h2>\n<nav class="adm-nav" aria-label="このページの内容"><a href="#recruit">募集要項</a><a href="#qual">出願資格</a><a href="#schedule">試験日程</a><a href="#flow">入学までの流れ</a><a href="#support">学費支援・奨学金</a></nav>'), ('<p>\n歯科医療のプロとして活躍できる歯科衛生士<br>という仕事に希望のお持ちのあなたをお待ちしています。\n </p><p>ADMISSION POLICY</p><ul>', '<p class="adm-catch">歯科医療のプロとして活躍できる歯科衛生士<br>という仕事に希望のお持ちのあなたをお待ちしています。</p><div class="policy"><p class="policy-title">ADMISSION POLICY</p><ul>'), ('</li></ul>\n<h3>１\u3000募集学科</h3>\n<p>\u3000\u3000\u3000歯科衛生士科（女子のみ/3年課程/50名）</p><h3>２\u3000入学方法・出願資格</h3>', '</li></ul></div>\n<h3>１\u3000募集学科</h3>\n<p class="adm-fact">歯科衛生士科（女子のみ/3年課程/50名）</p><h3 id="qual">２\u3000入学方法・出願資格</h3>'), ('<p>受験資格</p>', '<h4 class="adm-sub">受験資格</h4>'), ('<h4>指定校推薦入学試験の出願方法</h4><ul>', '<div class="qual-grid"><div class="qual"><h4>指定校推薦入学試験の出願方法</h4><ul>'), ('（3年1学期終了まで）</li></ul>\n<h4>高校推薦入学試験の出願方法</h4><ul>', '（3年1学期終了まで）</li></ul></div>\n<div class="qual"><h4>高校推薦入学試験の出願方法</h4><ul>'), ('（3年1学期終了まで）</li></ul>\n<h4>自己推薦入学試験の出願方法</h4><ul>', '（3年1学期終了まで）</li></ul></div>\n<div class="qual"><h4>自己推薦入学試験の出願方法</h4><ul>'), ('入学を希望される方</li></ul><h3>３\u3000試験日程等（本校試験）</h3>', '入学を希望される方</li></ul></div></div><h3 id="schedule">３\u3000試験日程等（本校試験）</h3>'), ('入学までの流れ\n    \n<h2>ENTRANCE EXAMINATION</h2>', '</section><section class="adm adm-flow" id="flow"><h2>入学までの流れ <small>ENTRANCE EXAMINATION</small></h2>'), ('受験料は各試験とも15,000円です。', '受験料は各試験とも<strong class="hl">15,000円</strong>です。'), ('<strong>実習費合計475,000円</strong>', '<strong class="hl">実習費合計475,000円</strong>'), ('</ul><h3>本校独自の学費支援制度</h3>', '</ul></section><section class="adm adm-support" id="support"><h2>学費支援・奨学金 <small>SUPPORT</small></h2><h3>本校独自の学費支援制度</h3>')]

# 就職について：3つの節に区切り、REAL VOICE（卒業生メッセージ）は削除（写真・原稿の準備中。2026-12-14）

# アクセス：手描きの図をやめ、経路のカードに作り直し（内容は図・文章のとおり。2026-12-14）
PAGE_FIXES['access'] = [('<section>久留米歯科衛生専門学校アクセス\n    \n    <h2>ACCESS</h2>\n   \n<p>〒830-0013福岡県久留米市櫛原町98</p>\n<p>最寄駅から徒歩10分<br>\n天神・博多まで電車で30分です。</p>\n   \n\t\n\n<img class="photo" src="{{R}}assets/images/access/access.png" alt="最寄駅から学校までのアクセス図（詳細は下の文章をご覧ください）" loading="lazy" width="602" height="282"></section><section><h3>最寄駅・空港からのアクセス（図の内容）</h3><ul>\n<li>福岡空港 → 久留米インター：45分 → 学校：車で15分</li>\n<li>JR鹿児島本線 博多駅 → JR久留米駅：特急で30分 → 学校：徒歩20分、車で5分</li>\n<li>西鉄大牟田線 福岡（天神）駅 → 西鉄久留米駅：特急で30分 → 学校：徒歩20分、車で5分</li>\n<li>西鉄大牟田線 大牟田駅 → 西鉄久留米駅：特急で30分</li>\n<li>西鉄櫛原駅 → 学校：徒歩10分</li></ul>\n<p><a class="btn" href="https://www.google.com/maps/search/?api=1&amp;query=%E4%B9%85%E7%95%99%E7%B1%B3%E6%AD%AF%E7%A7%91%E8%A1%9B%E7%94%9F%E5%B0%82%E9%96%80%E5%AD%A6%E6%A0%A1%20%E7%A6%8F%E5%B2%A1%E7%9C%8C%E4%B9%85%E7%95%99%E7%B1%B3%E5%B8%82%E6%AB%9B%E5%8E%9F%E7%94%BA98" target="_blank" rel="noopener noreferrer">Googleマップで見る</a></p></section>', '<section class="adm adm-recruit" id="place"><h2>所在地 <small>ACCESS</small></h2>\n<p class="acc-name">久留米歯科衛生専門学校</p>\n<p class="acc-addr">〒830-0013 福岡県久留米市櫛原町98</p>\n<p class="acc-tel">電話 <a href="tel:0942-34-6116">0942-34-6116</a></p>\n<p class="acc-near"><strong class="hl">最寄駅から徒歩10分</strong><br>天神・博多まで電車で30分です。</p>\n<p class="acc-btns"><a class="btn" href="https://www.google.com/maps/search/?api=1&amp;query=%E4%B9%85%E7%95%99%E7%B1%B3%E6%AD%AF%E7%A7%91%E8%A1%9B%E7%94%9F%E5%B0%82%E9%96%80%E5%AD%A6%E6%A0%A1%20%E7%A6%8F%E5%B2%A1%E7%9C%8C%E4%B9%85%E7%95%99%E7%B1%B3%E5%B8%82%E6%AB%9B%E5%8E%9F%E7%94%BA98" target="_blank" rel="noopener noreferrer">Googleマップで見る</a><a class="btn sub" href="{{R}}news/3022/">駐車場のご案内</a></p></section>\n<section class="adm adm-flow" id="train"><h2>電車でお越しの方 <small>BY TRAIN</small></h2>\n<div class="route-grid"><div class="route-card r-kushihara"><h3>西鉄櫛原駅から<span class="route-badge">いちばん近い駅</span></h3><ol class="route"><li class="st">西鉄櫛原駅</li><li class="mv">徒歩 10分</li><li class="st goal">久留米歯科衛生<br>専門学校</li></ol></div><div class="route-card r-nishitetsu"><h3>福岡（天神）から</h3><ol class="route"><li class="st">西鉄大牟田線<br>福岡（天神）駅</li><li class="mv">特急 30分</li><li class="st">西鉄久留米駅</li><li class="mv">徒歩 20分／車 5分</li><li class="st goal">久留米歯科衛生<br>専門学校</li></ol></div><div class="route-card r-jr"><h3>博多から</h3><ol class="route"><li class="st">JR鹿児島本線<br>博多駅</li><li class="mv">特急 30分</li><li class="st">JR久留米駅</li><li class="mv">徒歩 20分／車 5分</li><li class="st goal">久留米歯科衛生<br>専門学校</li></ol></div><div class="route-card r-nishitetsu"><h3>大牟田から</h3><ol class="route"><li class="st">西鉄大牟田線<br>大牟田駅</li><li class="mv">特急 30分</li><li class="st">西鉄久留米駅</li><li class="mv">徒歩 20分／車 5分</li><li class="st goal">久留米歯科衛生<br>専門学校</li></ol></div></div></section>\n<section class="adm adm-support" id="car"><h2>お車でお越しの方 <small>BY CAR</small></h2>\n<div class="route-grid"><div class="route-card r-air"><h3>福岡空港から</h3><ol class="route"><li class="st">福岡空港</li><li class="mv">45分</li><li class="st">久留米インター</li><li class="mv">車 15分</li><li class="st goal">久留米歯科衛生<br>専門学校</li></ol></div></div><p class="acc-btns"><a class="btn sub" href="{{R}}news/3022/">駐車場のご案内</a></p></section>')]

# お問い合わせ：電話・FAXをカードに、メール（フォームは準備中）を別の節に（文章は変えない。2026-12-14）
PAGE_FIXES['contact'] = [('<section>お電話・ＦＡＸでのお問い合わせ\n    \n    <h2>INFORMATION</h2>\n\n  \nお電話でのお問い合わせ\n<p><a href="tel:0942346116">0942-34-6116</a>09:00-17:00（日・祝除く）</p>\n  \n  \nFAXでのお問い合わせ\n<p>0942-32-7052\xa0</p>メールでのお問い合わせ\n    \n    <h2>MAILFORM</h2>\n\n<p class="notice"><strong>オンラインのお申込みフォームは、準備中です。</strong><br>恐れ入りますが、お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）、または FAX（0942-32-7052）で、お申込み・お問い合わせください。</p></section>', '<section class="adm adm-recruit" id="tel"><h2>お電話・ＦＡＸでのお問い合わせ <small>INFORMATION</small></h2>\n<div class="contact-grid"><div class="contact-card"><h3>お電話でのお問い合わせ</h3><p class="contact-num"><a href="tel:0942346116">0942-34-6116</a></p><p class="contact-hours">09:00-17:00（日・祝除く）</p></div><div class="contact-card"><h3>FAXでのお問い合わせ</h3><p class="contact-num fax">0942-32-7052</p></div></div></section>\n<section class="adm adm-flow" id="mail"><h2>メールでのお問い合わせ <small>MAILFORM</small></h2>\n<p class="notice"><strong>オンラインのお申込みフォームは、準備中です。</strong><br>恐れ入りますが、お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）、または FAX（0942-32-7052）で、お申込み・お問い合わせください。</p></section>')]

# お問い合わせフォーム（formzu）へのリンク。フォームのアドレスを替えるときは、ここと data/imported_pages.json を直す。
PAGE_FIXES['contact'].append((FORM_NOTICE + '</section>', '<p>メールでのお問い合わせは、次のフォームからお送りください。</p>\n<p class="form-link"><a class="btn" href="https://ws.formzu.net/dist/S178838347/" target="_blank" rel="noopener noreferrer">お問い合わせフォームを開く<small>（外部のサービス「formzu」の画面が、別の画面で開きます）</small></a></p>\n<p class="notice">お急ぎの場合は、お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）または FAX（0942-32-7052）で、お問い合わせください。入力していただいた個人情報は、<a href="{{R}}privacy/">個人情報の取り扱い</a>にもとづいて取り扱います。</p></section>'))

# オープンキャンパスの申込みフォーム（formzu）へのリンク。アドレスを替えるときは、ここと data/imported_pages.json を直す。
PAGE_FIXES.setdefault('opencampus', []).append((FORM_NOTICE, '<p class="form-link"><a class="btn" href="https://ws.formzu.net/dist/S831563449/" target="_blank" rel="noopener noreferrer">オープンキャンパスのお申込みフォームを開く<small>（外部のサービス「formzu」の画面が、別の画面で開きます）</small></a></p>\n<p class="notice">お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）または FAX（0942-32-7052）でも、お申込みできます。入力していただいた個人情報は、<a href="{{R}}privacy/">個人情報の取り扱い</a>にもとづいて取り扱います。</p>'))

# 学校見学会の申込みフォーム（formzu）へのリンク。アドレスを替えるときは、ここと data/imported_pages.json を直す。
PAGE_FIXES.setdefault('school-tour', []).append((FORM_NOTICE, '<p>学校見学のご希望を、次のフォームからお送りください。お送りいただいた内容をもとに、学校から、お電話またはメールでご連絡し、日程を相談します。このフォームの送信だけでは、日程は決まりません。</p>\n<p class="form-link"><a class="btn" href="https://ws.formzu.net/dist/S651613098/" target="_blank" rel="noopener noreferrer">学校見学会のお申込みフォームを開く<small>（外部のサービス「formzu」の画面が、別の画面で開きます）</small></a></p>\n<p class="notice">お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）または FAX（0942-32-7052）でも、お申込みできます。入力していただいた個人情報は、<a href="{{R}}privacy/">個人情報の取り扱い</a>にもとづいて取り扱います。</p>'))

# 資料請求フォーム（formzu）
PAGE_FIXES.setdefault('document-request', []).append((FORM_NOTICE, '<p>資料（学校案内・募集要項）を、次のフォームからご請求ください。ご記入の住所へ、郵送でお送りします。</p>\n<p class="form-link"><a class="btn" href="https://ws.formzu.net/dist/S696863216/" target="_blank" rel="noopener noreferrer">資料請求フォームを開く<small>（外部のサービス「formzu」の画面が、別の画面で開きます）</small></a></p>\n<p class="notice">お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）または FAX（0942-32-7052）でも、お申込みできます。入力していただいた個人情報は、<a href="{{R}}privacy/">個人情報の取り扱い</a>にもとづいて取り扱います。</p>'))

# 卒業生名簿の変更フォーム（formzu）
PAGE_FIXES.setdefault('alumni', []).append((FORM_NOTICE, '<p class="form-link"><a class="btn" href="https://ws.formzu.net/dist/S39042479/" target="_blank" rel="noopener noreferrer">名簿内容変更のご連絡フォームを開く<small>（外部のサービス「formzu」の画面が、別の画面で開きます）</small></a></p>\n<p class="notice">お電話（<a href="tel:0942346116">0942-34-6116</a>、受付 9:00〜17:00・日曜祝日を除く）または FAX（0942-32-7052）でも、ご連絡いただけます。入力していただいた個人情報は、<a href="{{R}}privacy/">個人情報の取り扱い</a>にもとづいて取り扱います。</p>'))

# 卒業生ページ：旧サイトの「（※は必須項目です。）」を消す（ユーザー指示 2026-12-18）
PAGE_FIXES.setdefault('alumni', []).append(('名簿記載内容の変更を致します。（※は必須項目です。）<br>', '名簿記載内容の変更を致します。<br>'))

# Q&A：3つの節（学校生活・通学学費住まい・実習国家試験就職）に分け、Q/Aの形に整える（文章は変えない）
PAGE_FIXES.setdefault('faq', []).append(('<section>よくあるご質問\n    \n    <h2>Q＆A</h2>学校は何時から始まって、何時に終わるのですか？\n\n    <p>授業時間は9：00～16：10です。朝は、出席確認がありますので、8：50までに教室に入って下さい。<br>帰りは、当番に当たっている人が授業終了後、掃除をすることになっています。</p>完全週休2日制ですか？\n\n    <p>はい、そうです。ただし、入学式や卒業式などの式行事は土曜日にあります。</p>必ずストッキング着用ですか？\n\n    <p>いいえ。白靴下でもいいです。</p>白衣はいつ着るのですか？\n\n    <p>登下校、講義受講は制服着用で、実習があるときは、白衣着用となります。</p>アクセサリーの着用は認められますか？\n\n    <p>衛生面や患者に傷を負わせる可能性を考え、アクセサリーの着用は認めていません。</p>通学定期は利用できますか？\n\n    <p>出来ます。ＪＲ、西鉄電車・バス、堀川バス、甘木鉄道（レールバス）など定期乗車券申込書を提出下さい。</p>学費は3年間でどのくらいでしょうか？\n\n    <p>約250万円程度です。詳しくは募集要項ページをご参照下さい。</p>県外からの学生は多いのですか。\n\n    <p>各学年にだいたい10名程度です。</p>一人暮らしの学生はいるのですか？\n\n    <p>学年によって違いますが、1～5名程度は一人暮らしをしています。<br>\n【お部屋探しはコチラをクリック！ 学校名で検索できます。】<br>\n<a href="https://www.leopalace21.com/gakusei/index.html" target="_blank" rel="noopener noreferrer">https://www.leopalace21.com/gakusei/index.html</a></p>修学旅行は楽しいですか？行き先はどこですか？\n\n    <p>学生の希望で決まりますが、最近5ヵ年間は沖縄の3泊4日で、美ら海水族館などの観光だけでなくプライベートビーチでのマリンスポーツやギャラリア沖縄（免税店）でのショッピングを楽しんでいます。</p>実習時期はいつですか？また期間はどれくらいですか？\n\n    <p>1年生の後期に学生どうしで練習をした後、2年生の後期10月から3年生の前期７月までの約10ヵ月間、実際の患者さんに接しての実習を市内の大学病院や歯科医院で学んでいます。</p>夏休みはどれくらいあるのですか？\n\n    <p>8月1日から8月31日までの31日間です。<br>途中の出校日はありませんので、この期間を利用していろんな経験をして下さい。</p>バイトはしていいのですか？\n\n    <p>歯科医院でしたい時には紹介をしています。</p>国家試験の時期はいつですか。また合格率はどれくらいですか？\n\n    <p>原則3月の第一日曜日です。合格率は全国平均96％前後です。</p>就職先はたくさんあるのですか？\n\n    <p>近年、歯科衛生士のニーズが増加してきて300％の求人率です。<br>3年生の10月から求人票を掲示しますので、見学や話を聞いて決めて下さい。</p></section>', '<section class="adm adm-life" id="life"><h2>学校生活・服装 <small>SCHOOL LIFE</small></h2><p class="adm-catch">よくあるご質問</p><nav class="adm-nav" aria-label="このページの内容"><a href="#life">学校生活・服装</a><a href="#cost">通学・学費・住まい</a><a href="#study">実習・国家試験・就職</a></nav><div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>学校は何時から始まって、何時に終わるのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>授業時間は<strong class="hl">9：00～16：10</strong>です。朝は、出席確認がありますので、<strong class="hl">8：50</strong>までに教室に入って下さい。<br>帰りは、当番に当たっている人が授業終了後、掃除をすることになっています。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>完全週休2日制ですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>はい、そうです。ただし、入学式や卒業式などの式行事は土曜日にあります。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>必ずストッキング着用ですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>いいえ。白靴下でもいいです。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>白衣はいつ着るのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>登下校、講義受講は制服着用で、実習があるときは、白衣着用となります。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>アクセサリーの着用は認められますか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>衛生面や患者に傷を負わせる可能性を考え、アクセサリーの着用は認めていません。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>夏休みはどれくらいあるのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p><strong class="hl">8月1日から8月31日までの31日間</strong>です。<br>途中に、数日間の出校日がありますが、この期間を利用していろんな経験をして下さい。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>修学旅行は楽しいですか？行き先はどこですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>学生の希望で決まります。前回は長崎で、市内観光とハウステンボスを楽しみました。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>バイトはしていいのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>歯科医院でしたい時には紹介をしています。</p></div></div></section>\n<section class="adm adm-flow" id="cost"><h2>通学・学費・住まい <small>COMMUTE &amp; COST</small></h2><div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>通学定期は利用できますか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>出来ます。ＪＲ、西鉄電車・バス、堀川バス、甘木鉄道（レールバス）など定期乗車券申込書を提出下さい。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>学費は3年間でどのくらいでしょうか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p><strong class="hl">約250万円程度</strong>です。詳しくは募集要項ページをご参照下さい。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>県外からの学生は多いのですか。</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>各学年にだいたい10名程度です。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>一人暮らしの学生はいるのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>学年によって違いますが、1～5名程度は一人暮らしをしています。<br>\n【お部屋探しはコチラをクリック！ 学校名で検索できます。】<br>\n<a href="https://www.leopalace21.com/gakusei/index.html" target="_blank" rel="noopener noreferrer">https://www.leopalace21.com/gakusei/index.html</a></p></div></div></section>\n<section class="adm adm-support" id="study"><h2>実習・国家試験・就職 <small>PRACTICE &amp; CAREER</small></h2><div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>実習時期はいつですか？また期間はどれくらいですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>1年生の後期に学生どうしで練習をした後、2年生の後期10月から3年生の前期７月までの<strong class="hl">約10ヵ月間</strong>、実際の患者さんに接しての実習を市内の大学病院や歯科医院で学んでいます。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>国家試験の時期はいつですか。また合格率はどれくらいですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>原則3月の第一日曜日です。合格率は<strong class="hl">全国平均96％前後</strong>です。</p></div></div>\n<div class="qa"><h3 class="qa-q"><span class="qa-mark" aria-hidden="true">Q</span><span>就職先はたくさんあるのですか？</span></h3><div class="qa-a"><span class="qa-mark qa-mark-a" aria-hidden="true">A</span><p>近年、歯科衛生士のニーズが増加してきて<strong class="hl">300％の求人率</strong>です。<br>3年生の10月から求人票を掲示しますので、見学や話を聞いて決めて下さい。</p></div></div></section>'))

# 卒業までの流れ：修学旅行の行き先（沖縄）を書かない形に（ユーザー指示 2026-12-19）
PAGE_FIXES.setdefault('flow', []).append(('介護職員初任者研修、沖縄への修学旅行もあります。', '介護職員初任者研修、修学旅行もあります。'))

# 校内施設・設備：他のページと同じ体裁（色帯の節＋目次ボタン）。2026-12-26
PAGE_FIXES.setdefault('facilities', []).extend([('<section><h2>診察室</h2>', '<nav class="adm-nav adm-nav-top" aria-label="このページの内容"><a href="#shinsatsu">診察室</a><a href="#hall">多目的大ホール</a><a href="#library">2F図書室</a><a href="#kiso">4F基礎実習室</a><a href="#shinkan">教室</a></nav>\n<section class="adm adm-life" id="shinsatsu"><h2>診察室 <small>TREATMENT ROOM</small></h2>'), ('<h2>多目的大ホール</h2>', '</section>\n<section class="adm adm-flow" id="hall"><h2>多目的大ホール <small>MULTIPURPOSE HALL</small></h2>'), ('<h2>2F図書室</h2>', '</section>\n<section class="adm adm-support" id="library"><h2>2F図書室 <small>LIBRARY</small></h2>'), ('<h2>4F基礎実習室</h2>', '</section>\n<section class="adm adm-life" id="kiso"><h2>4F基礎実習室 <small>PRACTICE ROOM</small></h2>'), ('<h2>教室</h2>', '</section>\n<section class="adm adm-flow" id="shinkan"><h2>教室 <small>CLASSROOMS</small></h2>')])

# 学校案内：英語だけの見出し（HISTORY、ABOUT SCHOOL）をやめ、日本語の見出しにした。基本理念・教育目標は、枠で目立たせた（2026-12-26）
PAGE_FIXES.setdefault('about', []).extend([('<section>本校の沿革\n    \n    <h2>HISTORY</h2>', '<section><h2>本校の沿革</h2>'), ('本校の基本理念\n\n 歯科医療の専門知識と技術の習得を行うとともに、豊かな人間性を育み、学生自らが歯科衛生士としての自覚を持ち、自ら成長する力を身につけるよう導く。\n<br><br>教育目標\n\n<ol>\n   <li>医療人としての自覚を持った歯科衛生士の育成</li>\n<li>地域保健に貢献できる歯科衛生士の育成</li>\n<li>歯科衛生士を生涯の職業とする確固たる意志を持った人材の育成</li>\n </ol>学校概要\n    \n<h2>ABOUT SCHOOL</h2>', '<div class="idea"><p class="idea-label">本校の基本理念</p><p class="idea-text">歯科医療の専門知識と技術の習得を行うとともに、豊かな人間性を育み、学生自らが歯科衛生士としての自覚を持ち、自ら成長する力を身につけるよう導く。</p></div>\n<div class="goals"><p class="idea-label">教育目標</p><ol>\n   <li>医療人としての自覚を持った歯科衛生士の育成</li>\n<li>地域保健に貢献できる歯科衛生士の育成</li>\n<li>歯科衛生士を生涯の職業とする確固たる意志を持った人材の育成</li>\n </ol></div>\n<h2>学校概要</h2>')])

PAGE_FIXES.setdefault('about', []).append(('<h2>MESSAGE</h2>', '<h2>ごあいさつ</h2>'))   # 見出しを日本語に（2026-12-26）

PAGE_FIXES.setdefault('opencampus', []).append(('<img class="photo" src="{{R}}assets/images/opencampus/opencampus.webp" alt="オープンキャンパスの様子" loading="lazy" width="1002" height="387">', ''))   # 「OPEN CAMPUS」の下の画像を削除（2026-12-26、ユーザー指示）

PAGE_FIXES.setdefault('opencampus', []).append(('<section>オープンキャンパスのお申込み\n    \n    <h2>OPEN CAMPUS</h2>\n    \n     \n    \n', '<section><h2>オープンキャンパスのお申込み</h2>\n'))   # 英語だけの見出しをやめ、日本語に（2026-12-26）

PAGE_FIXES.setdefault('admission', []).append(('<h3 id="schedule">３\u3000試験日程等（本校試験）</h3>', '<h3 id="schedule">３\u3000試験日程等（本校試験）</h3>\n<p class="notice"><strong>令和9年度入学生の追加募集（2月・3月）を実施します。</strong><br>2月14日（日）と3月7日（日）に試験があります。日程は下のPDFの「追加試験日程」と、<a href="{{R}}news/add-recruit-20261208/">お知らせ</a>をご覧ください。</p>'))   # 追加募集（2月・3月）の案内（2026-12-26）。年度が変わったら外す

PAGE_FIXES.setdefault('flow', []).append(('<img class="photo" src="{{R}}assets/images/flow/school-life.webp" alt="学校行事（ボウリング大会・修学旅行・スポーツ大会）の様子" loading="lazy" width="1000" height="500">', '<div class="photo-duo"><img src="{{R}}assets/images/flow/system-1-trip.webp" alt="学校行事で、回転木馬の前に集合した学生たち" loading="lazy" width="800" height="600"><img src="{{R}}assets/images/flow/system-2-mascot.webp" alt="キャラクターのきぐるみと記念撮影する、実習衣姿の学生たち" loading="lazy" width="800" height="600"></div>'))   # SYSTEMの写真を2枚に（2026-12-26）

PAGE_FIXES.setdefault('document', []).append(('<ul class="files"><li><a href="{{R}}assets/pdf/forms/visit-practice-request.pdf" target="_blank" rel="noopener">本校学生の見学実習について（お願い）</a>（PDF・1ページ・202KB）</li><li><a href="{{R}}assets/pdf/forms/visit-practice-application.pdf" target="_blank" rel="noopener">見学実習生申込書</a>（PDF・1ページ・36KB）</li></ul>', '<ol class="doc-steps"><li><strong>まず、「お願い」をお読みください。</strong><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/visit-practice-request.pdf" target="_blank" rel="noopener">本校学生の見学実習について（お願い）を見る<small>（PDF・1ページ・別の画面で開きます）</small></a></p></li><li><strong>「見学実習生申込書」に記入して、ご提出ください。</strong><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/visit-practice-application.pdf" target="_blank" rel="noopener">見学実習生申込書を見る<small>（PDF・1ページ・別の画面で開きます・印刷できます）</small></a></p></li></ol>'))   # 見学実習のPDFを、手順つきのボタンに（2026-12-26）

PAGE_FIXES.setdefault('document', []).extend([('<section><strong><em></strong></em>', '<section>'), ('<p><strong><br></p>\n\n', ''), ('新卒者の求人について\n    \n    <h2>RECRUIT</h2>', '<h2>新卒者の求人について <small>RECRUIT</small></h2>'), ('</p>既卒者求人について\n    \n', '</p><h2>既卒者求人について</h2>\n'), ('</p>見学実習資料\n    <p>', '</p><h2>見学実習資料</h2>\n<p>'), ('</ol>お電話でのお問い合わせ\n', '</ol><h3>お電話でのお問い合わせ</h3>\n'), ('FAXでのお問い合わせ\n', '<h3>FAXでのお問い合わせ</h3>\n')])   # 閉じ忘れの<strong>を除き、見出しにする（2026-12-26）

PAGE_FIXES.setdefault('document', []).append(('TEL 0942-34-6116</p>\n\n<p class="notice"><strong>求人票の様式は、準備中です。</strong><br>お問い合わせは、久留米歯科衛生専門学校 求人係（電話 <a href="tel:0942346116">0942-34-6116</a>）まで、お願いします。</p>', 'TEL 0942-34-6116</p>\n\n<p>求人票は、<strong>表と裏の2枚</strong>です。両方にご記入ください（印刷してお使いください）。</p><ol class="doc-steps"><li><strong>まず、「記入例」をご覧ください。</strong><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-offer-example.pdf" target="_blank" rel="noopener">求人票の記入例を見る<small>（PDF・1ページ・別の画面で開きます）</small></a></p></li><li><strong>求人票（表と裏）に記入して、上の発送先へお送りください。</strong><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-offer-front.pdf" target="_blank" rel="noopener">求人票（表）を見る<small>（PDF・1ページ・印刷できます）</small></a></p><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-offer-back.pdf" target="_blank" rel="noopener">求人票（裏）を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li></ol>'))   # 新卒者の求人票のPDF（表・裏・記入例）（2026-12-26）

PAGE_FIXES.setdefault('document', []).append(('求人票（裏）を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li></ol>', '求人票（裏）を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li></ol><h3>そのほかの書類</h3><ul class="doc-list"><li><strong>就職に対する申し合わせ事項</strong><span>募集人員や、面接後の連絡など、求人にあたってのお願いです。</span><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-rules.pdf" target="_blank" rel="noopener">就職に対する申し合わせ事項を見る<small>（PDF・1ページ・別の画面で開きます）</small></a></p></li><li><strong>令和8年度 就職に関する計画</strong><span>就職説明会、求人申込書の受付、求人票の掲示などの日程です。</span><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-plan-2026.pdf" target="_blank" rel="noopener">令和8年度 就職に関する計画を見る<small>（PDF・1ページ・別の画面で開きます）</small></a></p></li><li><strong>求人票閲覧同意書</strong><span>提出された求人票を、他校の学生に閲覧させることについて、可・不可をご記入ください。</span><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-consent.pdf" target="_blank" rel="noopener">求人票閲覧同意書を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li><li><strong>令和8年度 就職説明会 出欠票（FAX返信用紙）</strong><span>就職説明会の出欠を、FAX（0942-32-7052）でご返信ください。</span><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-fax-reply-2026.pdf" target="_blank" rel="noopener">令和8年度 就職説明会 出欠票（FAX返信用紙）を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li></ul>'))   # 求人のそのほかの書類（2026-12-26）

PAGE_FIXES.setdefault('document', []).append(('<p class="notice"><strong>求人票の様式は、準備中です。</strong><br>お問い合わせは、久留米歯科衛生専門学校 求人係（電話 <a href="tel:0942346116">0942-34-6116</a>）まで、お願いします。</p>', '<p>求人票は、<strong>表と裏の2枚</strong>です。両方にご記入ください（印刷してお使いください）。</p><ol class="doc-steps"><li><strong>求人票（既卒者用・表と裏）に記入して、発送先へお送りください。</strong><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-offer-graduate-front.pdf" target="_blank" rel="noopener">求人票（既卒者用・表）を見る<small>（PDF・1ページ・印刷できます）</small></a></p><p class="doc-link"><a class="btn doc-btn" href="{{R}}assets/pdf/forms/job-offer-graduate-back.pdf" target="_blank" rel="noopener">求人票（既卒者用・裏）を見る<small>（PDF・1ページ・印刷できます）</small></a></p></li></ol>'))   # 既卒者の求人票PDF（2026-12-26）

PAGE_FIXES.setdefault('alumni', []).append(('<section>名簿内容変更連絡フォーム\n    \n    <h2>MAILFORM</h2>', '<section><h2>名簿内容変更連絡フォーム</h2>'))   # 見出しを日本語ひとつに（2026-12-26）

PAGE_FIXES.setdefault('contact', []).append(('<h2>メールでのお問い合わせ <small>MAILFORM</small></h2>', '<h2>メールでのお問い合わせ</h2>'))   # MAILFORM見出しを日本語に（2026-12-26）
PAGE_FIXES.setdefault('document-request', []).append(('メールでのお申込み\n    \n    <h2>MAILFORM</h2>', '<h2>メールでのお申込み</h2>'))   # MAILFORM見出しを日本語に（2026-12-26）
PAGE_FIXES.setdefault('school-tour', []).append(('<section>学校見学会参加希望の方へ\n    \n    <h2>MAILFORM</h2>', '<section><h2>学校見学会参加希望の方へ</h2>'))   # MAILFORM見出しを日本語に（2026-12-26）

PAGE_FIXES.setdefault('document-request', []).append(('<section>お電話・ＦＡＸでのお問い合わせ\n    \n    <h2>INFORMATION</h2>\n\n  \nお電話でのお問い合わせ\n<p>', '<section><h2>お電話・ＦＡＸでのお問い合わせ</h2>\n<h3>お電話でのお問い合わせ</h3>\n<p>'))   # INFORMATION見出しを日本語に（2026-12-26）
PAGE_FIXES.setdefault('document-request', []).append(('\n  \n  \nFAXでのお問い合わせ\n<p>0942-32-7052\xa0</p>', '\n<h3>FAXでのお問い合わせ</h3>\n<p>0942-32-7052\xa0</p>'))

PAGE_FIXES.setdefault('contact', []).append(('<h2>お電話・ＦＡＸでのお問い合わせ <small>INFORMATION</small></h2>', '<h2>お電話・ＦＡＸでのお問い合わせ</h2>'))   # INFORMATION見出しを日本語に（2026-12-26）

TEXT_FIXES = [('(1962年)', '(1947年)'),
              # 旧サイトの文章の、明らかな誤字・重複（2026-11-20 の点検で発見。意味は変えていない）
              ('人間性をを育み', '人間性を育み'), ('求人のいただいています', '求人をいただいています'),
              ('郵送してください下さい', '郵送してください'), ('本呼応に', '本校に')]   # 沿革「昭和22年」は1947年（「学部等の一覧・学校概要」のPDFで確認）

def normalize_headings(body):
    # ページの見出し（h1）の次が h3 から始まるなど、レベルが飛ぶのを直す。
    hs = [(m.start(), int(m.group(1))) for m in re.finditer(r'<h([2-6])\b', body)]
    if not hs: return body
    if not any(l == 2 for _, l in hs):
        shift = min(l for _, l in hs) - 2                       # h2 が1つもない：全体を上げる
        return re.sub(r'<(/?)h([3-6])\b', lambda m: '<%sh%d' % (m.group(1), int(m.group(2)) - shift), body)
    first_h2 = min(pos for pos, l in hs if l == 2)           # h2 より前にある h3 以下は、h2 にする
    head, tail = body[:first_h2], body[first_h2:]
    head = re.sub(r'<(/?)h([3-6])\b', r'<\1h2', head)
    return head + tail

def main(path):
    ch = ET.parse(path).getroot().find('channel'); g = lambda i, k: i.findtext(k, namespaces=ns)
    pages, news = [], []
    for i in ch.findall('item'):
        t, st, pw = g(i, 'wp:post_type'), g(i, 'wp:status'), g(i, 'wp:post_password')
        if st != 'publish' or pw: continue
        title, body = (i.findtext('title') or '').strip(), g(i, 'content:encoded') or ''
        title = TITLES.get(g(i, 'wp:post_name'), title)
        if t == 'page' and g(i, 'wp:post_name') in SLUG:
            pages.append({'slug': SLUG[g(i, 'wp:post_name')], 'title': title, 'lead': '', 'body': PREPEND.get(SLUG[g(i, 'wp:post_name')], '') + '<section>%s</section>' % clean(body) + APPEND.get(SLUG[g(i, 'wp:post_name')], ''), 'old_slug': g(i, 'wp:post_name')})
        elif t == 'post':
            news.append({'date': g(i, 'wp:post_date')[:10], 'title': title, 'body': clean(body) + NEWS_APPEND.get(g(i, 'wp:post_id'), ''), 'id': g(i, 'wp:post_id')})
    for pg in pages:
        for a, b in TEXT_FIXES: pg['body'] = pg['body'].replace(a, b)
        for a, b in PAGE_FIXES.get(pg['slug'], []): pg['body'] = pg['body'].replace(a, b)
        pg['body'] = normalize_headings(pg['body'])
        if pg['slug'] == 'flow':
            import sys; sys.path.insert(0, str(ROOT/'tools')); from layout_flow import layout; pg['body'] = layout(pg['body'])  # 卒業までの流れ：色つきの枠・カード（2026-12-26）
    order = list(SLUG.values()); pages.sort(key=lambda p: order.index(p['slug'])); news.sort(key=lambda n: n['date'], reverse=True)
    (ROOT/'data/imported_pages.json').write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding='utf-8')
    (ROOT/'data/news.json').write_text(json.dumps(news, ensure_ascii=False, indent=1), encoding='utf-8')
    print('ページ %d 件、お知らせ %d 件' % (len(pages), len(news)))
main(sys.argv[1])
