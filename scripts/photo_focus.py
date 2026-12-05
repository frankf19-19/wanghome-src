#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
汪喵回家 — 照片焦點：找出每張毛孩照片的「頭臉」在哪裡，存到 photo_focus（x、y 是頭臉中心的百分比）。
網站清單的縮圖是裁切顯示（object-fit: cover），用 object-position 對準頭臉，就不會只看到肚子或把頭切掉。

模型：OWLv2（開放詞彙物件偵測），問「狗的頭／貓的頭」；找不到再用 YOLOX 找整隻，取身體框上方。
環境變數：SUPABASE_URL、SUPABASE_SERVICE_KEY、BUDGET_SEC；--count 只數還有幾張；--debug DIR 把標示結果存成圖片（不寫資料庫）。
"""
import os, re, sys, time, json
from photo_match import sb, sb_all, note, fetch_img

T0 = time.time(); BUDGET = int(os.environ.get("BUDGET_SEC", "1500"))
PFX = "/storage/v1/object/public/photos/"
QUERIES = ["a dog's head", "a cat's head", "the face of a dog", "the face of a cat"]
EYES = ["an eye of a cat", "an eye of a dog", "an animal eye"]   # 看得到兩隻眼睛＝正面、五官清楚

def key(u):
    u = str(u or "").split("#")[0].split("?")[0]
    i = u.find(PFX)
    if i < 0: return None
    return re.sub(r"(_t)?\.(jpe?g|png|webp)$", "", u[i + len(PFX):], flags=re.I)

def todo(limit=None):
    urls = []
    for path in ("cases?select=photos&order=created_at.desc", "found_reports?select=photos&order=created_at.desc", "rehomes?select=photos&order=created_at.desc"):
        try: rows = sb_all(path)
        except Exception as e: note(f"{path.split('?')[0]} 讀不到：{e}"); rows = []
        for r in rows:
            for u in (r.get("photos") or []):
                k = key(u)
                if k: urls.append((k, str(u).split("#")[0]))
    have = {r["p"] for r in sb_all("photo_focus?select=p&fr=not.is.null&order=p.asc")} if "--redo" not in sys.argv else set()
    seen, out = set(), []
    for k, u in urls:
        if k in seen or k in have: continue
        seen.add(k); out.append((k, u))
    return out[:limit] if limit else out

_m = {}
def heads(im):
    import torch
    from transformers import Owlv2Processor, Owlv2ForObjectDetection
    if not _m:
        _m["p"] = Owlv2Processor.from_pretrained("google/owlv2-base-patch16-ensemble")
        _m["m"] = Owlv2ForObjectDetection.from_pretrained("google/owlv2-base-patch16-ensemble").eval()
    p, m = _m["p"], _m["m"]
    w, h = im.size; S = max(w, h)
    inp = p(text=[QUERIES + EYES], images=im, return_tensors="pt")
    with torch.no_grad(): out = m(**inp)
    # OWLv2 會把圖補成正方形，座標以長邊為準
    ts = torch.tensor([[S, S]])
    ip = getattr(p, "image_processor", None)
    if ip is not None and hasattr(ip, "post_process_object_detection"): res = ip.post_process_object_detection(out, threshold=0.05, target_sizes=ts)[0]
    else: res = p.post_process_grounded_object_detection(outputs=out, threshold=0.05, target_sizes=ts)[0]
    boxes = []; _m["eyes"] = []
    for sc, lb, bx in zip(res["scores"].tolist(), res["labels"].tolist(), res["boxes"].tolist()):
        x0, y0, x1, y1 = [max(0, v) for v in bx]; x1 = min(w, x1); y1 = min(h, y1)
        if lb >= len(QUERIES):
            if sc >= 0.08: _m["eyes"].append((sc, x0, y0, x1, y1))
            continue
        if x1 - x0 < w * .04 or y1 - y0 < h * .04: continue
        boxes.append((sc, x0, y0, x1, y1))
    return sorted(boxes, reverse=True)

def frontal(im, box):
    """五官清楚度 0～1：頭框裡看得到幾隻眼睛（正面＝兩隻）＋頭在畫面裡夠不夠大"""
    if not box: return 0.0
    w, h = im.size; x0, y0, x1, y1 = box; mx, my = (x1 - x0) * .1, (y1 - y0) * .1
    pts = []
    for sc, a, b, c, d in sorted(_m.get("eyes", []), reverse=True):
        cx, cy = (a + c) / 2, (b + d) / 2
        if not (x0 - mx <= cx <= x1 + mx and y0 - my <= cy <= y1 + my): continue
        if (c - a) > (x1 - x0) * .6: continue   # 太大的不是眼睛
        if any(abs(cx - px) < (x1 - x0) * .12 and abs(cy - py) < (y1 - y0) * .12 for px, py in pts): continue
        pts.append((cx, cy))
    size = min(1.0, (((x1 - x0) * (y1 - y0)) / (w * h)) ** .5 * 2.5)
    return round(.65 * min(len(pts), 2) / 2 + .35 * size, 3)

def body(im):
    try:
        from photo_detect import detect
        r = detect(im, os.path.join(os.path.dirname(__file__), "..", "ai", "yolox_nano.onnx"))
        return r[0] if r else None
    except Exception as e:
        note(f"YOLOX 失敗：{e}"); return None

def focus(im):
    f = _focus(im)
    return f + (frontal(im, f[3]),)

def _focus(im):
    w, h = im.size
    hb = heads(im)
    if hb and hb[0][0] >= 0.12:
        s, x0, y0, x1, y1 = hb[0]; A = (x1 - x0) * (y1 - y0)
        # 模型常把「整隻」也當成頭：如果裡面還有一個小很多、分數也不差的框（真正的頭），用小的
        inner = [b for b in hb[1:12] if b[0] >= s * .45 and (b[3] - b[1]) * (b[4] - b[2]) <= A * .45
                 and b[1] >= x0 - 8 and b[2] >= y0 - 8 and b[3] <= x1 + 8 and b[4] <= y1 + 8]
        if inner:
            s2, x0, y0, x1, y1 = inner[0]
            return round(100 * (x0 + x1) / 2 / w), round(100 * (y0 + (y1 - y0) * .45) / h), round(s2, 3), (x0, y0, x1, y1), "head"
        big = A > w * h * .35   # 框很大＝多半是整隻：頭通常在上面
        return round(100 * (x0 + x1) / 2 / w), round(100 * (y0 + (y1 - y0) * (.3 if big else .45)) / h), round(s, 3), (x0, y0, x1, y1), "big" if big else "head"
    b = body(im)
    if b:
        s, c, x0, y0, x1, y1 = b
        # 沒找到頭：身體框上方四分之一處（狗貓的頭通常在上面）
        return round(100 * (x0 + x1) / 2 / w), round(100 * (y0 + (y1 - y0) * .25) / h), 0.01, (x0, y0, x1, y1), "body"
    return 50, 40, 0.0, None, "none"

def debug_img(im, f, path):
    from PIL import ImageDraw
    x, y, s, bx, how, fr = f
    im = im.copy(); d = ImageDraw.Draw(im); w, h = im.size
    if bx: d.rectangle(bx, outline=(255, 80, 0) if how == "head" else (0, 160, 255), width=4)
    d.ellipse((x * w / 100 - 8, y * h / 100 - 8, x * w / 100 + 8, y * h / 100 + 8), fill=(255, 0, 0))
    # 模擬清單卡片（寬 4：高 3）和正方形的裁切
    def crop(ar):
        if w / h > ar: cw, ch = h * ar, h
        else: cw, ch = w, w / ar
        l = (w - cw) * x / 100; t = (h - ch) * y / 100
        return im.crop((int(l), int(t), int(l + cw), int(t + ch))).resize((240, int(240 / ar)))
    from PIL import Image
    a, b = crop(4 / 3), crop(1)
    im.thumbnail((360, 360))
    can = Image.new("RGB", (360 + 250 + 250, 360), "white"); can.paste(im, (0, 0)); can.paste(a, (370, 0)); can.paste(b, (620, 0))
    ImageDraw.Draw(can).text((370, 300), f"{how} {s} fr={fr}", fill=(0, 0, 0))
    can.save(path, quality=80)

def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    rows = todo(int(os.environ.get("DEBUG_N", "40")) if dbg else None)
    if "--count" in sys.argv:
        print(len(rows))
        if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"n={len(rows)}\n")
        return
    if not rows: note("照片焦點：沒有新的"); return
    import torch; torch.set_num_threads(4)
    if dbg: os.makedirs(dbg, exist_ok=True)
    buf, done, stat = [], 0, {}
    for i, (k, u) in enumerate(rows):
        if time.time() - T0 > BUDGET: break
        im = fetch_img(u)
        if im is None:
            if not dbg: buf.append({"p": k, "x": 50, "y": 40, "s": -1, "fr": 0})
            continue
        f = focus(im); stat[f[4]] = stat.get(f[4], 0) + 1
        if dbg: debug_img(im, f, os.path.join(dbg, f"{i:03d}.jpg")); print(k, f[:3], f[4], flush=True)
        else: buf.append({"p": k, "x": f[0], "y": f[1], "s": f[2], "fr": f[5]})
        done += 1
        if len(buf) >= 20:
            sb("POST", "photo_focus?on_conflict=p", buf, prefer="resolution=merge-duplicates"); buf = []
    if buf: sb("POST", "photo_focus?on_conflict=p", buf, prefer="resolution=merge-duplicates")
    note(f"照片焦點：完成 {done} 張（共 {len(rows)} 張待處理）・{json.dumps(stat, ensure_ascii=False)}")

if __name__ == "__main__": main()
