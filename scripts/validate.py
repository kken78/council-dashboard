#!/usr/bin/env python3
"""データ検査: config と全 issue を読み、誤りを洗い出す。新号追加のたびに実行する。"""
import json, glob, os, re, sys, datetime
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
theme_ids = {t["id"] for t in cfg["themes"]}
member_names = {m["name"] for m in cfg["members"]}

errors, warns = [], []
seen_keys = set()
ONLINE = "--online" in sys.argv  # 会議録リンク先のページタイトルも確認する（要ネット）
minutes_ids = []  # (号, 会議録ページID)


def check_minutes_link(iss, url):
    """links.minutes は会議録のページ（タイトルが「〇〇・会議録」）を指す。
    「本会議のご案内」ページを入れてしまうと、会議録との照合（統合MCP等）が失敗する。
    会議録が未公開の号は案内ページを仮に入れてよいが、公開後に差し替える。"""
    if not url:
        warns.append(f"#{iss} links.minutes が空")
        return
    m = re.match(r"^https?://[^/]+/(\d{10})\.html$", url)
    if not m:
        warns.append(f"#{iss} links.minutes が会議録ページの形式（…/0000000000.html）ではない: {url}")
        return
    minutes_ids.append((iss, int(m.group(1))))
    if ONLINE:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (council-dashboard validate.py)"})
            html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")
            t = re.search(r"<title>([^<]*)", html)
            title = t.group(1) if t else ""
            if "会議録" not in title:
                warns.append(f"#{iss} links.minutes が会議録ページではない（タイトル「{title.strip()}」）。会議録の公開後に差し替える: {url}")
        except Exception as e:
            warns.append(f"#{iss} links.minutes を確認できない（{e}）: {url}")

SIC_FIELDS = ("title", "answer_title", "q", "a", "o")
SIC_KEYS = {"field", "line", "text", "read", "page", "reason"}


def check_sic(key, q, m, d):
    """読みの注（docs/SCHEMA.md「読みの注」）。紙面の字がその欄に1回だけあること、
    読みの字が紙面の字と違うこと、ページが号の範囲（title は一般質問一覧表かその議員の本文のページ、
    ほかの欄はその議員の本文のページ）にあることを確かめる。"""
    sic = q["sic"]
    if not isinstance(sic, list) or not sic:
        errors.append(f"{key}: sic は1つ以上の一覧で書く（無ければ項目ごと書かない）")
        return
    seen = set()
    for i, e in enumerate(sic):
        w = f"{key}: sic[{i}]"
        if not isinstance(e, dict):
            errors.append(f"{w} はオブジェクトで書く")
            continue
        extra = set(e) - SIC_KEYS
        if extra:
            errors.append(f"{w} に知らないキー: {sorted(extra)}")
        for k in ("field", "text", "read", "page", "reason"):
            if k not in e:
                errors.append(f"{w} に {k} が無い")
        fld = e.get("field")
        if fld not in SIC_FIELDS:
            errors.append(f"{w}.field は {list(SIC_FIELDS)} のどれか: {fld!r}")
            continue
        target, line_ok = None, True
        if fld in ("a", "o"):
            ln = e.get("line")
            blocks = q.get(fld) or []
            if not isinstance(ln, int) or isinstance(ln, bool) or not 1 <= ln <= len(blocks):
                errors.append(f"{w}.line は {fld} の何ブロック目か（1〜{len(blocks)} の整数）: {ln!r}")
                line_ok = False
            else:
                target = blocks[ln - 1].get("text")
        else:
            if "line" in e:
                errors.append(f"{w}.line は field が a・o のときだけ書く")
            target = q.get(fld)
        txt, read = e.get("text"), e.get("read")
        for k, v in (("text", txt), ("read", read), ("reason", e.get("reason"))):
            if k in e and (not isinstance(v, str) or not v.strip()):
                errors.append(f"{w}.{k} は空でない文字列で書く: {v!r}")
        if isinstance(txt, str) and txt and line_ok:
            if not isinstance(target, str):
                errors.append(f"{w}: 欄 {fld} に本文が無い")
            else:
                n = target.count(txt)
                if n != 1:
                    errors.append(f"{w}.text はその欄に1回だけ現れる範囲にする（いま {n} 回）: {txt!r}")
        if isinstance(read, str) and read == txt:
            errors.append(f"{w}.read が紙面の字と同じ: {read!r}")
        pg = e.get("page")
        ok_pages = {m["page"]} | ({d.get("index_page")} if fld == "title" else set())
        if not isinstance(pg, int) or isinstance(pg, bool):
            errors.append(f"{w}.page は整数で書く: {pg!r}")
        elif pg not in ok_pages:
            errors.append(f"{w}.page {pg} が号の範囲にない（{fld} は {sorted(p for p in ok_pages if p is not None)} のどれか）")
        k = (fld, e.get("line"), txt)
        if k in seen:
            errors.append(f"{w}: 同じ箇所の読みの注が重複: {k}")
        seen.add(k)


