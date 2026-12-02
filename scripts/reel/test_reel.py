# 測試用：拿一個公開的協尋案件做新版 Reel（GitHub Actions 手動執行 reel-test.yml），輸出到 reel-test/
import json, os, subprocess, sys, urllib.request
SB = "https://nopyhfpaykkiieudvoko.supabase.co"; ANON = "sb_publishable_WCeVQIAPH0UEEzhTwovqkg_lJ8Qjydb"
cid = sys.argv[1]; extra = json.loads(sys.argv[2] or "{}") if len(sys.argv) > 2 else {}
r = urllib.request.Request(f"{SB}/rest/v1/cases_public?id=eq.{cid}&select=*", headers={"apikey": ANON})
c = json.loads(urllib.request.urlopen(r, timeout=30).read())[0]; c.update(extra)
os.makedirs("reel-test", exist_ok=True); loc = []
for i, u in enumerate((c.get("photos") or [])[:3]):
    p = f"reel-test/p{i}.jpg"; urllib.request.urlretrieve(u, p); loc.append(p)
c["photos_local"] = loc; c.setdefault("contact_phone", ""); json.dump(c, open("reel-test/c.json", "w"), ensure_ascii=False)
H = os.path.dirname(os.path.abspath(__file__))
for look in (0, 1, 2):
    subprocess.run([sys.executable, f"{H}/reel2.py", "reel-test/c.json", f"reel-test/look{look}", "--stills", "--look", str(look), "--seed", "5"], check=True)
subprocess.run([sys.executable, f"{H}/reel2.py", "reel-test/c.json", "reel-test/full", "--look", str(extra.get("_look", 0)), "--seed", "5"], check=True)
