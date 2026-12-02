# 汪喵回家 — 協尋 Reel 第二代（9:16，約 20 秒，逐格動畫）
# 用法：python3 reel2.py case.json outdir [--look N] [--seed N]
#   case.json 欄位同 auto_reel.py（name, species, sex, age_text, breed, colour, features, collar_desc, has_chip,
#   lost_at, lost_city, lost_district, lost_place, lost_lat, lost_lng, contact_name, contact_phone, id, photos_local）
#   另外可選 notes：[[大字, 小字], ...] 手動指定特徵卡（人工發文時用）
# 輸出：outdir/reel.mp4、outdir/poster.jpg（poster 沿用 auto_reel 的海報）
#
# 跟第一代的差別：
#   1. 第一秒就是滿版照片＋名字＋走失地區（滑影片的人 1 秒內就知道是什麼）
#   2. 台灣地圖從全島拉近到走失的縣市、鄉鎮，標出走失點（附近的人一看就知道「是我家附近」）
#   3. 特徵用字卡一張一張跳出來，畫面全程有字幕，不開聲音也看得懂
#   4. 上方有進度條，最後電話放最大，畫面可以無縫重播
#   5. 每支隨機：配色（3 種）、場景順序、轉場、文字動畫、照片運鏡、音樂，不會兩支長一樣
# 規則：不用「牠」，用男生／女生；電話單獨一行＋稱呼；資料全部來自案件，不編造。
import json, math, os, random, re, subprocess, sys
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import auto_reel as A   # 沿用：facts()、poster()、字型、電話格式

W, H, FPS = 1080, 1920, 30
CJK = '/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc'
_FC = {}
def F(sz, w='Bold'):
    k = (sz, w)
    if k not in _FC:
        for x in (w, 'Bold', 'Regular'):
            if os.path.exists(CJK.format(x)): _FC[k] = ImageFont.truetype(CJK.format(x), sz, index=3); break
    return _FC[k]
def NUM(sz):
    p = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    return ImageFont.truetype(p, sz) if os.path.exists(p) else F(sz, 'Black')
ICON = Image.open(os.path.join(ROOT, 'icon-512.png')).convert('RGBA')

# ---------- 三種氣氛（都偏沉穩：找狗是嚴肅的事）
LOOKS = [
    dict(name='night', bg=(18, 24, 32), land=(58, 70, 86), land2=(78, 92, 110), edge=(118, 134, 152), hi=(235, 168, 76), pin=(240, 92, 72),
         ink=(250, 248, 244), mut=(176, 186, 198), chip=(255, 255, 255), chipink=(24, 28, 34), tag=(214, 64, 52), sea=(14, 19, 26)),
    dict(name='paper', bg=(240, 234, 222), land=(246, 240, 228), land2=(236, 226, 206), edge=(170, 150, 124), hi=(196, 112, 64), pin=(190, 52, 40),
         ink=(40, 32, 26), mut=(110, 98, 86), chip=(255, 252, 246), chipink=(40, 32, 26), tag=(176, 54, 40), sea=(196, 212, 214)),
    dict(name='mist', bg=(226, 234, 238), land=(240, 244, 246), land2=(226, 234, 238), edge=(128, 150, 164), hi=(54, 110, 140), pin=(214, 84, 60),
         ink=(22, 36, 46), mut=(84, 104, 116), chip=(255, 255, 255), chipink=(22, 36, 46), tag=(196, 70, 52), sea=(172, 196, 210)),
]

# ---------- 小工具
def clamp(x, a=0., b=1.): return a if x < a else b if x > b else x
def ease(x): x = clamp(x); return 1 - (1 - x) ** 3                      # easeOutCubic
def ease2(x): x = clamp(x); return x * x * (3 - 2 * x)                   # smoothstep
def back(x):                                                            # easeOutBack（字卡彈出）
    x = clamp(x); c = 1.5; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def lerp(a, b, t): return a + (b - a) * t
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))

def cover(im, w, h, fx=.5, fy=.42):
    im = im.convert('RGB'); s = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
    l = int((im.width - w) * fx); t = int((im.height - h) * fy)
    return im.crop((l, t, l + w, t + h))