n_sic = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data", "issue-*.json"))):
    d = json.load(open(path, encoding="utf-8"))
    iss = d["issue"]
    check_minutes_link(iss, (d.get("links") or {}).get("minutes"))
    for m in d["members"]:
        if m["name"] not in member_names:
            warns.append(f"#{iss} 議員名がconfigに無い: {m['name']}")
        for q in m["questions"]:
            key = f"{iss}|{m['name']}|{q['n']}"
            if key in seen_keys:
                errors.append(f"重複キー: {key}")
            seen_keys.add(key)
            if q["theme"] not in theme_ids:
                errors.append(f"{key}: 未知のテーマ '{q['theme']}'")
            subs = q.get("sub_themes") or []
            if not isinstance(subs, list):
                errors.append(f"{key}: sub_themes は配列で書く")
                subs = []
            for st in subs:
                if st not in theme_ids:
                    errors.append(f"{key}: 未知の副テーマ '{st}'")
                elif st == q["theme"]:
                    errors.append(f"{key}: 副テーマが主テーマと同一 '{st}'")
            if len(set(subs)) != len(subs):
                errors.append(f"{key}: 副テーマが重複している")
            if q.get("published"):
                if not q.get("q") or not q.get("a"):
                    errors.append(f"{key}: 掲載なのに問・答が空")
                if not q.get("answer_title"):
                    warns.append(f"{key}: 答弁見出し(answer_title)が空")
            else:
                if q.get("q") or q.get("a"):
                    warns.append(f"{key}: 未掲載なのに本文がある")
            if "sic" in q:
                check_sic(key, q, m, d)
                n_sic += len(q["sic"]) if isinstance(q["sic"], list) else 0

# 読みの注を付けなかった候補の表（docs/SCHEMA.md「読みの注を付けなかった候補」）
NASHI_PATH = os.path.join(ROOT, "data", "sic-nashi.tsv")
NASHI_COLS = ["issue", "page", "member", "q", "field", "line", "text", "yomi_an", "riyu", "minaoshi", "date"]


def span_of(target, txt):
    """欄の字 target の中で txt が始まる位置と終わる位置（1回だけ現れるときだけ）。"""
    if not isinstance(target, str) or not txt or target.count(txt) != 1:
        return None
    i = target.find(txt)
    return (i, i + len(txt))


def check_sic_nashi(issues_by_no):
    """表の形、号・議員・質問がデータにあること、ページ、text がその欄に1回だけあること、
    読みの注（sic）と同じ箇所の字が重ならないこと、日付の形を確かめる。件数を返す。"""
    if not os.path.exists(NASHI_PATH):
        return 0
    rows = open(NASHI_PATH, encoding="utf-8").read().split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    if not rows or rows[0].split("\t") != NASHI_COLS:
        errors.append(f"sic-nashi.tsv: 1行目の列は {NASHI_COLS} にする")
        return 0
    seen, n = set(), 0
    for ln_no, raw in enumerate(rows[1:], 2):
        w = f"sic-nashi.tsv {ln_no}行目"
        cells = raw.split("\t")
        if len(cells) != len(NASHI_COLS):
            errors.append(f"{w}: 列の数が {len(cells)}（{len(NASHI_COLS)} にする）")
            continue
        n += 1
        r = dict(zip(NASHI_COLS, cells))
        for k in ("issue", "page", "member", "q", "field", "text", "yomi_an", "riyu", "date"):
            if not r[k].strip():
                errors.append(f"{w}: {k} が空")
        for k in ("issue", "page", "q"):
            if r[k] and not re.fullmatch(r"[0-9]+", r[k]):
                errors.append(f"{w}: {k} は整数で書く: {r[k]!r}")
        if r["date"]:
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", r["date"]):
                    raise ValueError
                datetime.date.fromisoformat(r["date"])
            except ValueError:
                errors.append(f"{w}: date は YYYY-MM-DD の日付で書く: {r['date']!r}")
        yomi = r["yomi_an"].split("|")
        if any(not y.strip() for y in yomi):
            errors.append(f"{w}: yomi_an に空の読みがある（「|」でつなぐ）: {r['yomi_an']!r}")
        if len(set(yomi)) != len(yomi):
            errors.append(f"{w}: yomi_an に同じ読みが重なっている: {r['yomi_an']!r}")
        fld = r["field"]
        if fld not in SIC_FIELDS:
            errors.append(f"{w}: field は {list(SIC_FIELDS)} のどれか: {fld!r}")
            continue
        if fld in ("a", "o"):
            if not re.fullmatch(r"[1-9][0-9]*", r["line"]):
                errors.append(f"{w}: line は field が a・o のとき1始まりの整数で書く: {r['line']!r}")
                continue
            line = int(r["line"])
        else:
            if r["line"]:
                errors.append(f"{w}: line は field が a・o のときだけ書く")
            line = None
        if not all(re.fullmatch(r"[0-9]+", r[k]) for k in ("issue", "page", "q")):
            continue
        d = issues_by_no.get(int(r["issue"]))
        if d is None:
            errors.append(f"{w}: 第{r['issue']}号のデータが無い")
            continue
        ms = [m for m in d["members"] if m["name"] == r["member"]]
        if not ms:
            errors.append(f"{w}: 第{r['issue']}号に議員 {r['member']!r} が無い")
            continue
        m = ms[0]
        qs = [q for q in m["questions"] if q["n"] == int(r["q"])]
        if not qs:
            errors.append(f"{w}: 第{r['issue']}号 {r['member']} に質問 {r['q']} が無い")
            continue
        q = qs[0]
        ok_pages = {m["page"]} | ({d.get("index_page")} if fld == "title" else set())
        if int(r["page"]) not in ok_pages:
            errors.append(f"{w}: page {r['page']} が号の範囲にない（{fld} は {sorted(p for p in ok_pages if p is not None)} のどれか）")
        if fld in ("a", "o"):
            blocks = q.get(fld) or []
            if not 1 <= line <= len(blocks):
                errors.append(f"{w}: line は {fld} の何ブロック目か（1〜{len(blocks)}）: {line}")
                continue
            target = blocks[line - 1].get("text")
        else:
            target = q.get(fld)
        txt = r["text"]
        if not isinstance(target, str):
            errors.append(f"{w}: 欄 {fld} に本文が無い")
            continue
        if txt and target.count(txt) != 1:
            errors.append(f"{w}: text はその欄に1回だけ現れる範囲にする（いま {target.count(txt)} 回）: {txt!r}")
            continue
        key = (r["issue"], r["member"], r["q"], fld, line, txt)
        if key in seen:
            errors.append(f"{w}: 同じ箇所の行が重複: {key}")
        seen.add(key)
        # 読みの注と重ならないこと（同じ欄の、同じ字の範囲に sic が付いていない）
        sp = span_of(target, txt)
        for e in (q.get("sic") or []):
            if not isinstance(e, dict) or e.get("field") != fld or (fld in ("a", "o") and e.get("line") != line):
                continue
            sp2 = span_of(target, e.get("text"))
            if sp and sp2 and sp[0] < sp2[1] and sp2[0] < sp[1]:
                errors.append(f"{w}: 読みの注（sic）の {e.get('text')!r} と同じ字に重なる。付けたものと付けなかったものは分ける")
    return n


