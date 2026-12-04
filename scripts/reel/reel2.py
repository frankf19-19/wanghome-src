# 汪喵回家 — 協尋 Reel 第二代（9:16，約 20 秒，逐格動畫）
# 用法：python3 reel2.py case.json outdir [--look N] [--seed N]
#   case.json 欄位同 auto_reel.py（name, species, sex, age_text, breed, colour, features, collar_desc, has_chip,
#   lost_at, lost_city, lost_district, lost_place, lost_lat, lost_lng, contact_name, contact_phone, id, photos_local）
#   另外可選 reel_notes：[[大字, 小字], ...] 手動指定特徵卡（人工發文時用）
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageEnhance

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
        im = ImageOps.autocontrast(im, cutoff=.6, preserve_tone=True) if hasattr(ImageOps, 'autocontrast') else im
        big_w, big_h = int(w * 1.18), int(h * 1.18)
        ar = im.width / im.height
        need = max(big_w / im.width, big_h / im.height)   # 直接滿版要放大幾倍
        if ar > 0.75 or need > 1.7:   # 橫的照片、或照片太小：完整放中間，後面用模糊延伸，不硬放大到糊掉   # 橫的或方的照片：直接裁會切掉太多，用模糊延伸當底，原圖完整放中間偏上
            base = cover(im, big_w, big_h).filter(ImageFilter.GaussianBlur(40))
            base = Image.blend(base, Image.new('RGB', base.size, (0, 0, 0)), .35)
            fw = big_w; fh = int(fw / ar)
            if fh > big_h * .78: fh = int(big_h * .78); fw = int(fh * ar)
            ph = im.resize((fw, fh), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
            base.paste(ph, ((big_w - fw) // 2, int(big_h * .40 - fh / 2)))
        else:
            base = cover(im, big_w, big_h, .5, .38).filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=2))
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

def chip(img, x, y, big, small, L, p, maxw=900, dark=False):
    """特徵字卡：圓角白卡（或深色玻璃卡），彈出"""
    if p <= 0: return
    d0 = ImageDraw.Draw(img)
    fb = fit(d0, big, maxw - 80, 60, 34, 'Black'); fs = F(34, 'Medium')
    w = int(max(text_w(d0, big, fb), text_w(d0, small, fs) if small else 0) + 80); h = 120 + (52 if small else 0)
    card = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    if dark:
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, fill=(14, 16, 22, 205), outline=L['hi'] + (255,), width=3)
        ink, sub = (255, 255, 255), (200, 206, 214)
    else:
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, fill=L['chip'] + (238,))
        d.rounded_rectangle([0, 0, 14, h - 1], radius=7, fill=L['hi'] + (255,))
        ink, sub = L['chipink'], mix(L['chipink'], L['chip'], .45)
    d.text((44, 26), big, font=fb, fill=ink)
    if small: d.text((46, 26 + fb.size + 14), small, font=fs, fill=sub)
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

# ---------- 街道地圖（自己畫的向量地圖：OpenFreeMap／OpenStreetMap 資料，路、河、公園、建築、路名都用我們的字型畫，放大也清楚）
VT_JSON = os.environ.get('REEL_VT_JSON', 'https://tiles.openfreemap.org/planet')
TILE_CACHE = os.environ.get('REEL_TILE_CACHE', '/tmp/reel_tiles')
def _get(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'WangMiaoHome-Reel/1.0 (https://wangmiaotw.com)'})
    with urllib.request.urlopen(req, timeout=25) as r: return r.read()
_VT_URL = None
def _vtile(x, y, z=14):
    global _VT_URL
    import mapbox_vector_tile
    os.makedirs(TILE_CACHE, exist_ok=True); fp = f'{TILE_CACHE}/v{z}_{x}_{y}.pbf'
    if not os.path.exists(fp):
        if _VT_URL is None: _VT_URL = json.loads(_get(VT_JSON))['tiles'][0]
        data = _get(_VT_URL.replace('{z}', str(z)).replace('{x}', str(x)).replace('{y}', str(y)))
        open(fp + '.tmp', 'wb').write(data); os.replace(fp + '.tmp', fp)
    return mapbox_vector_tile.decode(open(fp, 'rb').read(), default_options={'y_coord_down': True})
