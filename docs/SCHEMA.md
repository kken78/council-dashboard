# データ仕様（データ辞書）

## config.json（自治体プロファイル：1ファイル）
| キー | 説明 |
|---|---|
| town.name / council_term / seats | 自治体名・任期・議席数 |
| default_member_order | 既定の並び順（"seat"=議席番号順。中立既定） |
| members[] | 議員。name, kana, seat, kaiha, party, terms, role, photo, note（補欠当選等の前提注記） |
| themes[] | id, label, color, order |
| publication_rule / neutrality_policy / theme_policy | 掲載ルールと中立・分類方針の明文 |
| site_notice | ページの位置づけの断り書き。ページ上部・議員別／テーマ別の画面・フッターの先頭に出す（空なら出さない） |
| portal | 戻り先のポータル（label, url, top_label）。ページ上部（位置づけの帯の中）とフッターにリンクを出す（無ければ出さない）。上部の表示名は top_label、無ければ label を使う。フッターは label |
| ogp | SNS で共有したときのタグ（url, image, image_alt）。url があれば og:url・og:type・og:title（ページの題）・og:description（ページ冒頭の説明の最初の1文）を、image があれば og:image（1200×630）・og:image:alt・twitter:card（summary_large_image）・twitter:image を `<head>` に出す（無ければ出さない） |
| source / license | 出典・ライセンス（code=MIT, data_structure=CC BY 4.0, transcribed_text・member_photos=このリポジトリのライセンスの対象外。区分は LICENSE-DATA.md） |

## data/issue-NN.json（議会だより1号＝1ファイル）
| キー | 説明 |
|---|---|
| issue / session / year / month / published_date | 号・定例会・発行 |
| index_page | 一般質問一覧表（目次）のページ（通常8） |
| links.bulletin_pdf / minutes / video | 議会だよりPDF・会議録ページ（「本会議のご案内」ではなく「…・会議録」のページ）・録画 |
| members[] | name, kana, order（発言順）, page（本文ページ）, questions[] |

### questions[] の各要素
| キー | 必須 | 説明 |
|---|---|---|
| n | ○ | 質問番号 |
| published | ○ | 掲載=true／未掲載=false（3問以上で〇の付かないもの） |
| theme | ○ | 主テーマid（config.themesのidと一致）。件数集計・グラフはこの値だけを使う |
| sub_themes[] | 任意 | 副テーマid（複数可）。分野をまたぐ質問の「もう一方」。絞り込み・検索では効くが件数集計には入れない。主テーマとの重複・配列内の重複は不可 |
| title | ○ | 一覧表（目次）の題名 |
| answer_title | 掲載時 | 答弁の見出し |
| q | 掲載時 | 問の原文（改行は \n） |
| a[] | 掲載時 | 答弁ブロック {label, text}。labelが「答弁/答」以外は発言者名 |
| o[] | 任意 | 要望・質問を終えて等の他ブロック {label, text} |
| sic[] | 任意 | 読みの注。紙面の誤字を本文に紙面のまま持つ箇所の一覧（下の「読みの注」）。無ければ書かない |

未掲載（published:false）は title までで、q/a/o は持たない。

副テーマは省略可（既定＝なし）。既存号は未記載＝副テーマなしとして扱う。1問1テーマの原則（＝合計件数と質問数が一致する）を保つため、集計・グラフ・議員×テーマ表は主テーマのみで数える。

### 読みの注（sic[]）
本文（title・answer_title・q・a・o）は紙面の字のまま持ち、誤字も直さない。そのままでは、正しい語で探すと当たらない（例「目野町」を「日野町」で探す）。そこで、誤字の箇所と読みを本文とは別に持つ（2026-11-29、依頼者の決定）。形は shiga-hino-plans の附表の読みの注（PLAN_SCHEMA §9 の `sic`）にそろえた。

```jsonc
"sic": [ { "field": "a", "line": 1,        // field: title・answer_title・q・a・o のどれか。line: a・o の何ブロック目か（1始まり。a・o のときだけ）
           "text": "目野町",                // その欄の中の誤字の部分（紙面の字のまま。欄の中にそのまま現れる文字列）
           "read": "日野町",                // 読みの字。text を置き換える文字列
           "page": 12,                      // 紙面のページ（議会だよりの印刷のページ）
           "reason": "町名の誤字" } ]        // 読みが1つに決まる理由
```

