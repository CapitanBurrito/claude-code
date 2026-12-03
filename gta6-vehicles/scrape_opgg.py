#!/usr/bin/env python3
"""GTA 6 vehicles da op.gg (robots.txt: Allow /) -> opgg_vehicles.json/csv. Cache su disco, 2 worker, pause."""
import re, json, csv, sys, os, time, html, hashlib, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
B = "https://op.gg"; UA = {"User-Agent": "Mozilla/5.0"}
CACHE = os.environ.get("OPGG_CACHE", "/tmp/opgg_cache"); os.makedirs(CACHE, exist_ok=True)
SKIP = {"best", "fastest"}

def get(url, tries=3):
    fp = f"{CACHE}/{hashlib.md5(url.encode()).hexdigest()}.html"
    if os.path.exists(fp): return open(fp, encoding="utf8").read()
    err = None
    for i in range(tries):
        try:
            time.sleep(0.8)
            t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf8", "replace")
            open(fp, "w", encoding="utf8").write(t); return t
        except urllib.error.HTTPError as e:
            if e.code == 404: raise
            err = e; time.sleep(3)
        except Exception as e: err = e; time.sleep(3)
    raise err

def text(h):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    return [x.strip() for x in html.unescape(re.sub(r"\|\s*", "|", t)).split("|") if x.strip()]

KEYS = ["Original name", "Category", "Type", "Resembles", "Source", "Speed", "Acceleration", "Asphalt handling",
        "Off-road handling", "Strength", "Road rating", "Off-road rating", "Registration cost", "Sell value (stolen)"]

def parse(slug):
    h = get(f"{B}/gta6/vehicles/{slug}")
    tk = text(h); r = {"slug": slug, "url": f"{B}/gta6/vehicles/{slug}"}
    m = re.search(r"<title>(.*?)</title>", h, re.S); r["title"] = html.unescape(m.group(1)) if m else ""
    try: i = tk.index("Back to list"); r["name"] = tk[i + 1]
    except ValueError: pass
    for k in KEYS:
        if k in tk:
            j = tk.index(k)
            if j + 1 < len(tk): r[k.lower().replace(" ", "_").replace("-", "_").replace("(", "").replace(")", "")] = tk[j + 1]
    return r

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    lst = get(f"{B}/gta6/vehicles")
    sl = sorted({s for s in re.findall(r"/gta6/vehicles/([a-z0-9][a-z0-9\-]+)", lst) if s not in SKIP})
    print(len(sl), "slug", flush=True)
    def safe(s):
        try: return parse(s)
        except Exception as e: print("FAIL", s, str(e)[:60], flush=True); return {"slug": s, "error": str(e)}
    rows = []
    with ThreadPoolExecutor(2) as ex:
        for n, r in enumerate(ex.map(safe, sl), 1):
            rows.append(r)
            if n % 25 == 0: print(n, "schede", flush=True)
    json.dump(rows, open(f"{out}/opgg_vehicles.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    with open(f"{out}/opgg_vehicles.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print("ok", len(rows), "errori", sum("error" in r for r in rows), flush=True)