def check_nashi_not_output():
    """この表は画面にもオープンデータにも出さない。build.py と src/ が表を読まないこと、
    docs/ の出力に表の理由・見直す条件の字が無いことを確かめる。"""
    for p in [os.path.join(ROOT, "build.py")] + sorted(glob.glob(os.path.join(ROOT, "src", "*.py"))):
        s = open(p, encoding="utf-8").read()
        if "sic-nashi" in s or "sic_nashi" in s:
            errors.append(f"{os.path.relpath(p, ROOT)} が sic-nashi.tsv を読んでいる（画面とオープンデータに出さない）")
    if not os.path.exists(NASHI_PATH):
        return
    rows = [l.split("\t") for l in open(NASHI_PATH, encoding="utf-8").read().split("\n")[1:] if l]
    words = {c[i] for c in rows if len(c) == len(NASHI_COLS) for i in (NASHI_COLS.index("riyu"), NASHI_COLS.index("minaoshi")) if c[i]}
    outs = [os.path.join(ROOT, "docs", "index.html")] + sorted(glob.glob(os.path.join(ROOT, "docs", "data", "*")))
    for p in outs:
        if not os.path.isfile(p):
            continue
        s = open(p, encoding="utf-8", errors="replace").read()
        for wd in sorted(words):
            if wd in s:
                errors.append(f"{os.path.relpath(p, ROOT)} に sic-nashi.tsv の字がある（画面とオープンデータに出さない）: {wd[:30]!r}")


issues_by_no = {}
for p in glob.glob(os.path.join(ROOT, "data", "issue-*.json")):
    d = json.load(open(p, encoding="utf-8"))
    issues_by_no[d["issue"]] = d
n_nashi = check_sic_nashi(issues_by_no)
check_nashi_not_output()

# 会議録ページのIDは号を追うごとに大きくなる。小さくなる号は案内ページ等を入れている可能性が高い
mx = (None, 0)
for iss, mid in sorted(minutes_ids):
    if mid <= mx[1]:
        warns.append(f"#{iss} links.minutes のページIDが第{mx[0]}号より小さい（会議録ではなく案内ページの可能性。未公開なら公開後に差し替え）")
    else:
        mx = (iss, mid)

print(f"検査: issue {len([1 for _ in glob.glob(os.path.join(ROOT,'data','issue-*.json'))])}件 / 質問 {len(seen_keys)}件 / 読みの注 {n_sic}件 / 読みの注を付けなかった候補 {n_nashi}件")
for w in warns: print("  [warn]", w)
for e in errors: print("  [ERROR]", e)
if errors:
    print(f"\nNG: {len(errors)} 件のエラー"); sys.exit(1)
print(f"\nOK（warn {len(warns)} 件）")
