# 独自ドメイン（kcdh.jp）の設定手順

久留米歯科衛生専門学校の公式サイトを、独自ドメイン `https://kcdh.jp/` で公開するための手順です。
2026-12-18 時点では、**まだドメインを取得していません**（手順の確認のみ）。

- 本会（久留米歯科医師会）に準備してもらうことは、`docs/domain-request-for-association.md` にまとめています。
- このリポジトリは公開（Public）です。**メールアドレス・パスワード・支払い情報は、ここに書きません。**

## 全体の流れ

| # | 作業 | 担当 | 目安 |
|---|---|---|---|
| 0 | 名義・連絡先・支払い・担当者を決める | 学校・本会 | 取得の前 |
| 1 | リポジトリを Organization へ移す | 学校（GitHub の Owner） | 30分 |
| 2 | ドメインを取得する | 学校・本会（お名前.com） | 30分 |
| 3 | DNS を設定する | 学校・本会（お名前.com） | 15分＋反映待ち |
| 4 | Pages にカスタムドメインを設定する | 学校（GitHub） | 15分＋証明書待ち |
| 5 | サイト側の設定を直す | Claude（作業ブランチ） | 15分 |
| 6 | formzu の5フォームのアドレスを直す | 学校（formzu） | 30分 |
| 7 | 旧サイトから新アドレスへ転送する | 本会のサーバー担当者 | 新サイトの公開後 |

**手順 1 から 6 は、続けて行います**（理由は手順 1 の注意を参照）。

## 0．事前に決めること

- ドメイン名：`kcdh.jp`（wwwなし。公開アドレスは `https://kcdh.jp/`）。
- 名義：学校または久留米歯科医師会（→ 本会の手順書で決める）。
- 連絡先メール：共用メール。
- 支払い方法と、毎年の更新の担当者。
- お名前.com のアカウントを、誰が持つか（2人以上で管理できるようにする）。
- 取得前に、お名前.com の検索画面で、`kcdh.jp` が空いているか確認する。空いていない場合は、別の名前を、学校と相談して決める（この文書の `kcdh.jp` を読み替える）。

## 1．リポジトリを Organization へ移す

移動先：Organization `kurume-dental-association`。

1. 移動先の Organization で、作業する人が、リポジトリを作れる権限（Owner、またはその権限）を持っていることを確認する。
2. GitHub の `yoshidadent-lgtm/kurume-cdh-hp` → Settings → 一番下の「Danger Zone」→「Transfer ownership」。
3. 移動先に `kurume-dental-association` を入れ、リポジトリ名（`kurume-cdh-hp`）を確認して、実行する。
4. 移したあとに確認すること：
   - Settings → Pages：公開元が「GitHub Actions」のままか。
   - Actions：「GitHub Pages に公開」が動くか（Settings → Actions の権限）。
   - リポジトリの URL が `https://github.com/kurume-dental-association/kurume-cdh-hp` になっているか。
   - Claude のセッションの接続（移動後のリポジトリに、つなぎ直す）。

**注意：公開アドレスが変わります。**
移したあとの公開アドレスは、`https://kurume-dental-association.github.io/kurume-cdh-hp/` です。
formzu の「個人情報の取扱い」のリンク（今の `https://yoshidadent-lgtm.github.io/kurume-cdh-hp/privacy/`）は、リンク切れになります。
このため、手順 1 から 6 は、続けて行い、formzu の直しを1回で済ませます。

## 2．ドメインを取得する（お名前.com）

1. 共用メールで、お名前.com のアカウントを作る（既にあれば、それを使う）。2段階認証をオンにする。
2. `kcdh.jp` を検索して、空いているか確認する。
3. 「汎用JPドメイン」として申し込む（日本国内の住所が必要）。
4. 登録情報（名義・住所・電話・メール）を入力する。
5. 次の2つを、オンにする。
   - WHOIS情報公開代行（名義・住所を、公開しないため）
   - 自動更新（更新を忘れて、ドメインが失効するのを防ぐため）
6. 支払う。申し込み後に、メールでの確認が必要な場合は、期限内に済ませる。

## 3．DNS を設定する（お名前.com の DNS 設定）

`kcdh.jp` に、次のレコードを追加する。

| ホスト名 | 種別 | 値 |
|---|---|---|
| （空欄） | A | 185.199.108.153 |
| （空欄） | A | 185.199.109.153 |
| （空欄） | A | 185.199.110.153 |
| （空欄） | A | 185.199.111.153 |
| www | CNAME | kurume-dental-association.github.io |

