# GitHub Pages での公開と、更新の手順

## 今の方針（2026-12-11、ユーザー決定）
- GitHub Pages に公開し、そのうえで更新していく。**検索には載せない**（本会サイトと同様）。
- 申込みフォームは「準備中」の案内にしておき、準備でき次第、接続する。
- 検索を許可するのは、本番の公開（2027年2月頃を予定）のとき。

## 公開のしくみ
- `main` に反映されると、`.github/workflows/pages.yml` が動き、サイトが公開（更新）される。手動でも実行できる（Actions → 「GitHub Pages に公開」→ Run workflow）。
- 公開の前に、自動点検（`tools/check_site.py`）が行われる。**重大な問題があれば、公開されない。**
- 公開されるのは、サイトに必要なファイルだけ。`tools/`、`templates/`、`data/`、`docs/`、`.github/`、`CLAUDE.md`、`README.md` は、公開に含まれない（ただし、リポジトリが Public なので、GitHub 上では、誰でも読める）。
- 公開アドレス：`https://yoshidadent-lgtm.github.io/kurume-cdh-hp/`

## 最初の1回だけ：GitHub の設定（リポジトリ所有者）
1. リポジトリの Settings → Pages を開く。
2. 「Build and deployment」の Source を、**GitHub Actions** にする。
3. （この設定の後に、`main` へ反映する。先に反映すると、公開の処理が「Pages が有効でない」と失敗する。その場合は、設定の後に、Actions から手動で再実行する）

## 検索に載せない設定（noindex）
- `data/site.json` の `"noindex": true` で、次の3つが入る。
  1. 全ページに `<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">`
  2. `robots.txt` で、巡回を断る（`Disallow: /`）
  3. `sitemap.xml` を作らない
- **注意：これは「検索に載せない」ための設定で、「見られない」ようにするものではない。** アドレスを知っている人は、誰でも見られる（GitHub Pages では、無料プランで、限定公開ができない）。検索サービスが設定を守らない場合は、載ることもあり得る。
- 検索を許可するとき（本番の公開）：`"noindex": false` にして、`python3 tools/build.py` → `python3 tools/check_site.py` → `main` に反映。`robots.txt` と `sitemap.xml` は、自動で切り替わる。独自ドメインにするときは、`origin` と `base_path`、`CNAME` も直す。

## 更新の手順
1. 作業ブランチで、変更する（`data/` や `templates/` を直し、`python3 tools/build.py`）。
2. `python3 tools/check_site.py` で、重大な問題が 0 件であることを確認する。
3. 画面を確認する（確認用の ZIP、または、画面の写真）。
4. ユーザーが「main に push して」と言ったら、`main` に反映する。反映すると、自動で公開される。
5. 公開後、アドレスを開いて、確認する。

## 元に戻す方法
- 直前の変更を取り消したいときは、`main` で、その変更を打ち消すコミット（`git revert`）を作って、反映する。
- 急ぎで公開を止めたいときは、Settings → Pages で、公開を止める（Unpublish）。

## フォームの接続（準備でき次第）
- 今は、`tools/import_wp.py` の `FORM_NOTICE`（電話・FAXの案内）が、フォームのあった場所に出ている。
- フォームができたら、`FORM_NOTICE` を、フォームへのリンク（ボタン）に差し替える（ページごとに、別々のフォームにする場合は、`PROVIDED` で、ページごとに指定する）。

## 表示が古いままのとき（ブラウザの保存）
- 配色などを変えても、ブラウザが古い設定ファイル（CSS）を保存したまま使い、見た目が変わらないことがある（特にスマホ）。
- 対策として、CSSとJSの名前に、内容から作る版の番号（`style.css?v=…`）を付けている（`tools/build.py` が自動で付ける）。ファイルの内容が変わると、番号が変わり、ブラウザは、新しい版を取りに行く。
- それでも古く見えるときは、①プライベートタブで開いて確かめる、②ページを引き下げて更新する、③（iPhone）設定 → Safari → 履歴とWebサイトデータを消去、の順に試す。
