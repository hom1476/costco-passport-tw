#!/usr/bin/env python3
"""Refresh data.json from Daybuy's public Costco promotion pages.

Discovers current 年節特別優惠 wave pages from the promotions index,
parses items (name #code / 原價 / 折價 / 特價), and rewrites data.json.
Run by GitHub Actions daily; also runnable locally: python3 scripts/update_data.py
Only public pages are fetched, once per run, with a plain UA. If parsing
yields too few items the existing data.json is kept untouched.
"""
import datetime, html, json, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = "https://www.daybuy.tw/costco/promotions/"
UA = {"User-Agent": "costco-passport-tw/1.0 (personal deal list; daily refresh)"}
TAG = re.compile(r"<[^>]+>")
ITEM = re.compile(
    r"(?P<name>[^#\n]{2,80}?)\s*#(?P<code>\d{4,8})\b(?:\s*#\d{4,8}\b)*(?P<rest>[^#]{0,220}?)(?=(?:[^\n#]{2,80}?\s*#\d{4,8}\b)|$)",
    re.S)
PRICE = {
    "original": re.compile(r"原價[:：]?\s*([\d,]+)\s*元"),
    "discount": re.compile(r"(?:折價|省下金額)[:：]?\s*([\d,]+)\s*元"),
    "sale": re.compile(r"(?:特價|專案活動價)[:：]?\s*([\d,]+)\s*元"),
}

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def text_of(page_html):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", page_html)
    t = TAG.sub("\n", t)
    t = html.unescape(t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t))

IMG = re.compile(r'<img[^>]+(?:src|data-src|data-lazy-src)="(https?://[^"]+)"[^>]*>', re.I)
DM_SCAN = re.compile(r"/\d{12,}_\d+\.(?:jpg|jpeg|png)$|cover|telegram|logo", re.I)

def page_images(page_html):
    """[(pos, url)] of product photos, excluding DM scan pages and banners."""
    out = []
    for m in IMG.finditer(page_html or ""):
        url = html.unescape(m.group(1))
        if "daybuy.tw" in url and "/wp-content/uploads/" in url and not DM_SCAN.search(url):
            out.append((m.start(), url))
    return out

def parse_items(page_text, wave_id, page_html=""):
    items, seen = [], set()
    images = page_images(page_html)
    cursor = 0  # HTML offset after the previous item; photos must fall after it
    for m in ITEM.finditer(page_text):
        name = m.group("name").strip(" \n|")
        # drop leading navigation crumbs glued to the first item
        name = re.split(r"\n", name)[-1].strip()
        code = m.group("code")
        if len(name) < 3 or name.isdigit() or code in seen or "優惠" in name and "原價" not in m.group("rest"):
            continue
        rest = m.group("rest")
        vals = {}
        for k, rx in PRICE.items():
            pm = rx.search(rest)
            vals[k] = int(pm.group(1).replace(",", "")) if pm else None
        if vals["sale"] is None and vals["discount"] is None:
            continue
        if vals["discount"] is None and vals["original"] and vals["sale"]:
            vals["discount"] = vals["original"] - vals["sale"]
        seen.add(code)
        pos = page_html.find("#" + code, cursor) if page_html else -1
        image = ""
        if pos >= 0:
            between = [u for p, u in images if cursor <= p < pos]
            image = between[-1] if between else ""
            cursor = pos
        items.append({"name": name, "code": code, "wave": wave_id,
                      "image": image,
                      "note": "每公斤" if "/公斤" in rest else "", **vals})
    return items

def discover_waves(index_html):
    """Return [(url, title)] for 年節特別優惠 pages linked from the index."""
    out, seen = [], set()
    for href, title in re.findall(r'href="(https://www\.daybuy\.tw/costco/\d+/)"[^>]*>(.*?)</a>', index_html, re.S):
        title = html.unescape(TAG.sub("", title)).strip()
        if ("年節特別優惠" in title or "年節優惠" in title) and href not in seen:
            seen.add(href); out.append((href, title))
    return out

def wave_meta(url, title, page_text):
    m = re.search(r"(\d{1,2})/(\d{1,2})\([^)]*\)\s*~\s*(\d{1,2})/(\d{1,2})", title + page_text[:400])
    today = datetime.date.today()
    def yr(month):  # Dec waves belong to this year, Jan/Feb to next
        return today.year if month >= 10 else today.year + (1 if today.month >= 10 else 0)
    if m:
        sm, sd, em, ed = map(int, m.groups())
        start = f"{yr(sm)}-{sm:02d}-{sd:02d}"; end = f"{yr(em)}-{em:02d}-{ed:02d}"
    else:
        start = end = today.isoformat()
    if "平日限定" in title:
        wid, name, note = "weekday", "平日限定優惠", "週六及週日不適用"
    else:
        mm = re.search(r"第(\d+)檔", title)
        wid = f"wave{mm.group(1)}" if mm else "wave-" + url.rstrip("/").split("/")[-1]
        name = f"第{mm.group(1)}檔・四週優惠" if mm else title
        note = ""
    return {"id": wid, "name": name, "start": start, "end": end, "note": note, "source": url}

def main():
    old = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    waves, items = [], []
    for url, title in discover_waves(fetch(INDEX)):
        page = fetch(url)
        meta = wave_meta(url, title, text_of(page))
        parsed = parse_items(text_of(page), meta["id"], page)
        print(url, meta["name"], len(parsed), "items")
        if len(parsed) >= 5:
            waves.append(meta); items.extend(parsed)
    if len(items) < 20:  # source layout changed; keep last good data
        print("too few items parsed, keeping existing data.json", file=sys.stderr)
        return 1
    waves.sort(key=lambda w: (w["start"], w["id"]))
    data = {**old, "waves": waves, "items": items,
            "updated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"),
            "source_note": "價格整理自今購百科 Daybuy 公開懶人包，每日自動更新；實際售價與庫存以好市多賣場標示為準。"}
    (ROOT / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", len(items), "items,", len(waves), "waves")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
