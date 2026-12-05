# 汪喵回家 — 找出要自動發文、還沒有 Reel 的網友協尋案件，做 Reel＋海報，上傳到 Supabase Storage
# 由 .github/workflows/auto-reel.yml 執行。之後 Edge Function social-post 會拿這兩個檔案發 FB／IG／Threads。
# 篩選條件和 social-post 一樣：協尋中、飼主同意分享、還沒發、沒隱藏、網站登記、72 小時內、不是站長自己登記（站長代發且寫好文案 social_caption 的例外）、有照片
import json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

SB = "https://nopyhfpaykkiieudvoko.supabase.co"
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip().strip('"').strip("'")
HERE = os.path.dirname(os.path.abspath(__file__))
PHOTO_RE = SB + "/storage/v1/object/public/photos/"
MAX_PER_RUN = 3

def req(method, path, body=None, ctype="application/json", extra=None):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    r = urllib.request.Request(SB + path, data=data, method=method)
    r.add_header("apikey", KEY)
    if KEY.startswith("eyJ"): r.add_header("Authorization", "Bearer " + KEY)
    if data is not None: r.add_header("Content-Type", ctype)
    for k, v in (extra or {}).items(): r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            t = resp.read()
            return json.loads(t) if t and resp.headers.get("content-type", "").startswith("application/json") else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path.split('?')[0]} HTTP {e.code} {e.read()[:200].decode('utf-8', 'replace')}")

def face_first(ph):
    """站長：協尋要用看得清楚五官（正面）的照片。照 photo_focus 的五官清楚度（fr：看得到兩隻眼睛＋頭夠大）排序，分數最高的排第一張（同分維持原順序）"""
    try:
        import re as _re
        keys = {p: _re.sub(r"(_t)?\.(jpe?g|png|webp)$", "", p.split("?")[0].split("#")[0][len(PHOTO_RE):], flags=_re.I) for p in ph}
        q = urllib.parse.urlencode([("select", "p,s,fr"), ("p", "in.(" + ",".join('"' + k + '"' for k in keys.values()) + ")")])
        sc = {r["p"]: (r["fr"] if r.get("fr") is not None else (r.get("s") or 0) * .5) for r in (req("GET", "/rest/v1/photo_focus?" + q) or [])}   # fr＝五官清楚度
        best = sorted(range(len(ph)), key=lambda i: (-(sc.get(keys[ph[i]], 0.05)), i))
        if best and sc.get(keys[ph[best[0]]], 0) > sc.get(keys[ph[0]], 0.05) + 0.1:
            print("封面換成五官比較清楚的照片：第", best[0] + 1, "張", sc)
            return [ph[best[0]]] + [p for j, p in enumerate(ph) if j != best[0]]
    except Exception as e:
        print("挑封面略過：", str(e)[:200])
    return ph

def one_case():
    """--case <id>：只做指定的這一件（不管建立時間、隱藏與否；已有 Reel 也重做）"""
    i = sys.argv.index("--case") if "--case" in sys.argv else -1
    cid = sys.argv[i + 1].strip() if 0 <= i < len(sys.argv) - 1 else ""
    if not re.fullmatch(r"[0-9a-f-]{36}", cid): return None
    q = urllib.parse.urlencode([("select", "id,name,species,sex,age_text,breed,colour,features,collar_desc,has_chip,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,owner_id,contact_name,contact_phone,phone_public,reward,created_at,social_caption"), ("id", "eq." + cid)])
    rows = req("GET", "/rest/v1/cases?" + q) or []
    out = []
    for c in rows:
        ph = [p for p in (c.get("photos") or []) if isinstance(p, str) and p.startswith(PHOTO_RE) and p.lower().split("?")[0].endswith((".jpg", ".jpeg"))]
        if ph: c["_photos"] = face_first(ph)[:3]; out.append(c)
    return out