class Shot:
    """照片運鏡：先做一張比畫面大一點的底圖（橫的照片用模糊延伸＋原圖），每格只做裁切＋縮放"""
    def __init__(self, im, move, w=W, h=H):
        im = ImageOps.exif_transpose(im).convert('RGB'); self.w, self.h = w, h
        big_w, big_h = int(w * 1.18), int(h * 1.18)
        ar = im.width / im.height
        if ar > 0.75:   # 橫的或方的照片：直接裁會切掉太多，用模糊延伸當底，原圖完整放中間偏上
            base = cover(im, big_w, big_h).filter(ImageFilter.GaussianBlur(40))
            base = Image.blend(base, Image.new('RGB', base.size, (0, 0, 0)), .35)
            fw = big_w; fh = int(fw / ar)
            if fh > big_h * .78: fh = int(big_h * .78); fw = int(fh * ar)
            ph = im.resize((fw, fh), Image.LANCZOS)
            base.paste(ph, ((big_w - fw) // 2, int(big_h * .40 - fh / 2)))
        else:
            base = cover(im, big_w, big_h, .5, .38)
        self.base = base; self.move = move
    def at(self, t):
        bw, bh = self.base.size; m = self.move; e = ease2(t)
        if m == 'in': z = lerp(1.0, 1.12, e); cx, cy = .5, .45
        elif m == 'out': z = lerp(1.12, 1.0, e); cx, cy = .5, .45
        elif m == 'left': z = 1.06; cx, cy = lerp(.56, .44, e), .45
        else: z = 1.06; cx, cy = lerp(.44, .56, e), .45   # right
        cw, ch = bw / z, bh / z
        x0 = clamp(cx * bw - cw / 2, 0, bw - cw); y0 = clamp(cy * bh - ch / 2, 0, bh - ch)
        return self.base.resize((self.w, self.h), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

def shade(img, top=.0, bot=.0, col=(0, 0, 0)):
    """上下漸層壓暗，讓白字在任何照片上都看得清楚"""
    g = Image.new('L', (1, H))
    for y in range(H):
        a = 0
        if top and y < H * .38: a = max(a, top * (1 - y / (H * .38)) ** 1.4)
        if bot and y > H * .45: a = max(a, bot * ((y - H * .45) / (H * .55)) ** 1.3)
        g.putpixel((0, y), int(255 * a))
    return g.resize((W, H))
_SH = {}
def darken(img, top, bot):
    k = (top, bot)
    if k not in _SH: _SH[k] = shade(None, top, bot)
    return Image.composite(Image.new('RGB', (W, H), (8, 10, 14)), img, _SH[k])

def text_w(d, t, f): return d.textlength(t, font=f)
def fit(d, t, w, start, minsz=26, weight='Black'):
    sz = start
    while sz > minsz and d.textlength(t, font=F(sz, weight)) > w: sz -= 2
    return F(sz, weight)

def draw_text(img, xy, t, f, fill, alpha=1., shadow=True, anchor='la'):
    """可淡入的文字（畫在獨立圖層再疊上去）"""
    if alpha <= 0: return
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if shadow: d.text((xy[0] + 2, xy[1] + 3), t, font=f, fill=(0, 0, 0, int(140 * alpha)), anchor=anchor)
    d.text(xy, t, font=f, fill=fill + (int(255 * alpha),), anchor=anchor)
    img.alpha_composite(lay)

def anim_text(img, x, y, t, f, fill, p, mode, shadow=True, anchor='la'):
    """文字進場：up（往上滑入）、fade、type（逐字出現）"""
    if p <= 0: return
    if mode == 'type':
        n = max(1, int(len(t) * clamp(p * 1.3)))
        draw_text(img, (x, y), t[:n], f, fill, 1., shadow, anchor); return
    if mode == 'up':
        draw_text(img, (x, y + int(40 * (1 - ease(p)))), t, f, fill, ease(p), shadow, anchor); return
    draw_text(img, (x, y), t, f, fill, ease(p), shadow, anchor)

def chip(img, x, y, big, small, L, p, maxw=900):
    """特徵字卡：圓角白卡，彈出"""
    if p <= 0: return
    d0 = ImageDraw.Draw(img)
    fb = fit(d0, big, maxw - 80, 60, 34, 'Black'); fs = F(34, 'Medium')
    w = int(max(text_w(d0, big, fb), text_w(d0, small, fs) if small else 0) + 80); h = 120 + (52 if small else 0)
    card = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, fill=L['chip'] + (238,))
    d.rounded_rectangle([0, 0, 14, h - 1], radius=7, fill=L['hi'] + (255,))
    d.text((44, 26), big, font=fb, fill=L['chipink'])
    if small: d.text((46, 26 + fb.size + 14), small, font=fs, fill=mix(L['chipink'], L['chip'], .45))
    s = back(p); cw, ch = max(1, int(w * s)), max(1, int(h * s))
    card = card.resize((cw, ch), Image.BILINEAR)
    if p < .4: card.putalpha(card.getchannel('A').point(lambda a: int(a * p / .4)))
    img.alpha_composite(card, (int(x + (w - cw) / 2), int(y + (h - ch) / 2)))
    return h

def tag(img, x, y, t, L, p):
    if p <= 0: return
    d0 = ImageDraw.Draw(img); f = F(40, 'Black'); w = int(text_w(d0, t, f) + 56)
    lay = Image.new('RGBA', (w, 72), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle([0, 0, w - 1, 71], radius=36, fill=L['tag'] + (255,)); d.text((28, 9), t, font=f, fill=(255, 255, 255))
    vis = int(w * ease(p));
    if vis > 0: img.alpha_composite(lay.crop((0, 0, vis, 72)), (x, y))

def progress(img, t, total, L):
    d = ImageDraw.Draw(img); y = 58; x0, x1 = 60, W - 60
    d.rounded_rectangle([x0, y, x1, y + 8], radius=4, fill=(255, 255, 255, 90) if L['name'] == 'night' else (0, 0, 0, 40))
    d.rounded_rectangle([x0, y, x0 + max(8, int((x1 - x0) * t / total)), y + 8], radius=4, fill=(255, 255, 255, 230) if L['name'] == 'night' else L['ink'] + (200,))

def brand(img, col, a=1.):
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ic = ICON.resize((44, 44)); t = '汪喵回家'; f = F(30, 'Bold')
    tw = 44 + 14 + text_w(d, t, f); x = int(W - 60 - tw); y = 92
    lay.paste(ic, (x, y), ic); d.text((x + 58, y + 3), t, font=f, fill=col + (int(235 * a),))
    img.alpha_composite(lay)

# ---------- 台灣地圖
MAP = None
def tw_map():
    global MAP
    if MAP is None:
        MAP = json.load(open(os.path.join(HERE, 'tw_map.json'), encoding='utf-8'))
        for c in MAP['counties']: c['n'] = c['n'].replace('台', '臺')
        for t in MAP['towns']: t['c'] = t['c'].replace('台', '臺')
    return MAP

def bbox(polys):
    xs = [p[0] for ring in polys for p in ring]; ys = [p[1] for ring in polys for p in ring]
    return min(xs), min(ys), max(xs), max(ys)

def centroid(polys):
    ring = max(polys, key=len); xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)

class TaiwanMap:
    def __init__(self, city, dist, lat, lng, L):
        M = tw_map(); self.L = L
        city = (city or '').replace('台', '臺'); dist = dist or ''
        self.county = next((c for c in M['counties'] if c['n'] == city), None)
        self.town = next((t for t in M['towns'] if t['c'] == city and t['n'] == dist), None)
        self.others = M['counties']
        self.towns_in = [t for t in M['towns'] if t['c'] == city]
        if lat and lng and 21 < float(lat) < 27 and 118 < float(lng) < 123: self.pt = (float(lng), float(lat))
        elif self.town: self.pt = centroid(self.town['p'])
        elif self.county: self.pt = centroid(self.county['p'])
        else: self.pt = (120.97, 23.7)
        # 鏡頭：全島 → 縣市 → 鄉鎮
        outlying = city in ('金門縣', '連江縣', '澎湖縣')
        self.v0 = (118.2 if outlying else 119.9, 21.85, 122.1, 25.35) if not outlying else (118.1, 21.85, 122.1, 26.4)
        self.v1 = bbox(self.county['p']) if self.county else self.v0
        self.v2 = bbox(self.town['p']) if self.town else self.v1
        hw, hh = (self.v2[2] - self.v2[0]) / 2, (self.v2[3] - self.v2[1]) / 2   # 鄉鎮那一格以走失點為中心
        self.v2 = (self.pt[0] - hw, self.pt[1] - hh, self.pt[0] + hw, self.pt[1] + hh)
        self.town_m = max(hw * 2 * 111320 * math.cos(math.radians(self.pt[1])) * 1.8, 4000)   # 鄉鎮畫面寬幾公尺
    def cam(self, v, pad=1.35, cy=.47):
        x0, y0, x1, y1 = v; cx, cyy = (x0 + x1) / 2, (y0 + y1) / 2
        k = math.cos(math.radians(cyy))
        sw = (x1 - x0) * k * pad; sh = (y1 - y0) * pad
        scale = min(W * .86 / max(sw, 1e-4), H * .52 / max(sh, 1e-4))   # 每「度」幾像素
        return cx, cyy, scale, k, cy
    def render(self, t, ss=2):
        """t：0~1 鏡頭進度。前 45% 全島→縣市，後面縣市→鄉鎮"""
        L = self.L; a = self.cam(self.v0); b = self.cam(self.v1); c = self.cam(self.v2, 1.8)
        if t < .45: u = ease2(t / .45); p, q = a, b
        else: u = ease2((t - .45) / .55); p, q = b, c
        # 用對數內插縮放才不會一下子衝太快
        cx = lerp(p[0], q[0], u); cyy = lerp(p[1], q[1], u); sc = math.exp(lerp(math.log(p[2]), math.log(q[2]), u)); k = math.cos(math.radians(cyy))
        S = ss; img = Image.new('RGB', (W * S, H * S), L['sea']); d = ImageDraw.Draw(img)
        oy = H * .47
        def P(lon, lat): return ((W / 2 + (lon - cx) * k * sc) * S, (oy - (lat - cyy) * sc) * S)
        def poly(ring, fill, outline=None, width=1):
            pts = [P(x, y) for x, y in ring]
            d.polygon(pts, fill=fill, outline=outline)
            if outline and width > 1: d.line(pts + [pts[0]], fill=outline, width=width * S, joint='curve')
        for co in self.others:
            hit = self.county is co
            for ring in co['p']: poly(ring, L['land2'] if hit else L['land'], L['edge'], 2 if hit else 1)
        if sc > 900:   # 拉近到縣市才畫鄉鎮界線
            al = clamp((sc - 900) / 1200)
            ec = mix(L['land2'], L['edge'], al)
            for tw in self.towns_in:
                for ring in tw['p']: d.line([P(x, y) for x, y in ring] + [P(*ring[0])], fill=ec, width=S)
        if self.town and t > .5:
            al = ease((t - .5) / .25)
            for ring in self.town['p']: poly(ring, mix(L['land2'], L['hi'], .55 * al), mix(L['edge'], L['hi'], al), 3)
        img = img.resize((W, H), Image.LANCZOS).convert('RGBA')
        return img, P(*self.pt)[0] / S, P(*self.pt)[1] / S

# ---------- 街道地圖（OpenStreetMap 圖磚，經汪喵回家自己的轉接，Cloudflare 會快取；拿不到就跳過這段）
TILE_URL = os.environ.get('REEL_TILE_URL', 'https://wangmiaotw.com/api/tile/{z}/{x}/{y}.png')
TILE_CACHE = os.environ.get('REEL_TILE_CACHE', '/tmp/reel_tiles')
def _tile(z, x, y):
    import urllib.request
    os.makedirs(TILE_CACHE, exist_ok=True); fp = f'{TILE_CACHE}/{z}_{x}_{y}.png'
    if not os.path.exists(fp):
        req = urllib.request.Request(TILE_URL.format(z=z, x=x, y=y), headers={'User-Agent': 'WangMiaoHome-Reel/1.0 (https://wangmiaotw.com)', 'Referer': 'https://wangmiaotw.com/'})
        with urllib.request.urlopen(req, timeout=20) as r: data = r.read()
        open(fp + '.tmp', 'wb').write(data); os.replace(fp + '.tmp', fp)
    return Image.open(fp).convert('RGB')
def _wpx(lng, lat, z):   # 經緯度 → 世界像素座標
    n = 256 * 2 ** z; x = (lng + 180) / 360 * n; r = math.radians(lat)
    return x, (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n
class StreetMap:
    """在走失點周圍拼兩層圖磚：z14（看整個區）、z16（看得到街名）。每格只做裁切縮放，很快。"""
    def __init__(self, lng, lat, L):
        self.lng, self.lat, self.L = lng, lat, L; self.layers = []
        for z, (cw, ch) in ((14, (1400, 2300)), (16, (1300, 2200))):
            cx, cy = _wpx(lng, lat, z); x0, y0 = int(cx - cw / 2), int(cy - ch / 2)
            tx0, ty0, tx1, ty1 = x0 // 256, y0 // 256, (x0 + cw) // 256, (y0 + ch) // 256
            can = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
            for tx in range(tx0, tx1 + 1):
                for ty in range(ty0, ty1 + 1): can.paste(_tile(z, tx, ty), ((tx - tx0) * 256, (ty - ty0) * 256))
            self.layers.append((z, self.tint(can), cx - tx0 * 256, cy - ty0 * 256))
        self.mpp16 = 156543.03 * math.cos(math.radians(lat)) / 2 ** 16   # z16 每像素幾公尺
    def tint(self, im):
        """把 OSM 的彩色底圖轉成跟這支影片同一套顏色（雙色調），街道、街名都留著"""
        L = self.L; g = ImageOps.grayscale(im); g = ImageOps.autocontrast(g, cutoff=1)
        if L['name'] == 'night':
            return ImageOps.colorize(ImageOps.invert(g), black=L['sea'], mid=L['land'], white=(214, 222, 232), midpoint=110)
        g = ImageOps.autocontrast(g, cutoff=2)
        return ImageOps.colorize(g, black=mix(L['ink'], L['land2'], .5), mid=mix(L['land2'], L['edge'], .25), white=L['land'], midpoint=170)
    def render(self, view_m):
        """view_m：畫面寬度幾公尺（走失點固定在畫面 (W/2, H*.47)）"""
        z16w = view_m / self.mpp16   # 換成 z16 像素
        out = None
        a16 = clamp((2600 - view_m) / 1000)   # 畫面寬度 2.6 公里以內慢慢換成看得到街名的 z16
        for z, can, cx, cy in self.layers:
            if z == 16 and a16 <= 0: continue
            s = z16w / 2 ** (16 - z) / W
            box = [cx - W / 2 * s, cy - H * .47 * s, cx + W / 2 * s, cy + H * .53 * s]
            if box[0] < 0 or box[1] < 0 or box[2] > can.width or box[3] > can.height:   # 超出拼好的範圍：縮回去（不會發生在正常鏡頭內）
                k = min(cx / (W / 2 * s), cy / (H * .47 * s), (can.width - cx) / (W / 2 * s), (can.height - cy) / (H * .53 * s), 1)
                box = [cx - W / 2 * s * k, cy - H * .47 * s * k, cx + W / 2 * s * k, cy + H * .53 * s * k]
            fr = can.resize((W, H), Image.LANCZOS if s < 1 else Image.BILINEAR, box=tuple(box))
            if z == 14: out = fr
            else: out = Image.blend(out, fr, a16) if a16 < 1 else fr
        return out.convert('RGBA')

def panel(img, L, top=430, bot=460):
    """地圖上下加一層漸層底色，標題和地名才不會被街道干擾"""
    k = ('panel', L['name'], top, bot)
    if k not in _SH:
        m = Image.new('L', (1, H))
        for y in range(H):
            a = 0
            if y < top: a = 1 if y < top * .55 else 1 - (y - top * .55) / (top * .45)
            if y > H - bot: a = max(a, 1 if y > H - bot * .6 else (y - (H - bot)) / (bot * .4))
            m.putpixel((0, y), int(235 * clamp(a)))
        _SH[k] = m.resize((W, H))
    img.paste(Image.new('RGBA', (W, H), (L['sea'] if L['name'] == 'night' else L['bg']) + (255,)), (0, 0), _SH[k])

def pin(img, x, y, L, p, pulse):
    """走失點：掉下來＋一圈一圈擴散"""
    if p <= 0: return
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(3):
        q = (pulse + i / 3) % 1
        r = 20 + 150 * q; a = int(150 * (1 - q) * clamp(p * 2))
        d.ellipse([x - r, y - r, x + r, y + r], outline=L['pin'] + (a,), width=6)
    dy = -220 * (1 - ease(p)); yy = y + dy
    d.ellipse([x - 16, y - 7, x + 16, y + 7], fill=(0, 0, 0, int(70 * p)))
    d.ellipse([x - 34, yy - 104, x + 34, yy - 36], fill=L['pin'] + (255,))
    d.polygon([(x - 28, yy - 58), (x + 28, yy - 58), (x, yy - 2)], fill=L['pin'] + (255,))
    d.ellipse([x - 13, yy - 83, x + 13, yy - 57], fill=(255, 255, 255, 255))
    img.alpha_composite(lay)

# ---------- 文字資料
def days_lost(iso):
    t = datetime.fromisoformat(iso.replace('Z', '+00:00')); n = (datetime.now(timezone.utc) - t).days
    return n + 1 if n >= 1 else 0

def build(c, photos, out, look=None, seed=None):
    rnd = random.Random(seed if seed is not None else (c.get('id') or None))
    L = LOOKS[look] if look is not None else rnd.choice(LOOKS)
    f = A.facts(c)
    if c.get('notes'): f['notes'] = [tuple(x) for x in c['notes']][:3]
    else:   # 特徵照標點分成好讀的字卡，不要硬切在第 9 個字
        notes = [x for x in f['notes'] if x[1] not in ('特徵',) and not (len(x[0]) == 9 and x[1] and x[0] + x[1] in A.scrub(c.get('features') or c.get('collar_desc') or ''))]
        feat = A.scrub(c.get('features') or '') + ('，' + A.scrub(c.get('collar_desc') or '') if c.get('features') and c.get('collar_desc') else '')
        parts = [x.strip() for x in re.split(r'[，、,；;。\n]+', feat) if x.strip()]
        for x in parts:
            if len(notes) >= 3: break
            notes.append((x[:14], x[14:30]) if len(x) > 14 else (x, ''))
        f['notes'] = notes[:3]
    n = f['name']; area = f['area']; place = f['place']
    dl = days_lost(c['lost_at'])
    shots = []
    moves = ['in', 'out', 'left', 'right']; rnd.shuffle(moves)
    for i in range(3): shots.append(Shot(photos[i % len(photos)], moves[i]))
    tmode = rnd.choice(['up', 'fade', 'type'])
    mp = TaiwanMap(c.get('lost_city'), c.get('lost_district'), c.get('lost_lat'), c.get('lost_lng'), L)
    st = None
    if os.environ.get('REEL_NO_STREET') != '1':
        try: st = StreetMap(mp.pt[0], mp.pt[1], L)
        except Exception as e: print('街道地圖拿不到，這支只用縣市地圖：', str(e)[:120], file=sys.stderr)

    # 場景：(名稱, 秒數)；地圖可能在特徵前或後
    order = [('hook', 3.6), ('map', 6.4 if st else 4.6), ('look', 4.8), ('todo', 3.4), ('call', 4.4)]
    if rnd.random() < .5: order[1], order[2] = order[2], order[1]
    trans = rnd.choice(['fade', 'slide', 'zoom'])
    TR = .45
    starts = []; t0 = 0
    for k, dur in order: starts.append(t0); t0 += dur
    total = t0

    who = f['who']; when = f['when']
    hook_sub = f"{when}走失" + (f"・已經第 {dl} 天" if dl >= 2 else '')
    look_notes = f['notes'] or [(who[:10], '')]
    todo = rnd.choice([
        [('看到請不要追、不要大聲叫', '容易受驚，越追跑越遠'), ('先拍照，記下時間和地點', '往哪個方向走也很重要'), ('聯絡家人或到汪喵回家回報', '')],
        [('慢慢蹲下，不要追', '大聲叫反而會跑走'), ('拍照、記下在哪裡看到', '時間、方向都是線索'), ('馬上告訴家人', '電話或汪喵回家都可以')],
    ])

    def scene(k, t, dur):
        """回傳 RGBA 畫面；t 是這個場景裡的秒數"""
        p = t / dur
        if k == 'hook':
            img = darken(shots[0].at(clamp(t / (dur + 2))), .55, .82).convert('RGBA')
            tag(img, 60, 128, '走失協尋', L, (t + .3) / .5)
            draw_text(img, (60, 222), area + (' ' + place if place else ''), fit(ImageDraw.Draw(img), area + ' ' + place, 960, 46, 30, 'Bold'), (255, 255, 255), ease((t + .2) / .5))
            d = ImageDraw.Draw(img); fn = fit(d, f'找{n}', 960, 190, 90, 'Black')
            nb = fn.getbbox(f'找{n}')[3]; y0 = 1360
            anim_text(img, 60, y0, f'找{n}', fn, (255, 255, 255), (t + .25) / .6, 'up' if tmode == 'type' else tmode)
            anim_text(img, 64, y0 + nb + 34, who, fit(d, who, 950, 56, 32, 'Bold'), (255, 255, 255), (t - .35) / .5, tmode)
            anim_text(img, 64, y0 + nb + 120, hook_sub, fit(d, hook_sub, 950, 46, 28, 'Medium'), (255, 226, 190), (t - .7) / .5, tmode)
            return img
        if k == 'map':
            T1 = 3.0   # 全島 → 縣市 → 鄉鎮
            if t < T1 + .7 or not st:
                img, px, py = mp.render(clamp(t / (T1 if st else dur - 1.0)))
            if st and t > T1 - .3:
                u = ease2((t - (T1 - .3)) / (dur - 1.3 - (T1 - .3)))
                view = math.exp(lerp(math.log(min(mp.town_m, 9000)), math.log(850), u))
                sm = st.render(view); a = ease2((t - (T1 - .3)) / .8)
                img = sm if a >= 1 else Image.blend(img, sm, a)
                px, py = W / 2, H * .47
            if st: panel(img, L)
            pin(img, px, py, L, (t - (dur - 1.9)) / .55, (t * .7) % 1)
            d = ImageDraw.Draw(img)
            anim_text(img, 60, 150, '在這裡走失', F(84, 'Black'), L['ink'], (t - .15) / .5, tmode, shadow=False)
            lab = area; anim_text(img, 62, 262, lab, fit(d, lab, 950, 56, 30, 'Bold'), L['hi'], (t - .5) / .5, tmode, shadow=False)
            if place:
                lab2 = place + '附近'
                draw_text(img, (W // 2, 1640), lab2, fit(d, lab2, 960, 60, 32, 'Black'), L['ink'], ease((t - (dur - 1.4)) / .5), False, 'ma')
            draw_text(img, (W // 2, 1735), '住附近的朋友，出門多留意一下', F(40, 'Medium'), L['mut'], ease((t - (dur - 1.0)) / .5), False, 'ma')
            return img
        if k == 'look':
            img = darken(shots[1].at(p), .5, .6).convert('RGBA')
            draw_text(img, (60, 150), f'{n}的樣子', fit(ImageDraw.Draw(img), f'{n}的樣子', 960, 96, 50, 'Black'), (255, 255, 255), ease((t - .1) / .5))
            y = 1080 if len(look_notes) >= 3 else 1220
            for i, (big, small) in enumerate(look_notes):
                h = chip(img, 60, y, big, small, L, (t - .6 - i * .7) / .5) or (120 + (52 if small else 0))
                y += h + 26
            return img
        if k == 'todo':
            img = shots[2].at(p).filter(ImageFilter.GaussianBlur(26))
            img = Image.blend(img, Image.new('RGB', (W, H), L['bg']), .62).convert('RGBA')
            ink = L['ink'] if L['name'] != 'night' else (255, 255, 255)
            draw_text(img, (60, 160), f'看到{n}的話', fit(ImageDraw.Draw(img), f'看到{n}的話', 960, 96, 50, 'Black'), ink, ease((t - .05) / .45), False)
            for i, (a, b) in enumerate(todo):
                q = (t - .45 - i * .55) / .45; y = 520 + i * 330
                if q <= 0: continue
                lay = Image.new('RGBA', (W, 300), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
                dd.ellipse([60, 20, 160, 120], fill=L['hi'] + (255,))
                num = str(i + 1); dd.text((110, 70), num, font=NUM(58), fill=(255, 255, 255), anchor='mm')
                fa = fit(dd, a, 820, 58, 34, 'Black'); dd.text((196, 18), a, font=fa, fill=ink)
                if b: dd.text((198, 18 + fa.size + 18), b, font=F(38, 'Medium'), fill=L['mut'])
                off = int(60 * (1 - ease(q))); lay.putalpha(lay.getchannel('A').point(lambda v: int(v * ease(q))))
                img.alpha_composite(lay, (off, y))
            return img
        # call：聯絡
        img = darken(shots[0].at(1 - p * .6), .35, .9).convert('RGBA'); d = ImageDraw.Draw(img)
        draw_text(img, (60, 150), f'請幫{n}回家', fit(d, f'請幫{n}回家', 960, 100, 50, 'Black'), (255, 255, 255), ease((t - .05) / .45))
        y = 1170
        tq = (t - .35) / .5
        if tq > 0:
            box = Image.new('RGBA', (960, 330), (0, 0, 0, 0)); bd = ImageDraw.Draw(box)
            bd.rounded_rectangle([0, 0, 959, 329], radius=36, fill=L['chip'] + (245,))
            call = f"看到請打給 {f['call']}" if f['phone'] else f"看到請聯絡 {f['call']}"
            bd.text((50, 40), call, font=fit(bd, call, 860, 50, 30, 'Black'), fill=L['tag'])
            if f['phone']: bd.text((50, 130), f['phone'], font=NUM(106) if len(f['phone']) <= 12 else NUM(80), fill=L['chipink'])
            else: bd.text((50, 150), '請到汪喵回家留下線索', font=F(66, 'Black'), fill=L['chipink'])
            s = back(tq); bw, bh = int(960 * (.9 + .1 * s)), int(330 * (.9 + .1 * s))
            box = box.resize((bw, bh), Image.BILINEAR); box.putalpha(box.getchannel('A').point(lambda v: int(v * ease(tq))))
            img.alpha_composite(box, (int(60 + (960 - bw) / 2), int(y + (330 - bh) / 2)))
        draw_text(img, (W // 2, 1560), '也可以到汪喵回家的協尋頁留下線索', F(40, 'Bold'), (255, 255, 255), ease((t - 1.0) / .5), True, 'ma')
        draw_text(img, (W // 2, 1625), '汪喵回家只是幫忙集中力量的網站，線索會直接交給家人', F(32, 'Medium'), (225, 225, 225), ease((t - 1.3) / .5), True, 'ma')
        draw_text(img, (W // 2, 1700), 'App Store 搜尋「汪喵回家」', F(46, 'Black'), (255, 226, 190), ease((t - 1.6) / .5), True, 'ma')
        return img

    def frame(T):
        idx = max(i for i, s in enumerate(starts) if s <= T + 1e-9)
        k, dur = order[idx]; t = T - starts[idx]
        img = scene(k, t, dur)
        # 轉場：場景最後 TR 秒和下一個場景開頭混在一起
        if idx + 1 < len(order) and t > dur - TR:
            nk, nd = order[idx + 1]; u = ease2((t - (dur - TR)) / TR)
            nxt = scene(nk, 0.0001 + (t - (dur - TR)), nd)
            if trans == 'fade': img = Image.blend(img, nxt, u)
            elif trans == 'slide':
                off = int(W * u); can = Image.new('RGBA', (W, H)); can.paste(img, (-off, 0)); can.paste(nxt, (W - off, 0)); img = can
            else:
                z = 1 + .08 * u; zi = img.resize((int(W * z), int(H * z)), Image.BILINEAR).crop((int(W * (z - 1) / 2), int(H * (z - 1) / 2), int(W * (z - 1) / 2) + W, int(H * (z - 1) / 2) + H))
                img = Image.blend(zi, nxt, u)
        # 片尾淡回第一個畫面，重播時接得起來
        if T > total - .35: img = Image.blend(img, scene('hook', 0.0001, order[0][1]), ease2((T - (total - .35)) / .35))
        progress(img, T, total, L if k in ('map', 'todo') else LOOKS[0])
        brand(img, (255, 255, 255) if k not in ('map', 'todo') or L['name'] == 'night' else L['ink'])
        return img.convert('RGB')

    return f, L, frame, total, dict(look=L['name'], order=[k for k, _ in order], trans=trans, text=tmode)

def render(frame, total, out, music):
    n = int(round(total * FPS)); tmp = f'{out}/v.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError('ffmpeg 編碼失敗')
    os.replace(tmp, f'{out}/v.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{out}/v.mp4', '-i', music, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', f'volume=0.75,afade=t=in:d=0.6,afade=t=out:st={total - 1.2:.2f}:d=1.2', '-c:a', 'aac', '-b:a', '128k', '-shortest',
                    '-movflags', '+faststart', f'{out}/reel.tmp.mp4'], check=True)
    os.replace(f'{out}/reel.tmp.mp4', f'{out}/reel.mp4')

def main():
    args = sys.argv[1:]; c = json.load(open(args[0], encoding='utf-8')); out = args[1]; os.makedirs(out, exist_ok=True)
    look = int(args[args.index('--look') + 1]) if '--look' in args else None
    seed = int(args[args.index('--seed') + 1]) if '--seed' in args else None
    photos = [ImageOps.exif_transpose(Image.open(p)) for p in c['photos_local'][:3]]
    f, L, frame, total, meta = build(c, photos, out, look, seed)
    if '--stills' in args:   # 只輸出幾格檢查畫面
        for s in [1.8, 5.5, 7.6, 10.5, 14.0, 17.5, 19.6]:
            if s < total: frame(s).save(f'{out}/still_{s:04.1f}.jpg', quality=88)
        print(json.dumps(meta, ensure_ascii=False)); return
    rnd = random.Random(seed if seed is not None else (c.get('id') or None))
    mus = sorted(os.listdir(os.path.join(HERE, 'music'))); music = os.path.join(HERE, 'music', rnd.choice(mus))
    P = rnd.choice(A.PALETTES); A.poster(c, photos, out, P, rnd.choice(['polaroid', 'rounded']), f)
    render(frame, total, out, music)
    meta['music'] = os.path.basename(music); print(json.dumps(dict(ok=True, **meta), ensure_ascii=False))

if __name__ == '__main__':
    main()
