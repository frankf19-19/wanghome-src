#!/usr/bin/env python3
"""每天把最近有變動的協尋案件頁送給 IndexNow（Bing、Yandex 等；ChatGPT 搜尋主要用 Bing）。
Cloudflare 機房送出時常被 Bing 擋（共用 IP 太多），所以改由 GitHub Actions 送。
不再每週重送整份 sitemap（Bing 會當成「批次模式」而降低收錄優先度）：
只送最近 30 小時有變動的案件，加上最近一天有改過的指南文章。"""
import json, re, sys, urllib.request, datetime, urllib.parse
SITE = "https://wangmiaotw.com/"
KEY = "73080c78bdeeab41a5d6fcb7fa0d1bc7"
SB = "https://nopyhfpaykkiieudvoko.supabase.co/rest/v1/"
ANON = "sb_publishable_WCeVQIAPH0UEEzhTwovqkg_lJ8Qjydb"
EPS = ["https://www.bing.com/indexnow", "https://api.indexnow.org/indexnow", "https://yandex.com/indexnow"]

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "wangmiaotw-indexnow/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r: return r.read()

def recent_cases(hours=30):
    since = (datetime.datetime.utcnow() - datetime.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = f"cases_public?last_activity=gte.{since}&select=id&limit=2000"
    rows = json.loads(get(SB + q, {"apikey": ANON, "Authorization": "Bearer " + ANON}))
    return [f"{SITE}p/{r['id']}" for r in rows]

def sitemap_core():
    xml = get(SITE + "sitemap.xml").decode("utf-8")
    locs = re.findall(r"<loc>([^<]+)</loc>", xml)
    return [u for u in locs if "/adopt/" not in u]

def changed_guides():
    """最近一天 lib/guides.js 有改過才送指南頁（需要 checkout fetch-depth > 1）"""
    import subprocess
    try:
        out = subprocess.run(["git", "log", "--since=26 hours ago", "--format=%h", "--", "lib/guides.js", "lib/learn.js"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception: return []
    if not out: return []
    xml = get(SITE + "sitemap-core.xml").decode("utf-8")
    return [u for u in re.findall(r"<loc>([^<]+)</loc>", xml) if "/g/" in u]

def send(urls):
    if not urls: print("nothing to send"); return True
    body = json.dumps({"host": "wangmiaotw.com", "key": KEY, "keyLocation": f"{SITE}{KEY}.txt", "urlList": urls[:500]}).encode()
    for ep in EPS:   # IndexNow 各家共享：一個入口收下就好，失敗才換下一個
        try:
            req = urllib.request.Request(ep, data=body, method="POST", headers={"Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=60) as r: st = r.status
        except urllib.error.HTTPError as e: st = e.code
        except Exception as e: st = str(e)[:60]
        print(ep, len(urls[:500]), st)
        if st in (200, 202): return True
    return False

if __name__ == "__main__":
    full = "--full" in sys.argv   # 只在大改版後手動用
    if full: urls = sitemap_core()
    else:
        cases = recent_cases(); g = changed_guides()
        urls = cases + g + ([SITE] if cases else []) + ([f"{SITE}g/", f"{SITE}llms-full.txt"] if g else [])
    urls = list(dict.fromkeys(urls))
    print("full" if full else "recent", len(urls))
    sys.exit(0 if send(urls) else 1)
