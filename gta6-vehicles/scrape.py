#!/usr/bin/env python3
"""Scrape GTA 6 vehicles + stats from gtabase.com -> vehicles.json / vehicles.csv"""
import re, json, csv, sys, time, html, urllib.request
from concurrent.futures import ThreadPoolExecutor
B = "https://www.gtabase.com"
UA = {"User-Agent": "Mozilla/5.0"}

def get(url, tries=4):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf8", "replace")
        except Exception as e:
            err = e; time.sleep(2 * (i + 1))
    raise err

def slugs():
    h = get(f"{B}/gta-6/vehicles/")
    m = re.search(r'"(015a,[a-z0-9,\-]+)"', h)
    return sorted(set(m.group(1).split(",")))

def clean(s):
    s = re.sub(r"<[^>]+>", "|", s)
    s = html.unescape(re.sub(r"\s*\|[\s|]*", " ", s)).strip()
    return s

def parse(slug):
    url = f"{B}/gta-6/vehicles/{slug}"
    h = get(url)
    r = {"slug": slug, "url": url}
    m = re.search(r"<h1>(.*?)</h1>", h, re.S)
    r["name"] = clean(m.group(1)) if m else ""
    for m in re.finditer(r'<li class="field-entry ([^"]*)">(.*?)</li>', h, re.S):
        cls, body = m.group(1).split()[0], m.group(2)
        lab = re.search(r'<div class="field-label">(.*?)</div>', body, re.S)
        val = re.search(r'<div class="field-value">(.*?)</div>', body, re.S)
        if cls == "rating-asphalt":
            r["rating_asphalt"] = clean(body); continue
        if lab:
            key = cls.replace("-", "_")
            r[key] = clean(val.group(1)) if val else clean(re.sub(r'<div class="field-label">.*?</div>', "", body, flags=re.S))
    return r

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    sl = slugs(); print(len(sl), "slugs")
    def safe(s):
        try: return parse(s)
        except Exception as e: print("FAIL", s, e); return {"slug": s, "error": str(e)}
    with ThreadPoolExecutor(4) as ex: rows = list(ex.map(safe, sl))
    json.dump(rows, open(f"{out}/vehicles.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    with open(f"{out}/vehicles.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print("ok", len(rows), "errors", sum('error' in r for r in rows))