| キー | 必須 | 説明 |
|---|---|---|
| field | ○ | 欄。title・answer_title・q・a・o のどれか。a・o は各ブロックの text を指す（label は対象にしない） |
| line | a・o のとき | a・o の何ブロック目か（1始まりの整数）。title・answer_title・q のときは書かない |
| text | ○ | 紙面の字。誤りの箇所が分かる最小の範囲にし、その欄に1回だけ現れるように取る（同じ欄に同じ誤りが2か所あれば、前後の字を含めて2つ書く） |
| read | ○ | 読みの字。text と違う字にする |
| page | ○ | 紙面のページ。title は一般質問一覧表（index_page）かその議員の本文のページ（page）、ほかの欄はその議員の本文のページ |
| reason | ○ | 読みが1つに決まる理由（例「町名の誤字」「助詞の脱字」「同じ欄の同じ語の字」） |

- 付けるのは、紙面のページの画像で紙面の字を確かめ、正しい字が1つに決まる誤字だけ。誤りかどうか決められないもの、読みが2つ以上考えられるもの（例：助詞が抜けていて、補う字が2通り考えられるもの）には付けない。
- 括弧・句読点・空白・全角と半角だけの違いは持たない。
- 画面は本文を紙面の字のまま出し、注のある字に印を添えて、読みの字を示す。質問一覧の検索は、題名を読みの字に置き換えた字でも当たる。
- オープンデータ（docs/data/）の本文は紙面の字のまま。questions.json は各質問に `sic`（上の形のまま。注が無ければ空の一覧。field の q・a・o は、questions.json の question_text・answers・other に当たる）を、questions.csv は列 `sic` を持つ（`欄 紙面の字→読みの字（P.ページ）` を「; 」でつなぐ。欄は title・answer_title・q と、a・o はブロックの番号を付けて a1・o1 の形）。

### 読みの注を付けなかった候補（data/sic-nashi.tsv）
読みの注の候補として調べたが、付けなかった字と理由を、この表に残す（2026-11-29、依頼者の決定）。同じ字をまた一から調べないためと、あとで見直す候補（会議録が入ったとき、正式な名前が分かったときなど）を探せるようにするため。この表は、画面にもオープンデータ（docs/data/）にも出さない（build.py は読まない）。

形は、タブ区切りの文字の表（UTF-8、1行目は列の名前）。値の中にタブと改行は書かない。1行は、1つの欄の中の1か所。同じ判断が2つの欄にまたがるとき（問と答で字が違うときなど）は、欄ごとに1行ずつ書く。

| 列 | 必須 | 説明 |
|---|---|---|
| issue | ○ | 号（整数。data/issue-NN.json の issue） |
| page | ○ | 紙面のページ。読みの注の page と同じ決まり（title は一般質問一覧表かその議員の本文のページ、ほかの欄はその議員の本文のページ） |
| member | ○ | 議員の名前。その号の members[].name と同じ字（例「山本 秀喜」） |
| q | ○ | 質問の番号（questions[].n） |
| field | ○ | 欄。title・answer_title・q・a・o のどれか。いまのデータの欄で書く |
| line | a・o のとき | a・o の何ブロック目か（1始まり）。title・answer_title・q のときは空 |
| text | ○ | 紙面の字。その欄に1回だけ現れる範囲にする（読みの注の text と同じ決まり） |
| yomi_an | ○ | 考えられる読み。2つ以上は「\|」でつなぐ（例 `していない\|しない`）。紙面の字そのものが読みの1つのときは、それも書いてよい |
| riyu | ○ | 付けなかった理由 |
| minaoshi | 任意 | 見直す条件（例「令和8年9月定例会議の会議録が入ったとき」）。無ければ空 |
| date | ○ | 付けないと決めた日（YYYY-MM-DD） |

- 同じ箇所に、読みの注（sic）と、この表の行の両方を書かない。読みの注を付けると決めたら、この表の行を消す。
- データの欄や字を直したときは、この表の field・line・text もあわせて直す。
- scripts/validate.py が、列、号・議員・質問がデータにあること、ページ、text がその欄に1回だけあること、読みの注と重ならないこと、日付の形を検査する。