- ネームサーバーは、お名前.com の標準のままにする。
- 反映には、数分から、長くて48時間かかる。
- 確認（任意。パソコンで）：`dig kcdh.jp +short` で、上の4つのアドレスが出れば、反映されている。
- GitHub の案内では、IPv6 用の `AAAA` レコードも、任意で追加できる（必須ではない）。

### ドメインの確認（おすすめ）
Organization の Settings → Pages →「Verified domains」→ ドメインを追加すると、TXT レコード（名前と値）が表示される。それを、お名前.com の DNS に、そのまま追加する。第三者が、このドメインを、勝手に Pages に設定するのを防げる。

## 4．GitHub Pages にカスタムドメインを設定する

1. 移動後のリポジトリ → Settings → Pages →「Custom domain」に `kcdh.jp` を入れて、Save。
2. 「DNS check」が成功する（緑のチェック）まで待つ。
3. 「Enforce HTTPS」が選べるようになったら、チェックを入れる。証明書が出るまで、15分から24時間かかる。
4. `https://kcdh.jp/` を、ブラウザで開いて、サイトが表示されるか確認する。`https://www.kcdh.jp/` が、`https://kcdh.jp/` に転送されることも確認する。

## 5．サイト側の設定を直す（Claude が行う）

1. `data/site.json` の `origin` を `https://kcdh.jp` に、`base_path` を空にする。
2. リポジトリの直下に、`CNAME` ファイル（中身は `kcdh.jp` の1行）を置く。
3. `python3 tools/build.py` → `python3 tools/check_site.py`（重大な問題 0件）。
4. 作業ブランチで確認し、画面を見せる。
5. **ドメインが使えるようになる（手順 4 の確認が済む）前に、`main` へは入れない。** 先に入れると、今の公開アドレスの表示が崩れる。
6. 「main に push して」の合図で、`main` に反映する。公開が更新されたら、`https://kcdh.jp/` で、全ページを確認する。

## 6．formzu の5つのフォームを直す（学校が行う）

フォームごとに、次の2か所のアドレスを直す。詳しくは、`docs/forms-formzu.md`。

1. 「トップページURL」：`https://kcdh.jp/`
2. 「個人情報の取扱いについて本文」の、アドレスの行：`https://kcdh.jp/privacy/`

対象：お問い合わせ、オープンキャンパス、学校見学会、資料請求、卒業生の名簿。
直したあとは、各フォームで試し送信をして、リンクが開くか確認する。

## 7．旧サイトからの転送（本会のサーバー担当者）

- 新サイトが、`https://kcdh.jp/` で、公開されたあとに行う。
- `kurume-dental.or.jp/kdhs/` へのアクセスを、`https://kcdh.jp/` へ、301（恒久的な転送）で送る。
- 旧サイトの内容は、公開まで、今のままにする。
- 設定する場所は、本会のサーバー（WordPress の設定、または `.htaccess` など）。担当者に、依頼する。
- 転送を設定したら、旧アドレスを開いて、新アドレスに移ることを確認する。

## 公開後の作業（別の作業）

- 検索への公開：`data/site.json` の `noindex` を外す。ドメインを設定しただけでは、検索には載らない。時期は、2027年2月頃の予定で、ユーザーの合図で行う。
- 本番の公開までに、「（準備中）」「【要確認】」を 0 にする（`python3 tools/build.py` が表示する）。
- PDF に書かれた旧アドレス（`kurume-dental.or.jp/kdhs/school/`）は、そのままにする（既存の方針）。

## うまくいかないとき

| 症状 | 確認すること |
|---|---|
| DNS check が通らない | 値の打ち間違い（A レコード4つ）。反映待ち（最大48時間）。ほかの A・AAAA レコードが残っていないか。 |
| Enforce HTTPS が選べない | 証明書の発行待ち（最大24時間）。いったん、カスタムドメインを外して入れ直すと、早まることがある。 |
| `https://kcdh.jp/` で、CSS・画像が出ない | `data/site.json` の `base_path` が空か。`main` の最新が公開されているか（Actions が成功しているか）。 |
| `www` が転送されない | `www` の CNAME が、`kurume-dental-association.github.io` になっているか。 |

## 元に戻す方法

1. Pages の「Custom domain」を空にする（公開アドレスは、`kurume-dental-association.github.io/kurume-cdh-hp/` に戻る）。
2. `data/site.json` の `origin` と `base_path` を元に戻し、`CNAME` を削除して、`main` に反映する。
3. formzu のアドレスを、元に戻す。