def _wpx(lng, lat, z):   # 經緯度 → 世界像素座標（256 像素一格）
    n = 256 * 2 ** z; x = (lng + 180) / 360 * n; r = math.radians(lat)
    return x, (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n

MAPC = {   # 每種氣氛的地圖顏色：底、水、綠地、建築、小路、大路、路邊線、字、字的外框
    'night': dict(land=(30, 38, 52), water=(26, 62, 96), green=(34, 62, 52), bld=(44, 54, 68), minor=(84, 98, 118), major=(236, 174, 92), case=(16, 22, 32), rail=(90, 100, 112), lab=(232, 238, 244), halo=(22, 29, 40), poi=(240, 150, 80)),
    'paper': dict(land=(247, 243, 235), water=(158, 204, 230), green=(200, 228, 186), bld=(232, 226, 214), minor=(255, 255, 255), major=(255, 210, 128), case=(196, 184, 166), rail=(170, 156, 136), lab=(56, 48, 40), halo=(255, 252, 246), poi=(206, 92, 60)),
    'mist':  dict(land=(242, 244, 246), water=(150, 200, 236), green=(196, 230, 196), bld=(226, 230, 236), minor=(255, 255, 255), major=(255, 220, 140), case=(184, 194, 206), rail=(150, 164, 174), lab=(30, 44, 58), halo=(255, 255, 255), poi=(52, 120, 200)),
}
ROAD_W = {'motorway': 26, 'trunk': 22, 'primary': 19, 'secondary': 16, 'tertiary': 13.5, 'minor': 10, 'service': 5.5, 'track': 3.5, 'path': 2.5}
MAJOR = {'motorway', 'trunk', 'primary', 'secondary'}
# 地標：圖示用一個字放在圓圈裡（校、廟、醫…），一眼看得懂；顏色固定，深淺配色都清楚
POI_ICON = {'school': ('校', (52, 110, 190)), 'college': ('校', (52, 110, 190)), 'university': ('校', (52, 110, 190)), 'kindergarten': ('幼', (52, 110, 190)),
            'place_of_worship': ('廟', (186, 72, 52)), 'hospital': ('醫', (214, 60, 70)), 'clinic': ('醫', (214, 60, 70)), 'doctors': ('醫', (214, 60, 70)),
            'pharmacy': ('藥', (214, 60, 70)), 'police': ('警', (40, 70, 130)), 'fire_station': ('消', (200, 60, 40)), 'town_hall': ('公', (90, 90, 120)),
            'library': ('書', (120, 90, 60)), 'park': ('園', (70, 140, 80)), 'railway': ('站', (90, 90, 160)), 'fuel': ('油', (110, 110, 110)),
            'post': ('郵', (40, 120, 70)), 'stadium': ('場', (70, 140, 80)), 'grocery': ('商', (230, 130, 40)), 'shop': ('商', (230, 130, 40))}
SHOP_OK = {'convenience', 'supermarket'}

# 地標圖片：用彩色圖示（便利商店、廟、學校…），在地圖上和下方「附近」都看得到
POI_EMOJI = {'school': '🏫', 'college': '🏫', 'university': '🏫', 'kindergarten': '🏫', 'place_of_worship': '🛕', 'hospital': '🏥', 'clinic': '🏥', 'doctors': '🏥',
             'pharmacy': '💊', 'police': '👮', 'fire_station': '🚒', 'town_hall': '🏛', 'library': '📚', 'park': '🌳', 'railway': '🚉', 'fuel': '⛽',
             'post': '📮', 'stadium': '🏟', 'grocery': '🏪', 'shop': '🏪'}
_EMO = {}
def emoji_img(ch, size):
    """彩色 emoji 圖（Noto Color Emoji 只有 109 的點陣，畫好再縮）；沒有字型時回傳 None"""
    k = (ch, size)
    if k in _EMO: return _EMO[k]
    im = None
    for fp in ('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', '/usr/share/fonts/noto/NotoColorEmoji.ttf'):
        try:
            f = ImageFont.truetype(fp, 109); t = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
            ImageDraw.Draw(t).text((80, 80), ch, font=f, embedded_color=True, anchor='mm')
            bb = t.getbbox()
            if bb: im = t.crop(bb).resize((size, size), Image.LANCZOS)
            break
        except Exception: continue
    _EMO[k] = im; return im
def poi_emoji(c, n):
    if c == 'place_of_worship' and any(w in n for w in ('教會', '教堂', '基督', '天主', '聚會')): return '⛪'
    if c in ('grocery', 'shop') and any(w in n for w in ('全聯', '家樂福', '超市', '超級市場')): return '🛒'
    return POI_EMOJI.get(c)

class StreetMap:
    """以走失點為中心，先畫三張不同比例的大圖（遠、中、近），每格只做裁切縮小，所以又快又清楚"""
    def __init__(self, lng, lat, L, start_m=7000):
        self.L = L; self.C = MAPC[L['name']]; self.lat = lat; self.nearby = []
        self.mpp14 = 156543.03 * math.cos(math.radians(lat)) / 2 ** 14   # z14 每像素幾公尺
        self.cx14, self.cy14 = _wpx(lng, lat, 14)
        # 需要的圖磚（z14 一格約 2.2 公里）
        half_w = start_m / 2 / self.mpp14; half_h = half_w * H / W * 1.08
        tx0, tx1 = int((self.cx14 - half_w) // 256), int((self.cx14 + half_w) // 256)
        ty0, ty1 = int((self.cy14 - half_h) // 256), int((self.cy14 + half_h) // 256)
        self.feats = {}
        for tx in range(tx0, tx1 + 1):
            for ty in range(ty0, ty1 + 1):
                for lname, lay in _vtile(tx, ty).items():
                    ext = lay.get('extent', 4096)
                    for f in lay['features']:
                        self.feats.setdefault(lname, []).append((tx, ty, ext, f))
        # 三張圖：寬度（公尺）、每像素幾公尺、字多大、畫不畫建築和小地名
        specs = [(start_m, start_m / 1500, 62, False), (start_m * .5, start_m * .5 / 2300, 58, False), (2100, 2100 / 3700, 60, True)]
        self.layers = [(w, mpp, self.draw(w, mpp, fs, det)) for w, mpp, fs, det in specs]

    def pts(self, tx, ty, ext, coords, ox, oy, k):
        return [((tx * 256 + x / ext * 256 - ox) * k, (ty * 256 + y / ext * 256 - oy) * k) for x, y in coords]

    def draw(self, wm, mpp, fs, detail):
        C = self.C; Wp = int(wm / mpp); Hp = int(Wp * H / W * 1.06)
        img = Image.new('RGB', (Wp, Hp), C['land']); d = ImageDraw.Draw(img)
        k = self.mpp14 / mpp   # z14 像素 → 這張圖的像素
        ox = self.cx14 - Wp / 2 / k; oy = self.cy14 - Hp * .47 / k
        def geoms(f):
            g = f['geometry']; t = g['type']; c = g['coordinates']
            if t in ('Polygon',): return 'poly', [c]
            if t == 'MultiPolygon': return 'poly', c
            if t == 'LineString': return 'line', [c]
            if t == 'MultiLineString': return 'line', c
            if t == 'Point': return 'pt', [[c]]
            if t == 'MultiPoint': return 'pt', [[p] for p in c]
            return None, []
        def polys(layer, col, cond=lambda p: True):
            for tx, ty, ext, f in self.feats.get(layer, []):
                if not cond(f['properties']): continue
                kind, gs = geoms(f)
                if kind != 'poly': continue
                for poly in gs:
                    if len(poly[0]) > 2: d.polygon(self.pts(tx, ty, ext, poly[0], ox, oy, k), fill=col)
                    for hole in poly[1:]:
                        if len(hole) > 2: d.polygon(self.pts(tx, ty, ext, hole, ox, oy, k), fill=C['land'])
        green = {'park', 'grass', 'wood', 'forest', 'meadow', 'garden', 'cemetery', 'farmland', 'scrub', 'recreation_ground', 'pitch', 'golf_course'}
        polys('landcover', C['green'], lambda p: p.get('class') in green or p.get('subclass') in green)
        polys('landuse', C['green'], lambda p: p.get('class') in green)
        polys('park', C['green'])
        polys('water', C['water'])
        def edges(layer, col, w):   # 水岸、綠地外圍描一條細線，比較有層次
            for tx, ty, ext, f in self.feats.get(layer, []):
                kind, gs = geoms(f)
                if kind == 'poly':
                    for poly in gs:
                        q = self.pts(tx, ty, ext, poly[0], ox, oy, k)
                        if len(q) > 2: d.line(q + [q[0]], fill=col, width=w)
        edges('water', mix(C['water'], C['case'], .45), max(1, int(2.2 / mpp)))
        edges('park', mix(C['green'], C['case'], .35), max(1, int(1.5 / mpp)))
        px = lambda m: max(1, int(m / mpp))
        for tx, ty, ext, f in self.feats.get('waterway', []):
            kind, gs = geoms(f)
            if kind != 'line': continue
            if f['properties'].get('class') not in ('river', 'canal'): continue   # 小水溝不畫，畫面才乾淨
            w = px(14 if f['properties'].get('class') == 'river' else 8)
            for ln in gs: d.line(self.pts(tx, ty, ext, ln, ox, oy, k), fill=C['water'], width=w, joint='curve')
        roads = [(tx, ty, ext, f) for tx, ty, ext, f in self.feats.get('transportation', []) if geoms(f)[0] == 'line']
        def rclass(p): return p.get('class', 'minor')
        order = ['path', 'track', 'service', 'minor', 'tertiary', 'secondary', 'primary', 'trunk', 'motorway']
        roads.sort(key=lambda r: order.index(rclass(r[3]['properties'])) if rclass(r[3]['properties']) in order else 0)
        for casing in (True, False):
            for tx, ty, ext, f in roads:
                p = f['properties']; c = rclass(p)
                if c in ('rail', 'transit', 'path', 'track', 'service', 'bridleway', 'cycleway', 'ferry', 'aerialway'): continue   # 簡潔：只畫一般道路
                w = px(ROAD_W.get(c, 8) * (1 if c in MAJOR or c == 'tertiary' else .8))
                if w < 2 and not casing: w = 2
                col = C['major'] if c in MAJOR else C['minor']
                for ln in geoms(f)[1]:
                    q = self.pts(tx, ty, ext, ln, ox, oy, k)
                    ww = w + max(2, w // 4) if casing else w; cc = C['case'] if casing else col
                    d.line(q, fill=cc, width=ww, joint='curve')
                    if ww >= 5:   # 路的兩頭畫圓，接起來比較順
                        for x, y in (q[0], q[-1]): d.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=cc)
        # ---- 字：只在最細的那張圖標，而且只標「找狗用得到」的少數幾個：最近的 3 條路名、最近的 4 個地標、1 個地名
        if not detail: return img
        Hf = 760 / mpp * H / W; Wf = 760 / mpp; sc = Hf / H        # 最後停住的畫面（在這張圖上的大小）
        fb = (Wp / 2 - Wf / 2 + 30 * sc, Hp * .47 - Hf * .47 + 440 * sc, Wp / 2 + Wf / 2 - 30 * sc, Hp * .47 + Hf * .53 - 620 * sc)
        boxes = [(Wp / 2 - 70 * sc, Hp * .47 - 300 * sc, Wp / 2 + 270 * sc, Hp * .47 + 50 * sc)]   # 走失點標記和「走失地點」小牌的位置留空
        boxes.append((0, Hp * .47 - Hf * .47 + 1010 * sc, Wp, Hp * .47 - Hf * .47 + 1270 * sc))   # 下方地名和「附近」小標籤那一條也留空，地圖上的字不要疊在後面
        def free(b):
            if b[0] < fb[0] or b[1] < fb[1] or b[2] > fb[2] or b[3] > fb[3]: return False
            return not any(b[0] < o[2] and b[2] > o[0] and b[1] < o[3] and b[3] > o[1] for o in boxes)
        def name(p): return (p.get('name:zh-Hant') or p.get('name:zh') or p.get('name') or '').strip()
        cx0, cy0 = Wp / 2, Hp * .47
        def near(x, y): return math.hypot(x - cx0, y - cy0) * mpp
        sz = int(fs * .92); stroke = max(4, sz // 7)
        # 地標：最近的 4 個，同一個顏色的小圓圈＋一個字
        pois = []
        for tx, ty, ext, f in self.feats.get('poi', []):
            p = f['properties']; n = name(p); c = p.get('class')
            if not n or len(n) > 12 or c not in POI_ICON: continue
            if c in ('grocery', 'shop') and p.get('subclass') not in SHOP_OK: continue
            kind, gs = geoms(f)
            if kind != 'pt': continue
            x, y = self.pts(tx, ty, ext, gs[0], ox, oy, k)[0]; pois.append((near(x, y), n, c, x, y))
        pois.sort()
        self.nearby = list(dict.fromkeys(n for dd, n, c, x, y in pois if dd < 900))[:12]
        self.nearby_c = {n: c for dd, n, c, x, y in pois}
        shown, seen = 0, set()
        for dd, n, c, x, y in pois:
            if shown >= 4: break
            if n in seen: continue
            ch = POI_ICON[c][0]; r = sz * .66; f = F(sz, 'Bold'); tw = d.textlength(n, font=f)
            b = (x - r - 6, y - r - 6, x + r + 14 + tw + 8, y + r + 6)
            if not free(b): continue
            em = emoji_img(poi_emoji(c, n) or '', int(r * 1.5)) if poi_emoji(c, n) else None
            if em is not None:
                r = r * 1.18; b = (x - r - 6, y - r - 6, x + r + 14 + tw + 8, y + r + 6)
                d.ellipse([x - r - 5, y - r - 5, x + r + 5, y + r + 5], fill=C['poi'])
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
                img.paste(em, (int(x - em.width / 2), int(y - em.height / 2)), em)
            else:
                d.ellipse([x - r - 4, y - r - 4, x + r + 4, y + r + 4], fill=C['halo'])
                d.ellipse([x - r, y - r, x + r, y + r], fill=C['poi'])
                d.text((x, y + 1), ch, font=F(int(r * 1.15), 'Black'), fill=(255, 255, 255), anchor='mm')
            d.text((x + r + 14, y), n, font=f, fill=C['lab'], anchor='lm', stroke_width=stroke, stroke_fill=C['halo'])
            boxes.append(b); shown += 1; seen.add(n)
        # 路名：沿著路的方向，離走失點近的優先
        named = {}
        for tx, ty, ext, f in self.feats.get('transportation_name', []):
            p = f['properties']; n = name(p)
            if not n or len(n) > 10 or p.get('class') in ('path', 'track', 'service', 'cycleway', 'rail', 'transit') or '自行車' in n: continue
            for ln in geoms(f)[1]:
                q = self.pts(tx, ty, ext, ln, ox, oy, k); i = 0
                while i < len(q) - 1:
                    j = i + 1; a0 = math.atan2(q[j][1] - q[i][1], q[j][0] - q[i][0])
                    while j + 1 < len(q) and abs(math.atan2(q[j + 1][1] - q[j][1], q[j + 1][0] - q[j][0]) - a0) < .25: j += 1
                    (x1, y1), (x2, y2) = q[i], q[j]; seg = math.hypot(x2 - x1, y2 - y1)
                    if seg > d.textlength(n, font=F(sz, 'Bold')) + sz:
                        dd = near((x1 + x2) / 2, (y1 + y2) / 2)
                        if dd < named.get(n, (1e9,))[0]: named[n] = (dd, x1, y1, x2, y2)
                    i = j
        done = 0
        for n, (dd, x1, y1, x2, y2) in sorted(named.items(), key=lambda kv: kv[1][0]):
            if done >= 2: break
            f = F(sz, 'Bold'); tw = d.textlength(n, font=f); pad = sz * .4
            lay = Image.new('RGBA', (int(tw + pad * 2), int(sz * 1.3 + pad * 2)), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            ld.text((pad, pad), n, font=f, fill=C['lab'], stroke_width=stroke, stroke_fill=C['halo'])
            ang = -math.degrees(math.atan2(y2 - y1, x2 - x1)); ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
            lay = lay.rotate(ang, expand=True, resample=Image.BICUBIC)
            for tpos in (.5, .35, .65, .2, .8):   # 沿著路找一個放得下的位置
                mx, my = x1 + (x2 - x1) * tpos, y1 + (y2 - y1) * tpos
                ix, iy = lay.width * .18, lay.height * .18   # 斜的字外框比實際大，檢查時縮一點
                bx = (mx - lay.width / 2 + ix, my - lay.height / 2 + iy, mx + lay.width / 2 - ix, my + lay.height / 2 - iy)
                if free(bx):
                    img.paste(lay, (int(mx - lay.width / 2), int(my - lay.height / 2)), lay); boxes.append(bx); done += 1; break
        # 地名：最近的 1 個
        rank = {'village': 2, 'suburb': 2, 'quarter': 3, 'neighbourhood': 4, 'hamlet': 4}
        places = []
        for tx, ty, ext, f in self.feats.get('place', []):
            p = f['properties']; n = name(p)
            if not n or p.get('class') not in rank: continue
            kind, gs = geoms(f)
            if kind == 'pt': x, y = self.pts(tx, ty, ext, gs[0], ox, oy, k)[0]; places.append((near(x, y), n, x, y))
        for dd, n, x, y in sorted(places)[:3]:
            f = F(int(sz * 1.1), 'Black'); tw = d.textlength(n, font=f); th = sz * 1.4
            b = (x - tw / 2 - 10, y - th / 2, x + tw / 2 + 10, y + th / 2)
            if not free(b): continue
            d.text((x, y), n, font=f, fill=mix(C['lab'], C['land'], .25), anchor='mm', stroke_width=stroke, stroke_fill=C['halo']); boxes.append(b); break
        return img

    def render(self, view_m):
        """view_m：畫面寬度幾公尺（走失點固定在畫面 (W/2, H*.47)）"""
        out = None
        for i, (wm, mpp, can) in enumerate(self.layers):
            nxt = self.layers[i + 1][0] if i + 1 < len(self.layers) else 0
            if view_m > wm * 1.02 and i > 0: break
            s = view_m / mpp / W   # 這張圖上的寬度 ÷ 畫面寬
            cx, cy = can.width / 2, can.height * .47
            bw, bh = W * s, H * s
            box = (max(0, cx - bw / 2), max(0, cy - bh * .47), min(can.width, cx + bw / 2), min(can.height, cy + bh * .53))
            fr = can.resize((W, H), Image.LANCZOS, box=box, reducing_gap=2.0)
            a = 1 if i == 0 else clamp((wm - view_m) / (wm * .25))   # 拉近到這張圖範圍內，慢慢換成更細的圖
            out = fr if out is None or a >= 1 else Image.blend(out, fr, a)
        return out.convert('RGBA')

class Aerial:
    """走失點附近的真實空拍照（內政部國土測繪中心 正射影像，政府開放資料）：地圖拉近之後換成實景，認得出路口、屋頂、公園"""
    URL = os.environ.get('REEL_AERIAL_URL', 'https://wmts.nlsc.gov.tw/wmts/PHOTO2/default/GoogleMapsCompatible/{z}/{y}/{x}')
    def __init__(self, lng, lat, wm=900, z=18):
        from concurrent.futures import ThreadPoolExecutor
        mpp = 156543.03 * math.cos(math.radians(lat)) / 2 ** z; cx, cy = _wpx(lng, lat, z)
        Wp = int(wm / mpp); Hp = int(Wp * H / W); ox = cx - Wp / 2; oy = cy - Hp * .47
        tx0, tx1, ty0, ty1 = int(ox // 256), int((ox + Wp) // 256), int(oy // 256), int((oy + Hp) // 256)
        os.makedirs(TILE_CACHE, exist_ok=True)
        def one(xy):
            tx, ty = xy; fp = f'{TILE_CACHE}/a{z}_{tx}_{ty}.jpg'
            try:
                if not os.path.exists(fp):
                    data = _get(self.URL.replace('{z}', str(z)).replace('{x}', str(tx)).replace('{y}', str(ty)))
                    open(fp + '.tmp', 'wb').write(data); os.replace(fp + '.tmp', fp)
                return xy, Image.open(fp).convert('RGB')
            except Exception: return xy, None
        xs = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
        with ThreadPoolExecutor(8) as ex: got = list(ex.map(one, xs))
        bad = sum(1 for _, im in got if im is None or im.getextrema()[0][1] < 8)
        if bad > len(xs) * .1: raise RuntimeError(f'空拍圖磚缺 {bad}/{len(xs)}')
        can = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (120, 120, 110))
        for (tx, ty), im in got:
            if im is not None: can.paste(im.resize((256, 256)), ((tx - tx0) * 256, (ty - ty0) * 256))
        l, t = int(ox - tx0 * 256), int(oy - ty0 * 256)
        self.img = ImageEnhance.Color(can.crop((l, t, l + Wp, t + Hp))).enhance(.9); self.wm = wm

    def render(self, view_m):
        s = view_m / self.wm; cw, ch = self.img.width * s, self.img.height * s
        cx, cy = self.img.width / 2, self.img.height * .47
        box = (cx - cw / 2, cy - ch * .47, cx + cw / 2, cy + ch * .53)
        return self.img.resize((W, H), Image.LANCZOS, box=box, reducing_gap=2.0).convert('RGBA')

class Street:
    """走失點附近真實街景（Panoramax 開放街景，OSM 台灣社群拍的 360 度照片，CC BY-SA，免費、不用帳號）：
    找離走失點最近的一張，轉成一般照片的視角，鏡頭朝走失點方向慢慢轉"""
    API = os.environ.get('REEL_STREET_API', 'https://api.panoramax.xyz/api/search')
    def __init__(self, lng, lat, maxd=300):
        import numpy as np
        js = json.loads(_get(f'{self.API}?place_position={lng},{lat}&place_distance=0-{maxd}&limit=30'))
        cands = []
        for f in js.get('features', []):
            x, y = f['geometry']['coordinates'][:2]; p = f.get('properties', {})
            dm = math.hypot((x - lng) * 111320 * math.cos(math.radians(lat)), (y - lat) * 110570)
            fov = (p.get('pers:interior_orientation') or {}).get('field_of_view')
            href = (f.get('assets', {}).get('hd') or f.get('assets', {}).get('sd') or {}).get('href')
            if href and dm <= maxd: cands.append((dm, fov, p.get('view:azimuth') or 0, x, y, href, p))
        if not cands: raise RuntimeError('附近沒有街景')
        cands.sort(key=lambda c: (c[1] != 360, c[0]))
        dm, fov, az, x, y, href, p = cands[0]
        im = Image.open(__import__('io').BytesIO(_get(href))).convert('RGB')
        if im.width > 4096: im = im.resize((4096, 2048), Image.LANCZOS)
        self.pano = fov == 360; self.dist = int(round(dm / 10) * 10)
        b = math.degrees(math.atan2((lng - x) * math.cos(math.radians(lat)), lat - y)) % 360   # 從拍攝點看走失點的方位
        rel = ((b - az + 180) % 360) - 180
        self.yaw0 = 0 if abs(rel) <= 90 else 180   # 朝路的前後看（側面常是樹叢、又會糊），選比較靠近走失點的那一頭
        self.eq = np.asarray(im, dtype=np.float32); self.im = im
        who = p.get('geovisio:producer') or ''
        self.credit = f'街景 © {who + " / " if who else ""}Panoramax CC BY-SA'
        if self.pano:   # 先算好每個像素看出去的方向（水平視角 62 度、稍微往下）
            hf = math.radians(62); f = (W / 2) / math.tan(hf / 2)
            xs = (np.arange(W) - W / 2 + .5) / f; ys = (np.arange(H) - H * .5 + .5) / f
            X, Y = np.meshgrid(xs, ys); Z = np.ones_like(X)
            pt = math.radians(7); Y2 = Y * math.cos(pt) - Z * math.sin(pt); Z2 = Y * math.sin(pt) + Z * math.cos(pt)
            self.lon = np.arctan2(X, Z2); self.lat = np.arctan2(-Y2, np.hypot(X, Z2))

    def render(self, u):
        import numpy as np
        if not self.pano: return cover(self.im, W, H).convert('RGBA')
        eq = self.eq; Hh, Ww = eq.shape[:2]
        yaw = math.radians(self.yaw0 + lerp(-14, 14, u))
        uu = ((self.lon + yaw) / (2 * math.pi) + .5) % 1 * Ww - .5; vv = np.clip((.5 - self.lat / math.pi) * Hh - .5, 0, Hh - 1.001)
        x0 = np.floor(uu).astype(np.int32); y0 = np.floor(vv).astype(np.int32); fx = (uu - x0)[..., None]; fy = (vv - y0)[..., None]
        x0 %= Ww; x1 = (x0 + 1) % Ww; y1 = np.minimum(y0 + 1, Hh - 1)
        o = (eq[y0, x0] * (1 - fx) + eq[y0, x1] * fx) * (1 - fy) + (eq[y1, x0] * (1 - fx) + eq[y1, x1] * fx) * fy
        return Image.fromarray(o.astype(np.uint8)).convert('RGBA')

def spotlight(img, L, u):
    """走失點周圍亮、四周慢慢淡掉（越拉近越明顯），視線自然集中在紅色標記"""
    k = ('spot', L['name'])
    if k not in _SH:
        m = Image.new('L', (W // 4, H // 4)); md = m.load()
        for y in range(H // 4):
            for x in range(W // 4):
                r = math.hypot((x * 4 - W / 2) / (W * .62), (y * 4 - H * .47) / (H * .5))
                md[x, y] = int(255 * clamp((r - .35) / .75) ** 1.6)
        _SH[k] = m.resize((W, H), Image.BILINEAR)
    base = Image.new('RGBA', (W, H), MAPC[L['name']]['land'] + (255,))
    return Image.composite(base, img, _SH[k].point(lambda v: int(v * (.18 + .27 * u))))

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

def pin(img, x, y, L, p, pulse, tagp=0):
    """走失點：掉下來、落地有柔和陰影，周圍一圈一圈擴散；停住後旁邊出現「走失地點」"""
    if p <= 0: return
    S = 2; lay = Image.new('RGBA', (360 * S, 420 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cx, cy = 180 * S, 300 * S   # 標記尖端在圖層裡的位置
    for i in range(3):
        q = (pulse + i / 3) % 1; r = (24 + 130 * q) * S; a = int(130 * (1 - q) ** 1.5 * clamp(p * 2))
        d.ellipse([cx - r, cy - r * .55, cx + r, cy + r * .55], outline=L['pin'] + (a,), width=5 * S)
    sh = Image.new('RGBA', lay.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    land = clamp(p * 1.2); sd.ellipse([cx - 30 * S, cy - 9 * S, cx + 30 * S, cy + 9 * S], fill=(0, 0, 0, int(110 * land)))
    sh = sh.filter(ImageFilter.GaussianBlur(7 * S)); lay.alpha_composite(sh)
    dy = -240 * S * (1 - ease(p)); ty = cy + dy
    def drop(R, D, col, off=0):   # 水滴形：圓＋兩條切線到尖端（尖端在 ty-off）
        tip = ty - off; ccx, ccy = cx, tip - D
        tx_ = R * math.sqrt(max(0, 1 - (R / D) ** 2)); tyy = R * R / D
        d.ellipse([ccx - R, ccy - R, ccx + R, ccy + R], fill=col)
        d.polygon([(ccx - tx_, ccy + tyy), (ccx + tx_, ccy + tyy), (cx, tip)], fill=col)
    drop(50 * S, 96 * S, (255, 255, 255, 255))
    drop(41 * S, 84 * S, L['pin'] + (255,), 12 * S)
    d.ellipse([cx - 15 * S, ty - 111 * S, cx + 15 * S, ty - 81 * S], fill=(255, 255, 255, 255))
    lay = lay.resize((360, 420), Image.LANCZOS)
    img.alpha_composite(lay, (int(x - 180), int(y - 300)))
    if tagp > 0:   # 小牌子
        f = F(34, 'Black'); t = '走失地點'; tw = int(ImageDraw.Draw(img).textlength(t, font=f))
        tg = Image.new('RGBA', (tw + 44, 62), (0, 0, 0, 0)); td = ImageDraw.Draw(tg)
        td.rounded_rectangle([0, 0, tw + 43, 61], radius=31, fill=L['pin'] + (255,)); td.text((22, 8), t, font=f, fill=(255, 255, 255))
        tg.putalpha(tg.getchannel('A').point(lambda v: int(v * ease(tagp))))
        img.alpha_composite(tg, (int(x + 46), int(y - 118 + 16 * (1 - ease(tagp)))))

def scalebar(img, L, view_m, a):
    """比例尺：讓人知道「附近」大概多遠"""
    if a <= 0: return
    m = 200 if view_m > 600 else 100; px_ = m / view_m * W; x0, y0 = 60, H - 640
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay); col = L['ink'] + (int(220 * a),)
    d.line([(x0, y0), (x0 + px_, y0)], fill=col, width=6); d.line([(x0, y0 - 14), (x0, y0 + 2)], fill=col, width=6); d.line([(x0 + px_, y0 - 14), (x0 + px_, y0 + 2)], fill=col, width=6)
    d.text((x0 + px_ + 16, y0 - 22), f'{m} 公尺', font=F(30, 'Bold'), fill=col)
    img.alpha_composite(lay)

# ---------- 旁白（台灣口音的自然女聲；拿不到就不加，影片照做）
VOICE = os.environ.get('REEL_VOICE', 'zh-TW-HsiaoChenNeural')
def tts(text, path):
    try:
        import asyncio, edge_tts
        async def go(): await edge_tts.Communicate(text, VOICE, rate='-3%', pitch='-2Hz').save(path)
        asyncio.run(go())
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip())
        return dur if dur > .3 else None
    except Exception as e:
        print('旁白產生失敗，這支不加旁白：', str(e)[:120], file=sys.stderr); return None
def tts_seq(segs, path):
    """segs：[(文字, 語速, 音高, 句後停頓秒)]。一句一句產生再接起來，語氣比整段一次唸自然、有起伏"""
    try:
        import asyncio, edge_tts, numpy as np
        SR = 24000; parts = []; offs = []; acc = 0
        for i, (txt, rate, pitch, pause) in enumerate(segs):
            tmp = f'{path}.{i}.mp3'
            async def go(): await edge_tts.Communicate(txt, VOICE, rate=rate, pitch=pitch).save(tmp)
            asyncio.run(go())
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', tmp, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
            a = np.frombuffer(raw, np.float32)
            nz = np.where(np.abs(a) > .01)[0]   # 去掉每句前後多餘的靜音，停頓由我們控制
            if len(nz): a = a[max(0, nz[0] - int(.03 * SR)):nz[-1] + int(.08 * SR)]
            offs.append(acc / SR); acc += len(a) + int(pause * SR)
            parts += [a, np.zeros(int(pause * SR), np.float32)]; os.remove(tmp)
        x = np.concatenate(parts[:-1]) if parts else np.zeros(1, np.float32)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', path], input=x.astype(np.float32).tobytes(), check=True)
        return (len(x) / SR, offs) if len(x) > SR * .3 else None
    except Exception as e:
        print('旁白產生失敗，這支不加旁白：', str(e)[:120], file=sys.stderr); return None
CN = '零一二三四五六七八九'
def speak_phone(p):
    d = re.sub(r'\D', '', p or '')
    if not d: return ''
    parts = [d[:4], d[4:7], d[7:]] if len(d) == 10 and d.startswith('09') else [d[:2], d[2:6], d[6:]] if len(d) >= 9 else [d]
    return '、'.join(''.join(CN[int(x)] for x in g) for g in parts if g)
def speak_when(w):
    return re.sub(r'(\d+)/(\d+)', r'\1月\2日', w).replace(' ', '')

# ---------- 文字資料
def days_lost(iso):
    # 用台灣日期相減（11/28 走失、12/4 看到＝6 天），不要把不滿一天算成多一天
    tw = timezone(timedelta(hours=8)); t = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(tw)
    n = (datetime.now(tw).date() - t.date()).days
    return n if n >= 1 else 0

def build(c, photos, out, look=None, seed=None):
    rnd = random.Random(seed if seed is not None else (c.get('id') or None))
    rn_ = c.get('reel_n')   # 第幾支自動 Reel（由 run_auto_reel 傳進來）；有的話照輪替表選，保證跟上一支不同
    V = dict(hook=rnd.randrange(2), chip=rnd.randrange(2), todo=rnd.randrange(2))
    if isinstance(rn_, int):
        V = dict(hook=rn_ % 2, chip=(rn_ // 2) % 2, todo=(rn_ + rn_ // 4) % 2)
        if look is None: look = rn_ % 3
    L = LOOKS[look] if look is not None else rnd.choice(LOOKS)
    f = A.facts(c)
    rn = c.get('reel_notes')   # 人工指定的特徵卡 [[大字, 小字], ...]（注意：案件本身的 notes 是飼主寫的文字，不是這個）
    if isinstance(rn, list) and rn and all(isinstance(x, (list, tuple)) and len(x) == 2 for x in rn): f['notes'] = [tuple(x) for x in rn][:3]
    else:   # 特徵照標點分成好讀的字卡，不要硬切在第 9 個字
        notes = [x for x in f['notes'] if x[1] not in ('特徵',) and not (len(x[0]) == 9 and x[1] and x[0] + x[1] in A.scrub(c.get('features') or c.get('collar_desc') or ''))]
        feat = A.scrub(c.get('features') or '') + ('，' + A.scrub(c.get('collar_desc') or '') if c.get('features') and c.get('collar_desc') else '')
        parts = [x.strip() for x in re.split(r'[，、,；;。\n]+', feat) if x.strip()]
        for x in parts:
            if len(notes) >= 3: break
            notes.append((x[:14], x[14:30]) if len(x) > 14 else (x, ''))
        f['notes'] = notes[:3]
    full = f['name']; n = re.sub(r'[（(].*?[）)]', '', full).strip() or full; area = f['area']; place = f['place']
    dl = days_lost(c['lost_at'])
    shots = []
    moves = ['in', 'out', 'left', 'right']; rnd.shuffle(moves)
    for i in range(3): shots.append(Shot(photos[i % len(photos)], moves[i]))
    tmode = rnd.choice(['up', 'fade', 'type'])
    mp = TaiwanMap(c.get('lost_city'), c.get('lost_district'), c.get('lost_lat'), c.get('lost_lng'), L)
    st = None
    if os.environ.get('REEL_NO_STREET') != '1':
        try: st = StreetMap(mp.pt[0], mp.pt[1], L, min(7000, max(4000, mp.town_m)))
        except Exception as e: print('街道地圖拿不到，這支只用縣市地圖：', str(e)[:120], file=sys.stderr)
    aer = None
    if st and c.get('lost_lat') and os.environ.get('REEL_NO_STREETVIEW') != '1':   # 站長 12/4：要街景，不要俯視圖
        try: aer = Street(mp.pt[0], mp.pt[1])
        except Exception as e: print('附近沒有街景，這支只用地圖：', str(e)[:120], file=sys.stderr)
    if not aer and st and c.get('lost_lat') and os.environ.get('REEL_AERIAL') == '1':   # 站長：不要俯視圖（12/4），預設關掉
        try: aer = Aerial(mp.pt[0], mp.pt[1])
        except Exception as e: print('空拍圖拿不到，這支只用地圖：', str(e)[:120], file=sys.stderr)

    # 場景：(名稱, 秒數)；地圖可能在特徵前或後
    order = [('hook', 3.6), ('look', 5.5), ('map', 7.0 if st else 5.5), ('todo', 4.5), ('call', 6.0)]
    if os.environ.get('REEL_NO_VOICE') == '1':   # 沒有旁白：放慢，每段都看得清楚，詳細地點停久一點
        order = [('hook', 5.0), ('look', 8.0), ('map', 13.0 if st else 8.0), ('todo', 7.0), ('call', 8.0)]   # 痛點 → 認得嗎 → 在你附近 → 怎麼做 → 分享就是回家的路
    trans = ['fade', 'slide', 'zoom'][(rn_ * 2) % 3] if isinstance(rn_, int) else rnd.choice(['fade', 'slide', 'zoom'])
    TR = .6
    starts = []; t0 = 0
    for k, dur in order: starts.append(t0); t0 += dur
    total = t0

    who = f['who']; when = f['when']
    # 沒取名字的毛孩：用「這隻狗狗／這隻貓咪」
    nm = (c.get('name') or '').strip()
    named = bool(nm) and not re.search(r'(米克斯|男生|女生|狗狗|貓咪|小狗|小貓|[黑白黃棕灰橘花虎咖]色)', nm)   # 「黑色米克斯女生」這種是描述，不是名字
    it = n if named else ('這隻貓咪' if c.get('species') == 'cat' else '這隻狗狗')
    district = (c.get('lost_district') or '').strip() or area
    # 特徵卡去掉重複
    look_notes, seen_txt = [], ''
    for big, small in (f['notes'] or [(who[:10], '')]):
        core = re.sub(r'[・、，\s]', '', big)
        if not core or (core in seen_txt) or (len(look_notes) and all(ch in seen_txt for ch in core)): continue
        look_notes.append((big, small)); seen_txt += core + re.sub(r'[・、，\s]', '', small or '')
    look_notes = (look_notes or [(who[:10], '')])[:3]
    placep = (place + '附近') if place and not place.endswith('附近') else place

    # ---- 旁白腳本（心理學設計）：
    #   開頭＝一個有名字的毛孩＋痛點（幾天沒回家）→ 認得嗎（讓人參與）→ 在你附近（自我參照）
    #   → 看到怎麼做（實用價值）→ 你的分享就是回家的路＋明確轉給誰（希望＋分享指令）
    #   (文字, 語速, 音高, 句後停頓)
    lines = {
        'hook': [(f'{it}，', '-10%', '-3Hz', .35), (f'已經{dl}天沒有回家了。' if dl >= 2 else f'{speak_when(when)}走失了。', '-16%', '-5Hz', 0)],
        'look': [(f'你認得{it}嗎？', '-8%', '+2Hz', .45)] + [(re.sub(r'[・]', '，', b) + ('。' if i == len(look_notes) - 1 else '，'), '-10%', '-1Hz', .3) for i, (b, _) in enumerate(look_notes)],
        'map': [(f'{speak_when(when)}，', '-10%', '-1Hz', .25), (f'在{district}{placep}走失。', '-14%', '-2Hz', .55), ('住在附近的你，今天出門，多看一眼。', '-10%', '+0Hz', 0)],
        'todo': [(f'如果你看到{it}，', '-10%', '+0Hz', .35), ('請不要追，', '-12%', '-1Hz', .35), ('先拍照，', '-10%', '-1Hz', .35), ('再打給家人。', '-12%', '-1Hz', 0)],
        'call': [('你的一次分享，', '-10%', '+1Hz', .3), (f'可能就是{it}回家的路。', '-14%', '+0Hz', .5), (f'請傳給住在{district}附近的朋友。謝謝你。', '-10%', '+2Hz', 0)],
    }
    voice = {}
    if os.environ.get('REEL_NO_VOICE') != '1':
        for k, txt in lines.items():
            vp = f'{out}/voice_{k}.wav'; res = tts_seq(txt, vp)
            if res: voice[k] = (vp, res[0], res[1])
            else: voice = {}; break
    LEAD = {'hook': .3, 'map': .5, 'look': .4, 'todo': .4, 'call': .4}
    if voice:   # 每段長度＝旁白唸完再停一下
        order = [(k, LEAD[k] + voice[k][1] + (.8 if k != 'map' else 1.4)) for k, d in order]
        starts = []; t0 = 0
        for k, dur in order: starts.append(t0); t0 += dur
        total = t0
    vtrack = [(starts[i] + LEAD[k], voice[k][0]) for i, (k, _) in enumerate(order) if k in voice]
    DEF = {'hook': [.3, 1.1], 'map': [.6, 2.8, 4.4], 'look': [.2] + [1.0 + 1.2 * i for i in range(4)], 'todo': [.2, .9, 1.9, 2.9], 'call': [.3, 1.3, 2.6]}
    if os.environ.get('REEL_NO_VOICE') == '1':   # 沒有旁白：字一句一句慢慢出來
        DEF = {'hook': [.4, 1.6], 'map': [.8, 4.5, 7.0], 'look': [.3] + [1.5 + 1.8 * i for i in range(4)], 'todo': [.3, 1.4, 2.8, 4.2], 'call': [.4, 1.8, 3.6]}
    def sg(k, i):
        """第 k 段旁白第 i 句開始的秒數（沒有旁白時用預設節奏）"""
        if k in voice:
            o = voice[k][2]; return LEAD[k] + o[min(i, len(o) - 1)] + (0 if i < len(o) else 1.0)
        dl_ = DEF[k]; return dl_[min(i, len(dl_) - 1)]
    todo = [('不要追', '受驚嚇會越跑越遠'), ('先拍照', '記下時間、地點、往哪個方向'), ('打給家人', '或到汪喵回家留下線索')]

    def grade(img, mode):
        """顏色跟著情緒：開頭偏冷（擔心）、結尾偏暖（希望）"""
        if mode == 'cool':
            g = ImageOps.grayscale(img).convert('RGB'); img = Image.blend(img, g, .25)
            return Image.blend(img, Image.new('RGB', img.size, (40, 62, 96)), .12)
        if mode == 'warm':
            return Image.blend(img, Image.new('RGB', img.size, (255, 172, 96)), .10)
        return img
    SAFE_B = 1240   # IG 下方約 35% 會被說明文字、按鈕蓋住：重要的字都放在這條線以上（上方 14% 也避開）

    def scene(k, t, dur):
        """回傳 RGBA 畫面；t 是這個場景裡的秒數"""
        p = t / dur
        if k == 'hook':   # 第一秒：臉＋名字＋痛點
            img = darken(grade(shots[0].at(clamp(t / (dur + 2))), 'cool'), .4, .95).convert('RGBA'); d = ImageDraw.Draw(img)
            fn = fit(d, it, 960, 170, 80, 'Black'); big2 = (f'已經 {dl // 365} 年多沒回家了' if dl >= 365 else f'已經 {dl // 30} 個月沒回家了' if dl >= 60 else f'已經 {dl} 天沒回家了') if dl >= 2 else f'{when}走失'   # 很久的寫年／月，比較好懂; loc = f'{area} {place}'.strip()
            if V['hook']:   # 置中版
                tw_ = int(d.textlength('走失協尋', font=F(40, 'Black')) + 56); tag(img, W // 2 - tw_ // 2, 290, '走失協尋', L, (t + .3) / .5)
                anim_text(img, W // 2, 800, it, fn, (255, 255, 255), (t - sg('hook', 0) + .25) / .45, 'up', anchor='ma')
                anim_text(img, W // 2, 810 + fn.size + 30, big2, fit(d, big2, 960, 86, 44, 'Black'), (255, 214, 170), (t - sg('hook', 1) + .1) / .45, 'up', anchor='ma')
                anim_text(img, W // 2, 1150, loc, fit(d, loc, 950, 40, 26, 'Bold'), (235, 235, 235), (t - sg('hook', 1) - .5) / .5, 'fade', anchor='ma')
                return img
            tag(img, 60, 290, '走失協尋', L, (t + .3) / .5)
            anim_text(img, 60, 820, it, fn, (255, 255, 255), (t - sg('hook', 0) + .25) / .45, 'up')
            anim_text(img, 62, 830 + fn.size + 30, big2, fit(d, big2, 960, 86, 44, 'Black'), (255, 214, 170), (t - sg('hook', 1) + .1) / .45, 'up')
            anim_text(img, 64, 1150, loc, fit(d, loc, 950, 40, 26, 'Bold'), (235, 235, 235), (t - sg('hook', 1) - .5) / .5, 'fade')
            return img
        if k == 'look':   # 「你認得嗎？」＋特徵
            img = darken(shots[1].at(p), .55, .5).convert('RGBA'); d = ImageDraw.Draw(img)
            tl = f'你認得{it}嗎？'
            anim_text(img, 60, 300, tl, fit(d, tl, 960, 96, 50, 'Black'), (255, 255, 255), (t - sg('look', 0) + .25) / .45, 'up')
            anim_text(img, 62, 420, who, fit(d, who, 950, 44, 28, 'Bold'), (255, 226, 190), (t - sg('look', 0) - .3) / .5, 'fade')
            hs = [120 + (52 if s_ else 0) for _, s_ in look_notes]; y = SAFE_B - sum(hs) - 26 * (len(hs) - 1)
            for i, (big, small) in enumerate(look_notes):
                chip(img, 60, y, big, small, L, (t - sg('look', i + 1) + .15) / .45, dark=bool(V['chip'])); y += hs[i] + 26
            return img
        if k == 'map':   # 地點：快速帶到街道，詳細地點是重點
            T1 = 1.4
            Zend = max(3.2, sg('map', 1) - .1)
            if t < T1 + .9 or not st:
                img, px, py = mp.render(clamp(t / (T1 if st else Zend)))
            if st and t > T1 - .4:
                u = ease2((t - (T1 - .4)) / (Zend - (T1 - .4)))
                view = math.exp(lerp(math.log(st.layers[0][0]), math.log(760), u))
                sm = st.render(view); a = ease2((t - (T1 - .4)) / .9)
                sm = spotlight(sm, L, u)
                img = sm if a >= 1 else Image.blend(img, sm, a)
                px, py = W / 2, H * .47
            TA = Zend + 1.6   # 標記落地、地名出來之後，換成真實街景
            sv = isinstance(aer, Street)
            if aer and t > TA:
                ua = ease2((t - TA) / max(1., dur - TA))
                ar = aer.render(ua) if sv else aer.render(math.exp(lerp(math.log(760), math.log(430), ua)))
                aa = ease2((t - TA) / 1.0)
                img = ar if aa >= 1 else Image.blend(img, ar, aa)
            if st:
                panel(img, L, 560 + 20 * round(13 * ease2((t - TA) / 1.0)) if aer and t > TA else 560, 560)   # 實景比較花，上方字的底色慢慢拉長
                ar_ = bool(aer and t > TA + .5)
                cr = (aer.credit if sv else '影像 © 內政部國土測繪中心') if ar_ else '地圖 © OpenStreetMap'
                if t > T1: draw_text(img, (W - 40, SAFE_B + 24), cr, F(24 if ar_ else 22, 'Bold' if ar_ else 'Medium'), (255, 255, 255) if ar_ else L['mut'], ease((t - T1) / .6), ar_, 'ra')
                if aer and t > TA + .3:   # 小標籤：這是實景
                    q = ease((t - TA - .3) / .5); fz = F(30, 'Bold')
                    tg = (f'附近街景・離走失點約 {aer.dist} 公尺' if aer.dist >= 30 else '走失地點附近街景') if sv else '實景空拍'
                    lay = Image.new('RGBA', (W, 60), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
                    tw = int(ld.textlength(tg, font=fz)) + 40 + 40 + 10
                    ld.rounded_rectangle([0, 0, tw, 56], radius=28, fill=(20, 24, 30, 190))
                    e = emoji_img('📷', 34)
                    if e is not None: lay.alpha_composite(e, (16, 11))
                    ld.text((62, 28), tg, font=fz, fill=(255, 255, 255, 255), anchor='lm')
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * q)))
                    img.alpha_composite(lay, (W - tw - 40, 600))
            if not (isinstance(aer, Street) and t > TA + .5): pin(img, px, py, L, (t - (Zend - .5)) / .6, (t * .45) % 1, (t - Zend - .2) / .5)
            d = ImageDraw.Draw(img)
            anim_text(img, 60, 290, '在這裡走失', F(84, 'Black'), L['ink'], (t - .1) / .5, 'up', shadow=False)
            sub = f'{area}・{when}'
            anim_text(img, 62, 400, sub, fit(d, sub, 950, 42, 26, 'Bold'), L['hi'], (t - sg('map', 0) + .1) / .5, 'fade', shadow=False)
            yl = f'住在附近的你，今天出門多看一眼'
            anim_text(img, 62, 470, yl, fit(d, yl, 950, 44, 28, 'Black'), L['ink'], (t - sg('map', 2) + .1) / .5, 'fade', shadow=False)
            if place:   # 詳細地點：大字放在標記下方（安全區內），唸到就出現、一直留著
                lab2 = place if place.endswith('附近') else place + '附近'
                fp = fit(d, lab2, 980, 70, 36, 'Black'); tw = d.textlength(lab2, font=fp); q = ease((t - sg('map', 1) + .1) / .5)
                if q > 0:
                    pl = Image.new('RGBA', (int(tw + 60), fp.size + 40), (0, 0, 0, 0)); pd = ImageDraw.Draw(pl)
                    pd.rounded_rectangle([0, 0, pl.width - 1, pl.height - 1], radius=26, fill=MAPC[L['name']]['halo'] + (int(235 * q),))
                    pd.text((30, 14), lab2, font=fp, fill=L['ink'] + (int(255 * q),))
                    img.alpha_composite(pl, (int(W / 2 - pl.width / 2), 1040 + int(20 * (1 - q))))
            near = [x for x in (st.nearby if st else []) if x not in place][:3]
            if near:
                q3 = ease((t - sg('map', 1) - .9) / .6)
                if q3 > 0:   # 附近地標：一個一個小卡片，前面有圖
                    nc = getattr(st, 'nearby_c', {}); fz = 34; f3 = F(fz, 'Bold'); chips = []
                    for n in near:
                        em = emoji_img(poi_emoji(nc.get(n, ''), n) or '', 46) if poi_emoji(nc.get(n, ''), n) else None
                        cw = int(d.textlength(n, font=f3)) + (46 + 12 if em is not None else 0) + 44
                        chips.append((n, em, cw))
                    while chips and sum(c[2] for c in chips) + 16 * (len(chips) - 1) > 1000: chips.pop()
                    tot = sum(c[2] for c in chips) + 16 * (len(chips) - 1); x = int(W / 2 - tot / 2); y0 = 1150 + int(16 * (1 - q3))
                    lay = Image.new('RGBA', (W, 90), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
                    for n, em, cw in chips:
                        ld.rounded_rectangle([x, 0, x + cw, 76], radius=38, fill=MAPC[L['name']]['halo'] + (238,), outline=MAPC[L['name']]['poi'] + (255,), width=3)
                        tx_ = x + 22
                        if em is not None: lay.alpha_composite(em, (tx_, 15)); tx_ += 46 + 12
                        ld.text((tx_, 38), n, font=f3, fill=MAPC[L['name']]['lab'] + (255,), anchor='lm'); x += cw + 16
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * q3)))
                    img.alpha_composite(lay, (0, y0))
            return img
        if k == 'todo':   # 看到怎麼做：三個大字
            img = shots[2].at(p).filter(ImageFilter.GaussianBlur(26))
            img = Image.blend(img, Image.new('RGB', (W, H), L['bg']), .66).convert('RGBA')
            ink = L['ink'] if L['name'] != 'night' else (255, 255, 255)
            tl = f'如果你看到{it}'
            anim_text(img, 60, 300, tl, fit(ImageDraw.Draw(img), tl, 960, 90, 48, 'Black'), ink, (t - sg('todo', 0) + .25) / .45, 'up', shadow=False)
            if V['todo']:   # 三欄版
                subs = ['越追越遠', '記下地點', '或線上回報']
                for i, (a, b) in enumerate(todo):
                    q = (t - sg('todo', i + 1) + .15) / .45
                    if q <= 0: continue
                    cx_ = 180 + i * 360; lay = Image.new('RGBA', (W, 560), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
                    dd.rounded_rectangle([cx_ - 160, 0, cx_ + 160, 540], radius=36, fill=(255, 255, 255, 40) if L['name'] == 'night' else (255, 255, 255, 150))
                    dd.ellipse([cx_ - 70, 50, cx_ + 70, 190], fill=L['hi'] + (255,))
                    dd.text((cx_, 120), str(i + 1), font=NUM(84), fill=(255, 255, 255), anchor='mm')
                    fa = fit(dd, a, 300, 72, 40, 'Black'); dd.text((cx_, 250), a, font=fa, fill=ink, anchor='ma')
                    dd.text((cx_, 380), subs[i], font=F(34, 'Bold'), fill=L['mut'], anchor='ma')
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * ease(q))))
                    img.alpha_composite(lay, (0, 560 + int(40 * (1 - ease(q)))))
                return img
            for i, (a, b) in enumerate(todo):
                q = (t - sg('todo', i + 1) + .15) / .45; y = 520 + i * 245
                if q <= 0: continue
                lay = Image.new('RGBA', (W, 230), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
                dd.ellipse([60, 22, 170, 132], fill=L['hi'] + (255,))
                dd.text((115, 77), str(i + 1), font=NUM(62), fill=(255, 255, 255), anchor='mm')
                dd.text((206, 8), a, font=F(92, 'Black'), fill=ink)
                dd.text((210, 128), b, font=F(38, 'Medium'), fill=L['mut'])
                off = int(60 * (1 - ease(q))); lay.putalpha(lay.getchannel('A').point(lambda v: int(v * ease(q))))
                img.alpha_composite(lay, (off, y))
            return img
        # call：希望＋分享指令＋電話（全部在安全區）
        img = darken(grade(shots[0].at(1 - p * .6), 'warm'), .7, .7).convert('RGBA'); d = ImageDraw.Draw(img)
        anim_text(img, 60, 290, '你的一次分享', F(96, 'Black'), (255, 255, 255), (t - sg('call', 0) + .25) / .45, 'up')
        l2 = f'可能就是{it}回家的路'
        anim_text(img, 62, 410, l2, fit(d, l2, 960, 64, 36, 'Black'), (255, 214, 170), (t - sg('call', 1) + .1) / .45, 'up')
        y = 560; tq = (t - .6) / .5
        if tq > 0:
            box = Image.new('RGBA', (960, 300), (0, 0, 0, 0)); bd = ImageDraw.Draw(box)
            bd.rounded_rectangle([0, 0, 959, 299], radius=36, fill=L['chip'] + (245,))
            call = f"看到請打給 {f['call']}" if f['phone'] else f"看到請聯絡 {f['call']}"
            bd.text((50, 36), call, font=fit(bd, call, 860, 50, 30, 'Black'), fill=L['tag'])
            if f['phone']: bd.text((50, 118), f['phone'], font=NUM(106) if len(f['phone']) <= 12 else NUM(80), fill=L['chipink'])
            else: bd.text((50, 134), '請到汪喵回家留下線索', font=F(66, 'Black'), fill=L['chipink'])
            s = back(tq); bw, bh = int(960 * (.92 + .08 * s)), int(300 * (.92 + .08 * s))
            box = box.resize((bw, bh), Image.BILINEAR); box.putalpha(box.getchannel('A').point(lambda v: int(v * ease(tq))))
            img.alpha_composite(box, (int(60 + (960 - bw) / 2), int(y + (300 - bh) / 2)))
        sh = f'請傳給住在{district}附近的朋友'
        q = ease((t - sg('call', 2) + .1) / .45)
        if q > 0:
            fs_ = fit(d, sh, 920, 58, 34, 'Black'); tw = d.textlength(sh, font=fs_)
            pl = Image.new('RGBA', (int(tw + 64), fs_.size + 44), (0, 0, 0, 0)); pd = ImageDraw.Draw(pl)
            pd.rounded_rectangle([0, 0, pl.width - 1, pl.height - 1], radius=40, fill=L['tag'] + (int(255 * q),))
            pd.text((32, 16), sh, font=fs_, fill=(255, 255, 255, int(255 * q)))
            img.alpha_composite(pl, (int(W / 2 - pl.width / 2), 905 + int(16 * (1 - q))))
        qq = ease((t - sg('call', 2) - .4) / .6)
        if qq > 0:   # 下面幾行小字墊一層半透明深色，照片再花也看得清楚
            pl = Image.new('RGBA', (1000, 175), (0, 0, 0, 0)); ImageDraw.Draw(pl).rounded_rectangle([0, 0, 999, 174], radius=28, fill=(12, 14, 18, int(150 * qq)))
            img.alpha_composite(pl, (40, 1022))
        draw_text(img, (W // 2, 1040), '也可以到汪喵回家的協尋頁留下線索', F(36, 'Bold'), (255, 255, 255), ease((t - sg('call', 2) - .4) / .6), True, 'ma')
        draw_text(img, (W // 2, 1096), '汪喵回家只是幫忙集中力量的網站，線索會直接交給家人', F(28, 'Medium'), (230, 230, 230), ease((t - sg('call', 2) - .6) / .6), True, 'ma')
        draw_text(img, (W // 2, 1150), 'App Store 搜尋「汪喵回家」', F(40, 'Black'), (255, 226, 190), ease((t - sg('call', 2) - .8) / .6), True, 'ma')
        return img

    def frame(T):
        idx = max(i for i, s in enumerate(starts) if s <= T + 1e-9)
        k, dur = order[idx]; t = T - starts[idx]
        img = scene(k, t, dur)
        # 轉場：場景最後 TR 秒和下一個場景開頭混在一起
        if idx + 1 < len(order) and t > dur - TR:
            nk, nd = order[idx + 1]; u = ease2((t - (dur - TR)) / TR)
            nxt = scene(nk, 0.0001 + (t - (dur - TR)), nd)
            if trans in ('fade', 'zoom'):
                dark = Image.new('RGBA', (W, H), (10, 12, 16, 255))
                if u < .5:
                    a = img
                    if trans == 'zoom':
                        z = 1 + .06 * u; a = img.resize((int(W * z), int(H * z)), Image.BILINEAR).crop((int(W * (z - 1) / 2), int(H * (z - 1) / 2), int(W * (z - 1) / 2) + W, int(H * (z - 1) / 2) + H))
                    img = Image.blend(a, dark, u * 2 * .85)
                else: img = Image.blend(dark, nxt, (u - .5) * 2 * .85 + .15)
            elif trans == 'slide':
                off = int(W * u); can = Image.new('RGBA', (W, H)); can.paste(img, (-off, 0)); can.paste(nxt, (W - off, 0)); img = can
        # 片尾淡回第一個畫面，重播時接得起來
        if T > total - .35: img = Image.blend(img, scene('hook', 0.0001, order[0][1]), ease2((T - (total - .35)) / .35))
        progress(img, T, total, L if k in ('map', 'todo') else LOOKS[0])
        brand(img, (255, 255, 255) if k not in ('map', 'todo') or L['name'] == 'night' else L['ink'])
        return img.convert('RGB')

    return f, L, frame, total, dict(look=L['name'], order=[k for k, _ in order], trans=trans, text=tmode, voice=vtrack, layout=V)

def render(frame, total, out, music, voice=None):
    n = int(round(total * FPS)); tmp = f'{out}/v.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError('ffmpeg 編碼失敗')
    os.replace(tmp, f'{out}/v.mp4')
    import numpy as np
    SR = 44100; N = int(total * SR)
    def dec(path):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2)
    mus = np.zeros((N, 2), np.float32); m = dec(music)
    if len(m) < N:   # 音樂不夠長：接一次，接縫用 3 秒交叉淡化
        xf = int(3 * SR); a_ = m[:-xf]; b_ = m[-xf:] * np.linspace(1, 0, xf)[:, None] + m[:xf] * np.linspace(0, 1, xf)[:, None]
        m = np.concatenate([a_, b_, m[xf:]])
    m = m[:N]; mus[:len(m)] = m
    vo = np.zeros((N, 2), np.float32); on = np.zeros(N, np.float32)
    for st_, vp in (voice or []):
        v = dec(vp); i = int(st_ * SR); j = min(N, i + len(v))
        if j > i: vo[i:j] += v[:j - i] * 1.15; on[max(0, i - int(.25 * SR)):min(N, j + int(.35 * SR))] = 1
    if voice:   # 音樂在旁白時壓低，前後平滑
        k = int(.3 * SR); ker = np.ones(k, np.float32) / k
        on = np.convolve(on, ker, mode='same')
        gain = (0.62 - 0.40 * on)[:, None]
    else: gain = 0.75
    t = np.arange(N) / SR
    fade = np.minimum(1, t / .6) * np.minimum(1, np.maximum(0, (total - t) / 1.4))
    mix = mus * gain * fade[:, None] + vo
    peak = np.abs(mix).max()
    if peak > .97: mix *= .97 / peak
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', f'{out}/a.wav'], input=mix.astype(np.float32).tobytes(), check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{out}/v.mp4', '-i', f'{out}/a.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '44100', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', f'{out}/reel.tmp.mp4'], check=True)
    os.replace(f'{out}/reel.tmp.mp4', f'{out}/reel.mp4')

def main():
    args = sys.argv[1:]; c = json.load(open(args[0], encoding='utf-8')); out = args[1]; os.makedirs(out, exist_ok=True)
    look = int(args[args.index('--look') + 1]) if '--look' in args else None
    seed = int(args[args.index('--seed') + 1]) if '--seed' in args else None
    photos = [ImageOps.exif_transpose(Image.open(p)) for p in c['photos_local'][:3]]
    f, L, frame, total, meta = build(c, photos, out, look, seed)
    if '--stills' in args:   # 只輸出幾格檢查畫面
        for s in [2.5, 7.0, 9.5, 11.5, 13.5, 15.5, 17.6, 21.0, 27.0, 33.5, 37.5]:
            if s < total: frame(s).save(f'{out}/still_{s:04.1f}.jpg', quality=88)
        print(json.dumps(meta, ensure_ascii=False)); return
    rnd = random.Random(seed if seed is not None else (c.get('id') or None))
    mus = sorted(x for x in os.listdir(os.path.join(HERE, 'music')) if x.endswith('.m4a'))
    music = os.path.join(HERE, 'music', mus[(c['reel_n'] * 3) % len(mus)] if isinstance(c.get('reel_n'), int) else rnd.choice(mus))   # 3 和 8 互質：連續 8 支音樂都不同
    P = rnd.choice(A.PALETTES); A.poster(c, photos, out, P, rnd.choice(['polaroid', 'rounded']), f)
    render(frame, total, out, music, meta.get('voice'))
    meta['music'] = os.path.basename(music); print(json.dumps(dict(ok=True, **meta), ensure_ascii=False))

if __name__ == '__main__':
    main()
