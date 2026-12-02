#!/usr/bin/env python3
"""Scrape GTA 6 vehicles + stats from gtabase.com -> vehicles.json / vehicles.csv"""
import urllib.error, re, json, csv, sys, time, html, urllib.request
from concurrent.futures import ThreadPoolExecutor
B = "https://www.gtabase.com"
UA = {"User-Agent": "Mozilla/5.0"}

import os, hashlib
CACHE = os.environ.get("GTA_CACHE", "/tmp/gta6_cache")
os.makedirs(CACHE, exist_ok=True)

def get(url, tries=3):
    """GET con cache su disco (riprendibile), pausa cortese e niente retry sui 404."""
    fp = f"{CACHE}/{hashlib.md5(url.encode()).hexdigest()}.html"
    if os.path.exists(fp):
        return open(fp, encoding="utf8").read()
    err = None
    for i in range(tries):
        try:
            time.sleep(0.6)
            t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf8", "replace")
            open(fp, "w", encoding="utf8").write(t)
            return t
        except urllib.error.HTTPError as e:
            if e.code == 404: raise
            err = e; time.sleep(5 * (i + 1))
        except Exception as e:
            err = e; time.sleep(5 * (i + 1))
    raise err

def slugs():
    h = get(f"{B}/gta-6/vehicles/")
    m = re.search(r'"(015a,[a-z0-9,\-]+)"', h)
    return sorted(set(m.group(1).split(",")))

def clean(s):
    s = re.sub(r"<[^>]+>", "|", s)
    s = html.unescape(re.sub(r"\s*\|[\s|]*", " ", s)).strip()
    return s

SKIP = {"comparison", "migliori-veicoli"}
LINK = re.compile(r'/(?:it/)?gta-6/(?:vehicles|veicoli)/([a-z0-9][a-z0-9\-]+)["?#]')

def links(h):
    return {s for s in LINK.findall(h) if s not in SKIP and not s.startswith("best-")}

def parse(slug):
    url = f"{B}/gta-6/vehicles/{slug}"
    h = get(url)
    found = links(h)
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
    r["_links"] = sorted(found)
    return r

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    seen = set(slugs()); print(len(seen), "slugs iniziali", flush=True)
    seen |= links(get(f"{B}/gta-6/vehicles/"))
    todo, rows, bad = sorted(seen), {}, {}
    with ThreadPoolExecutor(2) as ex:
        while todo:
            batch, todo = todo, []
            def safe(s):
                try: return s, parse(s), None
                except Exception as e: return s, None, str(e)
            for s, r, e in ex.map(safe, batch):
                if r is None: bad[s] = e; print("FAIL", s, e[:60], flush=True); continue
                rows[s] = r
                for n in r.pop("_links"):
                    if n not in seen: seen.add(n); todo.append(n)
                if len(rows) % 25 == 0: print(len(rows), "schede, in coda", len(todo), flush=True)
    rows = [rows[k] for k in sorted(rows)]
    json.dump(rows, open(f"{out}/vehicles.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    with open(f"{out}/vehicles.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    json.dump(bad, open(f"{out}/failed.json", "w"), indent=1)
    print("ok", len(rows), "falliti", len(bad), flush=True)