def todo():
    now = datetime.now(timezone.utc)
    q = urllib.parse.urlencode([
        ("select", "id,name,species,sex,age_text,breed,colour,features,collar_desc,has_chip,lost_at,lost_city,lost_district,lost_place,lost_lat,lost_lng,photos,owner_id,contact_name,contact_phone,phone_public,reward,created_at,social_caption"),
        ("status", "eq.searching"), ("social_ok", "is.true"), ("social_posted_at", "is.null"), ("social_reel_url", "is.null"),
        ("hidden", "not.is.true"), ("or", "(source.is.null,source.eq.site)"),
        ("created_at", "lt." + (now - timedelta(minutes=10)).isoformat()), ("created_at", "gt." + (now - timedelta(hours=72)).isoformat()),
        ("order", "created_at.asc"), ("limit", "20")])
    rows = req("GET", "/rest/v1/cases?" + q) or []
    admins = {x["id"] for x in (req("GET", "/rest/v1/profiles?select=id&is_admin=is.true") or [])}
    out = []
    for c in rows:
        ph = [p for p in (c.get("photos") or []) if isinstance(p, str) and p.startswith(PHOTO_RE) and p.lower().split("?")[0].endswith((".jpg", ".jpeg"))]
        if not ph or not (c.get("name") or "").strip() or not c.get("lost_city"): continue
        if c.get("owner_id") in admins and not c.get("social_caption"): continue   # 站長代發：有寫好的文案才自動做
        lost = datetime.fromisoformat(c["lost_at"].replace("Z", "+00:00"))
        if now - lost > timedelta(days=30): continue
        c["_photos"] = face_first(ph)[:3]; out.append(c)
    return out[:MAX_PER_RUN]

def reel_count(exclude=None):
    """已經做過幾支自動 Reel（每做完一支，下一支就換一套版本）；不算這件自己，重做時才不會跟前一件撞同一套"""
    try: return len([x for x in (req("GET", "/rest/v1/cases?select=id&social_reel_url=not.is.null&limit=10000") or []) if x.get("id") != exclude])
    except Exception: return int(datetime.now(timezone.utc).timestamp() // 3600)

def main():
    if not KEY: print("沒有 SUPABASE_SERVICE_KEY"); return
    try: cs = one_case()
    except Exception as e: print('查詢失敗', str(e)[:300]); cs = []
    if cs is None:
        try: cs = todo()
        except Exception as e:
            # 資料庫還沒加欄位、金鑰失效…：記下來，不讓排程一直失敗寄信
            print("查詢失敗", str(e)[:300]); cs = []
    print("要做 Reel 的案件", len(cs))
    if "--check" in sys.argv:
        with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as f: f.write(f"n={len(cs)}\n")
        return
    for c in cs:
        try:
            with tempfile.TemporaryDirectory() as d:
                loc = []
                for i, u in enumerate(c["_photos"]):
                    p = os.path.join(d, f"p{i}.jpg"); urllib.request.urlretrieve(u, p); loc.append(p)
                cj = {k: v for k, v in c.items() if not k.startswith("_")}
                if not c.get("phone_public"): cj["contact_phone"] = ""
                cj["photos_local"] = loc
                cj["reel_n"] = reel_count(c["id"]) + int(os.environ.get("REEL_N_ADD") or 0)   # 第幾支 Reel：決定這支的配色、音樂、版型，跟上一支一定不同
                json.dump(cj, open(os.path.join(d, "c.json"), "w"), ensure_ascii=False)
                r = subprocess.run([sys.executable, os.path.join(HERE, "reel2.py"), os.path.join(d, "c.json"), os.path.join(d, "out")], capture_output=True, text=True, timeout=600)
                if r.returncode: raise RuntimeError(r.stderr[-400:])
                urls = {}
                for name, ct in (("reel.mp4", "video/mp4"), ("poster.jpg", "image/jpeg")):
                    bucket, path = ("social", f"reel/{c['id']}.mp4") if name == "reel.mp4" else ("photos", f"social/{c['id']}_poster.jpg")
                    req("POST", f"/storage/v1/object/{bucket}/{path}", open(os.path.join(d, "out", name), "rb").read(), ct, {"x-upsert": "true"})
                    urls[name] = f"{SB}/storage/v1/object/public/{bucket}/{path}"
                req("PATCH", f"/rest/v1/cases?id=eq.{c['id']}", {"social_reel_url": urls["reel.mp4"], "social_poster_url": urls["poster.jpg"]}, extra={"Prefer": "return=minimal"})
                print("完成", c["id"], r.stdout.strip())
        except Exception as e:
            print("失敗", c["id"], str(e)[:400])

if __name__ == "__main__":
    main()
