// 汪喵回家 — 領養的靜態頁（給搜尋引擎看，Cloudflare Pages Functions 即時產生）
//   /adopt/                    各縣市待領養的狗貓
//   /adopt/<縣市>/<狗|貓>       這個縣市收容所待領養的狗或貓（例：/adopt/臺中市/狗）
//   /adopt/a/<animal_id>        一隻待領養毛孩：照片、特徵、收容所、電話（搜「收容編號」「領養 柴犬 台中」找得到）
// 資料：農業部「動物認領養」開放資料（只留開放認養的），快取 1 小時，和 /api/moa/adopt 共用。
const SITE = "https://wangmiaotw.com/";
const NAME = "汪喵回家";
export const CITIES = ["臺北市","新北市","桃園市","臺中市","臺南市","高雄市","基隆市","新竹市","新竹縣","苗栗縣","彰化縣","南投縣","雲林縣","嘉義市","嘉義縣","屏東縣","宜蘭縣","花蓮縣","臺東縣","澎湖縣","金門縣","連江縣"];
const AREA = {"臺北市":2,"新北市":3,"基隆市":4,"宜蘭縣":5,"桃園市":6,"新竹縣":7,"新竹市":8,"苗栗縣":9,"臺中市":10,"彰化縣":11,"南投縣":12,"雲林縣":13,"嘉義縣":14,"嘉義市":15,"臺南市":16,"高雄市":17,"屏東縣":18,"花蓮縣":19,"臺東縣":20,"澎湖縣":21,"金門縣":22,"連江縣":23};
const CITY_OF = Object.fromEntries(Object.entries(AREA).map(([c, n]) => [String(n), c]));
const KEEP = ["animal_id", "animal_subid", "animal_area_pkid", "animal_shelter_pkid", "animal_kind", "animal_Variety", "animal_sex", "animal_bodytype",
  "animal_colour", "animal_age", "animal_sterilization", "animal_bacterin", "animal_foundplace", "animal_remark", "album_file", "animal_createtime",
  "animal_opendate", "shelter_name", "animal_place", "shelter_tel", "shelter_address", "animal_status"];
const SEX = { M: "男生", F: "女生" }, SIZE = { SMALL: "小型", MEDIUM: "中型", BIG: "大型" }, AGE = { CHILD: "幼年", ADULT: "成年" };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pic = (u) => { u = String(u || "").trim(); if (/^http:\/\//i.test(u)) u = "https://" + u.slice(7); return /^https:\/\/[^\s'"()<>\\]+$/.test(u) ? u : ""; };
const normCity = (c) => String(c || "").replace(/^台/, "臺");
const sp = (k) => (k === "貓" ? "貓" : "狗");
const spWord = (k) => (k === "貓" ? "貓咪" : "狗狗");

// 農業部資料（狗或貓全台），快取 1 小時；/api/moa/adopt 也用這份
// 快取過期時不讓訪客等：先回上一份資料（最多保存 7 天），同時在背景向農業部更新。農業部的主機有時要 5～10 秒才回應。
// Cloudflare 的快取是各機房分開的。Google 的爬蟲多半從美國機房來，那邊常常沒有快取，農業部又慢（有時 10 秒以上或失敗），
// 以前就會回 503。所以任何機房抓到新資料時，順便把一份壓縮過的備份存到 Supabase（全球都讀得到），沒有快取的機房先讀這份備份。
const SB = "https://nopyhfpaykkiieudvoko.supabase.co";
let SBKEY = "";
export const adoptEnv = (env) => { if (env && env.SB_SERVICE_KEY) SBKEY = env.SB_SERVICE_KEY; };
const SBPUB = "sb_publishable_WCeVQIAPH0UEEzhTwovqkg_lJ8Qjydb";
// 民眾送養（同縣市、同種類）：給領養縣市頁多一份「這裡的人送養的毛孩」，讀不到就略過
async function rehomesIn(city, kind) {
  try {
    const r = await fetch(`${SB}/rest/v1/rehomes_public?status=eq.open&city=eq.${encodeURIComponent(city)}&species=eq.${kind === "貓" ? "cat" : "dog"}&select=id,name,sex,age_text,breed,district,photos&order=updated_at.desc&limit=12`, { headers: { apikey: SBPUB, Accept: "application/json" }, cf: { cacheTtl: 300 }, signal: timed(3000) });
    return r.ok ? await r.json() : [];
  } catch (_) { return []; }
}
const snapName = (kind) => `cache/adopt-${kind === "貓" ? "cat" : "dog"}.json.gz`;
const timed = (ms) => { const ac = new AbortController(); setTimeout(() => ac.abort(), ms); return ac.signal; };
async function saveSnap(kind, body) {
  if (!SBKEY) return;
  const mark = new Request(`https://wangmiaotw.com/api/moa/adopt/snap1/${encodeURIComponent(kind)}`);
  if (await caches.default.match(mark)) return;   // 30 分鐘內存過就不再存
  try {
    const gz = await new Response(new Blob([body]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer();
    const auth = SBKEY.startsWith("eyJ") ? { Authorization: `Bearer ${SBKEY}`, apikey: SBKEY } : { apikey: SBKEY };
    let ok = false;
    for (const ct of ["image/jpeg", "application/gzip"]) {   // 照片空間只收圖片（gzip 類型每次都 400），先用圖片類型存（內容一樣是壓縮檔，讀的時候自己解壓縮）
      const r = await fetch(`${SB}/storage/v1/object/photos/${snapName(kind)}`, { method: "POST", body: gz, signal: timed(15000),
        headers: { ...auth, "Content-Type": ct, "x-upsert": "true", "Cache-Control": "max-age=300" } });
      if (r.ok) { ok = true; break; }
    }
    if (ok) await caches.default.put(mark, new Response("1", { headers: { "Cache-Control": "public, max-age=1800" } }));
  } catch (_) { /* 備份失敗不影響網頁 */ }
}
async function loadSnap(kind) {
  const r = await fetch(`${SB}/storage/v1/object/public/photos/${snapName(kind)}?t=${Math.floor(Date.now() / 300000)}`, { signal: timed(6000) });
  if (!r.ok) throw new Error("snap");
  const j = JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream("gzip"))).text());
  if (!Array.isArray(j) || !j.length) throw new Error("snap");
  return j;
}
// 同一個 Worker 執行環境會接很多次請求：解析好的資料留在記憶體 10 分鐘，不用每次都重新解析好幾 MB 的 JSON
// （免費方案每次請求只有約 10 毫秒 CPU，每次都解析的話，搜尋引擎同時抓很多頁就會出現「Worker exceeded resource limits」503）
const MEM = new Map();
const MEM_MS = 10 * 60e3;
export async function moaAdopt(kind, waitUntil) {
  const m = MEM.get(kind);
  if (m && Date.now() - m.t < MEM_MS) return m.v;
  const v = await moaAdopt_(kind, waitUntil);
  if (Array.isArray(v) && v.length) MEM.set(kind, { t: Date.now(), v });
  return v;
}
// /api/moa/adopt 用：直接回 JSON 文字。快取裡本來就是文字，不用先解析再轉回文字（省下大量 CPU）
const MEMB = new Map();
export async function moaAdoptBody(kind, waitUntil) {
  const m = MEMB.get(kind);
  if (m && Date.now() - m.t < MEM_MS) return m.v;
  let v = "";
  try { const hit = await caches.default.match(new Request(`https://wangmiaotw.com/api/moa/adopt/v1/${encodeURIComponent(kind)}`)); if (hit) v = await hit.text(); } catch (_) { v = ""; }
  if (!v || v.length < 3) v = JSON.stringify(await moaAdopt(kind, waitUntil));
  if (v.length > 2) MEMB.set(kind, { t: Date.now(), v });
  return v;
}
async function moaAdopt_(kind, waitUntil) {
  const k = encodeURIComponent(kind);
  const key = new Request(`https://wangmiaotw.com/api/moa/adopt/v1/${k}`);
  const stale = new Request(`https://wangmiaotw.com/api/moa/adopt/stale1/${k}`);
  const busy = new Request(`https://wangmiaotw.com/api/moa/adopt/busy1/${k}`);   // 正在更新的記號：同時很多人來也只更新一次
  const cache = caches.default;
  const hit = await cache.match(key);
  if (hit) { try { return await hit.json(); } catch (_) {} }
  const keep = async (slim, fresh) => {
    const body = JSON.stringify(slim);
    const put = (rq, age) => cache.put(rq, new Response(body, { headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${age}` } }));
    const p = Promise.all([put(key, fresh), put(stale, 604800)]);
    if (waitUntil) waitUntil(p); else await p;
    return body;
  };
  const fromMoa = async () => {
    const r = await fetch(`https://data.moa.gov.tw/Service/OpenData/TransService.aspx?UnitId=QcbUEzN6E6DL&animal_kind=${k}`,
      { headers: { "User-Agent": "WangMiaoHome/1.0 (https://wangmiaotw.com)" }, signal: timed(9000) });
    const j = await r.json();
    if (!r.ok || !Array.isArray(j) || !j.length) throw new Error("upstream");
    const slim = j.filter((a) => a && a.animal_status === "OPEN").map((a) => { const o = {}; for (const f of KEEP) if (a[f] !== undefined && a[f] !== "") o[f] = a[f]; return o; });
    const body = await keep(slim, 3600);
    if (waitUntil) waitUntil(saveSnap(kind, body)); else await saveSnap(kind, body);
    return slim;
  };
  const fromSnap = async () => { const s = await loadSnap(kind); await keep(s, 1800); return s; };
  let old = null;
  try { const o = await cache.match(stale); if (o) old = await o.json(); } catch (_) { old = null; }
  if (old && waitUntil) {
    if (!(await cache.match(busy))) {
      waitUntil((async () => {
        try { await cache.put(busy, new Response("1", { headers: { "Cache-Control": "public, max-age=120" } })); await fromMoa(); }
        catch (_) { try { await fromSnap(); } catch (_) {} }
      })());
    }
    return old;
  }
  // 這個機房完全沒有資料：先讀備份（快），讀不到再直接問農業部；讀到備份的話，背景再試一次農業部
  try {
    const s = await fromSnap();
    if (waitUntil) waitUntil(fromMoa().catch(() => {}));
    return s;
  } catch (_) {}
  try { return await fromMoa(); } catch (e) { if (old) return old; throw e; }
}

const resp = (body, status = 200, maxAge = 1800) => new Response(body, { status, headers: {
  "content-type": "text/html; charset=utf-8", "cache-control": `public, max-age=${maxAge}`, "x-content-type-options": "nosniff" } });

const CSS = `:root{--ink:#1A1A1A;--mute:#6F6A64;--red:#C2401F;--coral:#E8502E;--bg:#F7F6F4;--card:#fff;--line:#ECE9E5}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif;background:var(--bg);color:var(--ink);line-height:1.6}
a{color:var(--red)}header{display:flex;align-items:center;gap:10px;padding:14px 16px;max-width:960px;margin:0 auto}header a{display:flex;align-items:center;gap:8px;text-decoration:none;color:var(--ink);font-weight:800;font-size:18px}header img{width:28px;height:28px}
main{max-width:960px;margin:0 auto;padding:0 16px 40px}h1{font-size:26px;line-height:1.3;margin:8px 0 6px}.meta{color:var(--mute);margin:0 0 14px}
.hero{display:grid;gap:18px}@media(min-width:760px){.hero{grid-template-columns:1fr 1fr}}.ph{width:100%;aspect-ratio:1;object-fit:cover;border-radius:20px;background:#eee}
.card{background:var(--card);border-radius:22px;padding:18px 20px;box-shadow:0 10px 24px -18px rgba(60,40,20,.28)}dl{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;margin:0}dt{color:var(--mute);font-weight:700}dd{margin:0}
.btn{display:block;text-align:center;background:linear-gradient(180deg,#F2643D,#DC4824);box-shadow:0 8px 18px -10px rgba(220,72,36,.7);color:#fff;text-decoration:none;font-weight:800;padding:14px;border-radius:16px;margin-top:12px}.btn.ghost{background:#fff;color:var(--ink);border:1.5px solid var(--line)}
.tip{background:#FFF6DC;border-radius:14px;padding:10px 14px;margin-top:12px;font-size:15px}.badge{display:inline-block;background:var(--red);color:#fff;border-radius:99px;padding:2px 10px;font-size:13px;font-weight:800}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;margin-top:12px}.it{display:block;text-decoration:none;color:var(--ink);background:var(--card);border-radius:16px;overflow:hidden}.it img,.it .np{width:100%;aspect-ratio:1;object-fit:cover;display:block;background:#EFEDEA}.it b{display:block;padding:8px 10px 0;font-size:15px}.it small{display:block;padding:0 10px 10px;color:var(--mute);font-size:13px}
h2{font-size:20px;margin:28px 0 4px}nav.cities{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}nav.cities a{background:#fff;border-radius:99px;padding:6px 12px;text-decoration:none;color:var(--ink);font-size:14px}
table{border-collapse:collapse;width:100%;background:#fff;border-radius:16px;overflow:hidden}td,th{padding:8px 12px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}th{color:var(--mute)}
footer{max-width:960px;margin:0 auto;padding:16px;color:var(--mute);font-size:13px;border-top:1px solid var(--line)}`;

function shell({ title, desc, canonical, image, body, noindex = false, jsonld = null }) {
  const img = pic(image) || SITE + "og.png?v=3";
  return `<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="apple-itunes-app" content="app-id=6827632980">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}">${noindex ? '<meta name="robots" content="noindex">' : ""}
<link rel="canonical" href="${esc(canonical)}"><link rel="icon" href="${SITE}icon.svg" type="image/svg+xml">
<meta property="og:type" content="article"><meta property="og:site_name" content="${NAME}"><meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:image" content="${esc(img)}"><meta property="og:url" content="${esc(canonical)}"><meta property="og:locale" content="zh_TW"><meta name="twitter:card" content="summary_large_image">
${jsonld ? `<script type="application/ld+json">${JSON.stringify(jsonld).replace(/</g, "\\u003c")}</script>` : ""}
<style>${CSS}</style></head><body>
<header><a href="${SITE}"><img src="${SITE}icon.svg" alt="${NAME}">${NAME}</a></header><main>${body}</main>
<footer>${NAME}｜全台走失狗貓協尋平台・免費・不收手續費<br>領養資料來自農業部「動物認領養」開放資料，實際狀況以收容所為準。<br><a href="${SITE}">回首頁</a>・<a href="${SITE}adopt/">各縣市待領養毛孩</a>・<a href="${SITE}rehome/">民眾送養</a>・<a href="${SITE}l/">各縣市走失毛孩</a>・<a href="${SITE}g/adopt-prep">新手領養準備清單</a>・<a href="${SITE}app">下載 App</a></footer></body></html>`;
}

function look(a) { return [String(a.animal_Variety || "").trim(), SEX[a.animal_sex], SIZE[a.animal_bodytype], String(a.animal_colour || "").trim()].filter(Boolean).join("・"); }
function label(a) { const v = String(a.animal_Variety || "").trim(), col = String(a.animal_colour || "").trim();
  return v && !/^(混種|米克斯|其他|不詳|未知)/.test(v) ? `${col}${v}` : `${col}米克斯${spWord(a.animal_kind)}`; }
const cityOf = (a) => CITY_OF[String(a.animal_area_pkid)] || "";
const itemHTML = (a) => { const ph = pic(a.album_file);
  return `<a class="it" href="${SITE}adopt/a/${encodeURIComponent(a.animal_id)}">${ph ? `<img loading="lazy" src="${esc(ph)}" alt="${esc(label(a))}">` : '<div class="np"></div>'}<b>${esc(label(a))}</b><small>${esc([SEX[a.animal_sex], a.shelter_name || a.animal_place].filter(Boolean).join("・"))}</small></a>`; };
const cityNav = (kind) => `<nav class="cities">${CITIES.map((c) => `<a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent(kind)}">${c}</a>`).join("")}</nav>`;
const notFound = () => resp(shell({ title: `${NAME}｜找不到這個頁面`, desc: "", canonical: `${SITE}adopt/`, body: `<h1>找不到這個頁面</h1><p>這隻毛孩可能已經被領養了。</p><a class="btn" href="${SITE}adopt/">看其他待領養的毛孩</a>`, noindex: true }), 404, 600);
// 已被領養／下架的毛孩：回 410（告訴 Google 這頁永久沒了，比 404 更快從索引移除），頁面照樣帶人去看其他毛孩
const gone = () => resp(shell({ title: `${NAME}｜這隻毛孩已經不在收容所名單上`, desc: "", canonical: `${SITE}adopt/`, body: `<h1>這隻毛孩已經不在名單上了</h1><p>很可能已經被領養、回到主人身邊，或收容所已下架。還有很多毛孩在等家：</p><a class="btn" href="${SITE}adopt/">依縣市看待領養的狗狗、貓咪</a><a class="btn ghost" href="${SITE}adopt/b/">依品種找（貴賓、柴犬、暹羅貓…）</a><a class="btn ghost" href="${SITE}rehome/">民眾送養</a><a class="btn ghost" href="${SITE}l/">各縣市走失的毛孩</a>`, noindex: true }), 410, 3600);
const down = (canonical) => resp(shell({ title: NAME, desc: "", canonical, body: `<h1>暫時讀不到收容所資料</h1><p>請稍後再試，或<a href="${SITE}#/adopt">打開汪喵回家的領養頁</a>。</p>`, noindex: true }), 503, 0);

export async function adoptRoute(parts, waitUntil) {
  parts = (parts || []).map((p) => { try { return decodeURIComponent(p); } catch (_) { return "\u0000"; } });
  if (parts.length === 0 || (parts.length === 1 && parts[0] === "")) return adoptIndex(waitUntil);
  if (parts[0] === "a" && parts.length === 2) return adoptOne(parts[1], waitUntil);
  if (parts[0] === "s" && (parts.length === 1 || (parts.length === 2 && parts[1] === ""))) return adoptShelterIndex(waitUntil);
  if (parts[0] === "s" && parts.length === 2) return adoptShelter(parts[1], waitUntil);
  if (parts[0] === "b" && (parts.length === 1 || (parts.length === 2 && parts[1] === ""))) return adoptBreedIndex(waitUntil);
  if (parts[0] === "b" && parts.length === 2) return adoptBreed(parts[1], waitUntil);
  if (parts.length === 2) return adoptCity(normCity(parts[0]), parts[1], waitUntil);
  return notFound();
}

async function adoptIndex(waitUntil) {
  let dogs = [], cats = [];
  try { [dogs, cats] = await Promise.all([moaAdopt("狗", waitUntil), moaAdopt("貓", waitUntil)]); } catch (_) { return down(`${SITE}adopt/`); }
  const count = (list) => { const m = {}; for (const a of list) { const c = cityOf(a); if (c) m[c] = (m[c] || 0) + 1; } return m; };
  const dc = count(dogs), cc = count(cats);
  const title = `全台收容所待領養的狗狗、貓咪（${dogs.length + cats.length} 隻）｜${NAME}`;
  const desc = `全台公立收容所目前有 ${dogs.length} 隻狗、${cats.length} 隻貓等待領養。依縣市看照片、品種、收容所電話，領養代替購買。`;
  const rows = CITIES.map((c) => `<tr><td>${c}</td><td><a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent("狗")}">狗狗 ${dc[c] || 0} 隻</a></td><td><a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent("貓")}">貓咪 ${cc[c] || 0} 隻</a></td></tr>`).join("");
  const body = `<h1>全台待領養的狗狗、貓咪</h1><p class="meta">${esc(desc)}</p>
<table><thead><tr><th>縣市</th><th>狗狗</th><th>貓咪</th></tr></thead><tbody>${rows}</tbody></table>
<h2>各收容所</h2><nav class="cities">${shelterList(dogs.concat(cats)).map((x) => `<a href="${shelterLink(x)}">${esc(x.name)}（${x.dog + x.cat}）</a>`).join("")}</nav>
<h2>依品種找</h2><nav class="cities">${breeds(dogs.concat(cats)).slice(0, 30).map((x) => `<a href="${breedLink(x.breed)}">${esc(x.breed)}（${x.n}）</a>`).join("")}</nav>
<a class="btn ghost" href="${SITE}adopt/b/">看全部品種（貴賓、柴犬、約克夏、米克斯以外的品種貓狗）</a>
<a class="btn ghost" href="${SITE}adopt/s/">全台動物收容所一覽（電話、地址）</a>
<a class="btn" href="${SITE}#/adopt">用汪喵回家找領養（可篩選品種、年齡）</a>
<a class="btn ghost" href="${SITE}g/adopt-prep">領養前要準備什麼？新手清單</a>
<h2>收容所以外</h2><p><a href="${SITE}rehome/">民眾送養</a>：一般飼主幫毛孩找新家，由送養人親自挑選領養人，領養紀錄都留著，大家一起把關。<a href="${SITE}g/where-to-adopt">去哪裡領養狗貓？管道比較</a>・<a href="${SITE}g/adopt-rehome-how">民眾送養怎麼領養</a></p>`;
  return resp(shell({ title, desc, canonical: `${SITE}adopt/`, body }));
}

// 讓看領養的人留下來：收藏、下載 App
const JOIN = `<div class="card" style="margin-top:16px"><b>喜歡的毛孩先收藏起來</b><p class="meta" style="margin:4px 0 0;font-size:14px">免費加入汪喵回家，收藏想領養的毛孩、分享給家人一起看；也有毛孩健康手冊和走失協尋。</p><a class="btn" href="${SITE}#/adopt">打開汪喵回家領養頁</a><a class="btn ghost" href="${SITE}app">下載 App（免費）</a></div>`;
// 領養常見問題（各縣市規定略有不同，內容寫通則並提醒先打電話確認）
const FAQ = (city, kind) => [
  [`在${city}收容所領養${sp(kind)}要錢嗎？`, `公立收容所領養本身通常不收費。依各縣市規定，可能需要負擔晶片、寵物登記或狂犬病疫苗等費用，也有縣市提供免費或補助。出發前打電話給收容所問清楚最準。`],
  [`領養${sp(kind)}需要什麼條件、要帶什麼？`, `一般需要成年、帶身分證件，現場會有簡單的訪談或評估，確認居住環境和照顧能力。部分收容所需要先預約，建議先打電話確認開放時間。`],
  [`網站上看到的${sp(kind)}還在嗎？`, `這裡的資料來自農業部全國動物收容管理系統，每天更新，但毛孩隨時可能被領養。看到喜歡的，請先打電話給收容所，報上收容編號確認。`],
  [`除了收容所，在${city}還可以去哪裡領養${sp(kind)}？`, `也可以看民眾送養：一般飼主因為搬家、過敏等原因幫毛孩找新家。在汪喵回家的民眾送養（wangmiaotw.com/rehome/），想領養的人先填問卷，由送養人親自挑選，聊過、見過面才交換電話；領養紀錄都會留著，大家一起把關，讓每一隻毛孩都送到對的人手上。動保團體和中途之家也常有毛孩開放認養。`],
  [`我的${sp(kind)}走失了，會在收容所嗎？`, `有可能。被民眾或動保員送進收容所的毛孩會出現在這裡。到汪喵回家免費登記走失，系統每天會自動比對全台收容所新收的毛孩。`]];
const faqHTML = (city, kind) => `<h2>${esc(city)}領養${spWord(kind)}常見問題</h2>${FAQ(city, kind).map(([q, a]) => `<details class="card" style="margin-top:8px;padding:12px 16px"><summary style="font-weight:800;cursor:pointer">${esc(q)}</summary><p style="margin:8px 0 0">${esc(a)}</p></details>`).join("")}`;
async function adoptCity(city, kind, waitUntil) {
  if (!AREA[city] || !["狗", "貓"].includes(kind)) return notFound();
  const canonical = `${SITE}adopt/${encodeURIComponent(city)}/${encodeURIComponent(kind)}`;
  let all = [];
  try { all = await moaAdopt(kind, waitUntil); } catch (_) { return down(canonical); }
  const list = all.filter((a) => cityOf(a) === city).sort((a, b) => (pic(b.album_file) ? 1 : 0) - (pic(a.album_file) ? 1 : 0));
  const shelters = [...new Set(list.map((a) => a.shelter_name || a.animal_place).filter(Boolean))];
  const alt = /^臺/.test(city) ? city.replace(/^臺/, "台").replace(/[市縣]$/, "") : city.replace(/[市縣]$/, "");   // 大家搜尋多半打「台北」「高雄」
  const title = `${alt}${spWord(kind)}領養・免費認養${kind}｜${city}收容所 ${list.length} 隻待領養（每日更新）｜${NAME}`;
  const desc = `${alt}領養${kind}、免費認養${spWord(kind)}：${city}${shelters.length ? "（" + shelters.slice(0, 3).join("、") + "）" : ""}目前有 ${list.length} 隻${sp(kind)}等待領養，資料每天更新。看照片、品種、性別、收容所電話與地址，領養不用買。`.slice(0, 160);
  const other = kind === "狗" ? "貓" : "狗";
  const bm = new Map(); for (const x of list) { const b = breedOf(x); if (b) bm.set(b, (bm.get(b) || 0) + 1); }
  const mixN = list.filter((x) => !breedOf(x)).length;
  const breeds = [...bm.entries()].sort((x, y) => y[1] - x[1]).slice(0, 12);
  const breedHTML = list.length ? `<h2>${esc(city)}收容所現在有哪些${spWord(kind)}</h2><p>${mixN ? `米克斯（混種）${mixN} 隻` : ""}${breeds.length ? `${mixN ? "，" : ""}品種${sp(kind)}：` + breeds.map(([b, n]) => `<a href="${SITE}adopt/b/${encodeURIComponent(b)}">${esc(b)}</a> ${n} 隻`).join("、") : ""}。米克斯健康、親人又好照顧，很適合第一次養${sp(kind)}的家庭。</p>` : "";
  const rh = await rehomesIn(city, kind);
  const rhHTML = `<h2>${esc(city)}民眾送養的${spWord(kind)}</h2>${rh.length ? `<div class="grid">${rh.map((r) => { const ph = (r.photos || [])[0]; return `<a class="it" href="${SITE}rehome/${r.id}">${ph && /^https:\/\//.test(ph) ? `<img loading="lazy" src="${esc(ph.replace(/\.jpg$/, "_t.jpg"))}" alt="${esc(`${city}送養的${sp(kind)}「${r.name}」`)}">` : ""}<b>${esc(r.name)}</b><small>${esc([SEX[r.sex === "male" ? "M" : r.sex === "female" ? "F" : ""], r.age_text, r.breed, r.district].filter(Boolean).join("・"))}</small></a>`; }).join("")}</div>` : `<p>目前${esc(city)}還沒有民眾刊登送養的${sp(kind)}。</p>`}<p class="tip">民眾送養由送養人親自挑選領養人，聊過、見過面才交換電話；領養紀錄都會留著，大家一起把關。<a href="${SITE}rehome/">看全部民眾送養</a>・<a href="${SITE}g/adopt-rehome-how">民眾送養怎麼領養</a></p>`;
  const guideHTML = `<h2>領養前可以先看</h2><p><a href="${SITE}g/adopt-shelter-how">收容所領養流程：要帶什麼、要不要錢</a>・<a href="${SITE}g/where-to-adopt">去哪裡領養狗貓？收容所、民眾送養、中途比較</a>・<a href="${SITE}g/adopt-rehome-how">民眾送養怎麼領養</a>・<a href="${SITE}g/adopt-prep">新手領養準備清單</a></p>`;
  const body = `<h1>${esc(city)}待領養的${spWord(kind)}<small style="display:block;font-size:.55em;font-weight:600;opacity:.75">${esc(alt)}${spWord(kind)}領養・免費認養</small></h1><p class="meta">${esc(desc)}</p>
${list.length ? `<div class="grid">${list.slice(0, 300).map(itemHTML).join("")}</div>` : `<p>目前${esc(city)}收容所沒有開放領養的${sp(kind)}。</p>`}
<p class="tip">想領養之前，先打電話給收容所確認毛孩還在，說出收容編號；帶身分證去，現場會有簡單的評估。</p>
${JOIN}
<a class="btn ghost" href="${SITE}adopt/${encodeURIComponent(city)}/${encodeURIComponent(other)}">看${esc(city)}待領養的${spWord(other)}</a>
${breedHTML}
${rhHTML}
${faqHTML(city, kind)}
${guideHTML}
${(() => { let ss = []; try { ss = shelterList(all).filter((x) => x.city === city); } catch (_) {} return ss.length ? `<h2>${esc(city)}的收容所</h2><nav class="cities">${ss.map((x) => `<a href="${shelterLink(x)}">${esc(x.name)}</a>`).join("")}</nav>` : ""; })()}
<h2>其他縣市的${spWord(kind)}</h2>${cityNav(kind)}`;
  const jsonld = { "@context": "https://schema.org", "@graph": [
    { "@type": "CollectionPage", name: `${city}待領養的${spWord(kind)}`, url: canonical, isPartOf: { "@type": "WebSite", name: NAME, url: SITE } },
    { "@type": "FAQPage", mainEntity: FAQ(city, kind).map(([q, a]) => ({ "@type": "Question", name: q, acceptedAnswer: { "@type": "Answer", text: a } })) }] };
  return resp(shell({ title, desc, canonical, image: list[0] && list[0].album_file, body, jsonld }));
}

async function adoptOne(id, waitUntil) {
  if (!/^\d{1,12}$/.test(id)) return notFound();
  let a = null;
  try { const [d, c] = await Promise.all([moaAdopt("狗", waitUntil), moaAdopt("貓", waitUntil)]); a = d.concat(c).find((x) => String(x.animal_id) === id) || null; }
  catch (_) { return down(`${SITE}adopt/a/${id}`); }
  if (!a) return gone();
  const city = cityOf(a), shelter = a.shelter_name || a.animal_place || "", ph = pic(a.album_file);
  const title = `【待領養】${label(a)}${a.animal_sex && SEX[a.animal_sex] ? "（" + SEX[a.animal_sex] + "）" : ""}｜${city}${shelter && shelter !== city ? "・" + shelter : ""}｜${NAME}`;
  const desc = [`${city}${shelter}待領養的${look(a) || spWord(a.animal_kind)}`, a.animal_subid ? `收容編號 ${a.animal_subid}` : "", String(a.animal_remark || "").trim().slice(0, 60), "領養前請先打電話給收容所確認。"].filter(Boolean).join("。").slice(0, 160);
  const tel = String(a.shelter_tel || "").replace(/[^\d#+-]/g, "");
  const rows = [["品種", a.animal_Variety], ["性別", SEX[a.animal_sex]], ["體型", SIZE[a.animal_bodytype]], ["毛色", a.animal_colour], ["年紀", AGE[a.animal_age]],
    ["結紮", a.animal_sterilization === "T" ? "已結紮" : a.animal_sterilization === "F" ? "未結紮" : ""], ["收容編號", a.animal_subid], ["發現地點", a.animal_foundplace],
    ["收容所", shelter], ["地址", a.shelter_address], ["開放領養", String(a.animal_opendate || "").replace(/-/g, "/")]].filter(([, v]) => v && String(v).trim());
  const body = `<span class="badge">待領養</span><h1>${esc(label(a))}</h1>
<p class="meta">📍 ${esc(city)}　${esc(shelter)}</p>
<div class="hero">${ph ? `<img class="ph" src="${esc(ph)}" alt="${esc(label(a))}的照片">` : ""}
<div><div class="card"><dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${esc(String(v).trim())}</dd>`).join("")}</dl>
${a.animal_remark ? `<p style="margin:12px 0 0">${esc(String(a.animal_remark).trim())}</p>` : ""}</div>
${tel ? `<a class="btn" href="tel:${esc(tel)}">打電話給收容所（${esc(a.shelter_tel)}）</a>` : ""}
<a class="btn ghost" href="${SITE}#/adopt/${encodeURIComponent(id)}">在汪喵回家收藏、分享這隻（免費）</a>
<p class="tip">先打電話確認毛孩還在，說出收容編號${a.animal_subid ? " " + esc(a.animal_subid) : ""}；帶身分證去，現場會有簡單的評估。</p></div></div>
${share(`${SITE}adopt/a/${id}`, "分享給可能想領養的朋友，毛孩就多一次被看見的機會。")}
${/^\d+$/.test(String(a.animal_shelter_pkid || "")) ? `<a class="btn ghost" href="${SITE}adopt/s/${a.animal_shelter_pkid}">${esc(shelter)}還有哪些毛孩在等家</a>` : ""}
<h2>${esc(city)}還有更多${spWord(a.animal_kind)}在等家</h2><a class="btn ghost" href="${SITE}adopt/${encodeURIComponent(city)}/${encodeURIComponent(sp(a.animal_kind))}">看${esc(city)}所有待領養的${spWord(a.animal_kind)}</a>`;
  const jsonld = { "@context": "https://schema.org", "@type": "WebPage", name: title, description: desc, url: `${SITE}adopt/a/${id}`, image: ph || undefined,
    breadcrumb: { "@type": "BreadcrumbList", itemListElement: [
      { "@type": "ListItem", position: 1, name: NAME, item: SITE },
      { "@type": "ListItem", position: 2, name: "待領養毛孩", item: `${SITE}adopt/` },
      { "@type": "ListItem", position: 3, name: `${city}${spWord(a.animal_kind)}`, item: `${SITE}adopt/${encodeURIComponent(city)}/${encodeURIComponent(sp(a.animal_kind))}` },
      { "@type": "ListItem", position: 4, name: label(a), item: `${SITE}adopt/a/${id}` }] } };
  return resp(shell({ title, desc, canonical: `${SITE}adopt/a/${id}`, image: ph, body, jsonld }));
}

// ---- 收容所、品種 ----
const MIX = /^(混種|米克斯|其他|不詳|未知)/;
const breedOf = (a) => { const v = String(a.animal_Variety || "").trim(); return v && !MIX.test(v) ? v : ""; };
function shelterList(all) { const m = new Map();
  for (const a of all) { const pk = String(a.animal_shelter_pkid || ""); if (!/^\d+$/.test(pk)) continue;
    const s = m.get(pk) || { pk, name: "", tel: "", addr: "", city: cityOf(a), dog: 0, cat: 0 };
    if (!s.name || (a.shelter_name && a.shelter_name.length > s.name.length)) s.name = a.shelter_name || a.animal_place || s.name;
    s.tel = s.tel || String(a.shelter_tel || "").trim(); s.addr = s.addr || String(a.shelter_address || "").trim();
    if (a.animal_kind === "貓") s.cat++; else s.dog++; m.set(pk, s); }
  return [...m.values()].filter((s) => s.name).sort((x, y) => y.dog + y.cat - x.dog - x.cat); }
function breeds(all) { const m = new Map();
  for (const a of all) { const b = breedOf(a); if (!b) continue; const k = (a.animal_kind === "貓" ? "貓" : "狗") + "|" + b; m.set(k, (m.get(k) || 0) + 1); }
  return [...m.entries()].filter(([, n]) => n >= 1).map(([k, n]) => ({ kind: k.split("|")[0], breed: k.split("|")[1], n })).sort((x, y) => y.n - x.n); }
const shelterLink = (s) => `${SITE}adopt/s/${s.pk}`;
const breedLink = (b) => `${SITE}adopt/b/${encodeURIComponent(b)}`;
const share = (url, text) => `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><a class="btn ghost" style="flex:1;margin:0" target="_blank" rel="noopener" href="https://social-plugins.line.me/lineit/share?url=${encodeURIComponent(url)}">分享到 LINE</a><a class="btn ghost" style="flex:1;margin:0" target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}">分享到 Facebook</a></div><p class="meta" style="margin-top:6px;font-size:13px">${esc(text)}</p>`;
async function loadAll(waitUntil) { const [d, c] = await Promise.all([moaAdopt("狗", waitUntil), moaAdopt("貓", waitUntil)]); return d.concat(c); }

async function adoptShelterIndex(waitUntil) {
  const canonical = `${SITE}adopt/s/`;
  let all = [];
  try { all = await loadAll(waitUntil); } catch (_) { return down(canonical); }
  const ss = shelterList(all);
  const title = `全台動物收容所、動物之家一覽｜各縣市收容所電話、地址、待領養數量｜${NAME}`;
  const desc = `全台 ${ss.length} 間公立動物收容所、動物之家、流浪動物中途之家的電話與地址，依縣市整理。毛孩走失要打去哪一間、想領養狗狗貓咪去哪裡看，這裡一次查。資料每天更新。`.slice(0, 160);
  const by = CITIES.map((c) => [c, ss.filter((s) => s.city === c)]).filter(([, l]) => l.length);
  const body = `<h1>全台動物收容所、動物之家一覽</h1><p class="meta">${esc(`全台 ${ss.length} 間公立收容所的電話、地址和目前待領養的狗貓數量，依縣市整理，每天更新。`)}</p>
<p class="tip">毛孩走失了？請先打電話給走失地點所在縣市的收容所，問有沒有新收到；被路人送進收容所的狗貓，飼主常常不知道。<a href="${SITE}g/shelter-search">怎麼查收容所</a></p>
<nav class="cities">${by.map(([c]) => `<a href="#${encodeURIComponent(c)}">${c}</a>`).join("")}</nav>
${by.map(([c, l]) => `<h2 id="${encodeURIComponent(c)}">${c}動物收容所</h2>${l.map((s) => { const tel = s.tel.replace(/[^\d#+-]/g, "");
  return `<div class="card" style="margin-top:8px"><b><a href="${shelterLink(s)}">${esc(s.name)}</a></b><dl style="margin-top:6px">${s.tel ? `<dt>電話</dt><dd><a href="tel:${esc(tel)}">${esc(s.tel)}</a></dd>` : ""}${s.addr ? `<dt>地址</dt><dd>${esc(s.addr)}</dd>` : ""}<dt>待領養</dt><dd>狗 ${s.dog} 隻、貓 ${s.cat} 隻</dd></dl></div>`; }).join("")}
<p><a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent("狗")}">${c}待領養的狗狗</a>・<a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent("貓")}">${c}待領養的貓咪</a>・<a href="${SITE}l/${encodeURIComponent(c)}">${c}走失的毛孩</a></p>`).join("")}
<p class="meta" style="margin-top:18px;font-size:14px">資料來源：農業部動物認領養開放資料。這裡只列出目前有開放認養動物的收容所；開放時間各所不同，出發前請先打電話確認。</p>
<a class="btn" href="${SITE}#/new">我的毛孩走失了，免費登記協尋（每天自動比對收容所）</a>`;
  const jsonld = [{ "@context": "https://schema.org", "@type": "ItemList", name: "全台動物收容所", numberOfItems: ss.length, itemListElement: ss.slice(0, 100).map((s, i) => ({ "@type": "ListItem", position: i + 1, url: shelterLink(s), name: s.name })) },
    { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [{ "@type": "ListItem", position: 1, name: NAME, item: SITE }, { "@type": "ListItem", position: 2, name: "領養", item: `${SITE}adopt/` }, { "@type": "ListItem", position: 3, name: "動物收容所一覽", item: canonical }] }];
  return resp(shell({ title, desc, canonical, body, jsonld }));
}

async function adoptShelter(pk, waitUntil) {
  if (!/^\d{1,4}$/.test(pk)) return notFound();
  const canonical = `${SITE}adopt/s/${pk}`;
  let all = [];
  try { all = await loadAll(waitUntil); } catch (_) { return down(canonical); }
  const s = shelterList(all).find((x) => x.pk === pk);
  if (!s) return notFound();
  const list = all.filter((a) => String(a.animal_shelter_pkid) === pk).sort((a, b) => (pic(b.album_file) ? 1 : 0) - (pic(a.album_file) ? 1 : 0));
  const tel = s.tel.replace(/[^\d#+-]/g, "");
  // 大家常用的叫法：臺→台；「臺中市動物之家后里園區」→「台中后里動物之家」
  const aka = [...new Set([s.name.replace(/臺/g, "台"), s.name.replace(/^(臺|台)?(.{1,2})[市縣](.*?)動物之家(.+?)園區$/, (m, a, c, x, d) => `${a ? "台" : ""}${c}${d}動物之家`)])].filter((x) => x && x !== s.name);
  const title = `${s.name}${aka[0] ? `（${aka[aka.length - 1]}）` : ""}｜電話、地址、領養｜待領養狗 ${s.dog} 隻、貓 ${s.cat} 隻${s.name.includes(s.city.slice(0, 2)) ? "" : "（" + s.city + "）"}｜${NAME}`;
  const desc = `${aka.length ? aka.join("、") + "：" : ""}${s.name}（${s.city}）目前有 ${s.dog} 隻狗、${s.cat} 隻貓開放領養。${s.tel ? "電話 " + s.tel + "。" : ""}${s.addr ? "地址 " + s.addr + "。" : ""}看照片、品種、收容編號。`.slice(0, 160);
  const map = s.addr ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(s.name + " " + s.addr)}` : "";
  const body = `<h1>${esc(s.name)}</h1><p class="meta">${esc(s.city)}・待領養狗狗 ${s.dog} 隻、貓咪 ${s.cat} 隻</p>
<div class="card"><dl>${s.tel ? `<dt>電話</dt><dd><a href="tel:${esc(tel)}">${esc(s.tel)}</a></dd>` : ""}${s.addr ? `<dt>地址</dt><dd>${map ? `<a target="_blank" rel="noopener" href="${esc(map)}">${esc(s.addr)}</a>` : esc(s.addr)}</dd>` : ""}</dl>
<p class="meta" style="margin:10px 0 0;font-size:14px">開放時間和領養流程各所不同，出發前請先打電話確認。毛孩走失時，也請打電話問這裡有沒有新收到。</p></div>
${list.length ? `<div class="grid">${list.slice(0, 400).map(itemHTML).join("")}</div>` : ""}
${JOIN}
${list.length > 400 ? `<a class="btn ghost" href="${SITE}#/adopt">看全部 ${list.length} 隻（汪喵回家領養頁）</a>` : ""}
<a class="btn ghost" href="${SITE}adopt/${encodeURIComponent(s.city)}/${encodeURIComponent("狗")}">${esc(s.city)}所有待領養的狗狗</a>
<a class="btn ghost" href="${SITE}adopt/${encodeURIComponent(s.city)}/${encodeURIComponent("貓")}">${esc(s.city)}所有待領養的貓咪</a>
<a class="btn ghost" href="${SITE}adopt/s/">全台動物收容所一覽（電話、地址）</a>`;
  const jsonld = { "@context": "https://schema.org", "@type": "AnimalShelter", name: s.name, telephone: s.tel || undefined, address: s.addr || undefined, url: canonical, areaServed: s.city };
  return resp(shell({ title, desc, canonical, image: list[0] && list[0].album_file, body, jsonld }));
}

const BFAQ = (b, kind, n) => [
  [`哪裡可以領養${b}？`, `全台公立收容所目前登記有 ${n} 隻${b}等待領養，這一頁每天更新。點進每一隻可以看到照片、性別、體型和收容所的電話地址，先打電話確認還在，再帶身分證過去。`],
  [`領養${b}要錢嗎？`, `公立收容所領養本身通常不收費，比購買省很多。依各縣市規定，可能要負擔晶片、寵物登記或狂犬病疫苗的費用，也有縣市提供免費或補助。`],
  [`收容所為什麼會有${b}？`, `品種${sp(kind)}也會走失或被棄養，被送進收容所後過了公告期沒有人認領，就會開放領養。收容所的品種是工作人員目測登記的，實際以現場看到的為準。`],
  [`現在沒有我想要的${b}怎麼辦？`, `收容所每天都有新的毛孩進來，可以把這一頁加到書籤常回來看，或到汪喵回家的領養頁用品種、年齡、縣市篩選。`]];

// 收容所「目前剛好沒有」的常見品種：頁面照樣保留（不回 404），改列相似品種和最新待領養的毛孩。
// Google 已經把這些頁面排在前面（例：曼赤肯免費認養、豹貓領養），點進來看到找不到會被降排名。
const KNOWN_CAT = ["曼赤肯","豹貓","孟加拉豹貓","蘇格蘭摺耳貓","折耳貓","金吉拉","挪威森林貓","斯芬克斯貓","無毛貓","布偶貓","布偶貓(長毛)","阿比西尼亞貓","德文捲毛貓","英國短毛貓","英國長毛貓","美國短毛貓","美國長毛貓","波斯貓","緬因貓","俄羅斯藍貓","暹羅貓","異國短毛貓(加菲貓)","異國長毛貓(加菲貓)","喜馬拉雅貓","喜馬拉雅貓(短毛)","短毛家貓","賓士貓"];
const KNOWN_DOG = ["柴犬","貴賓犬","玩具貴賓犬","迷你貴賓犬","標準貴賓犬","比特犬","瑪爾濟斯犬","馬爾濟斯","臘腸犬","長毛臘腸","威爾斯柯基犬","法國鬥牛犬","博美犬","吉娃娃犬","米格魯犬","約克夏","哈士奇(西伯利亞雪橇犬)","台灣犬","日本狐狸犬","美國惡霸犬","比熊犬","迷你雪納瑞","雪納瑞","大型雪納瑞","德國狼犬(德國牧羊犬)","拉不拉多犬","黃金獵犬","傑克羅素梗","巴哥犬","西高地白梗","蝴蝶犬","鬆獅犬","波士頓梗","惠比特犬","拳師犬","高山犬","阿根廷杜告犬","卡斯羅","秋田犬","薩摩耶犬","邊境牧羊犬","喜樂蒂牧羊犬","西施犬","北京犬","拉薩犬","可卡犬","杜賓犬","迷你品(迷你杜賓)","大丹犬","聖伯納犬","伯恩山犬","羅威那犬","沙皮狗","鬥牛梗","牛頭梗","澳洲牧羊犬","大白熊","獒犬","西藏獒犬","日本狆","泰國脊背犬(泰皇犬)"];
const KNOWN = new Map([...KNOWN_DOG.map((b) => [b, "狗"]), ...KNOWN_CAT.map((b) => [b, "貓"])]);
export const KNOWN_BREEDS = () => [...KNOWN.keys()];
async function noneBreed(b, kind, all, canonical) {
  const same = breeds(all).filter((x) => x.kind === kind).slice(0, 30);
  const fresh = all.filter((a) => (a.animal_kind === "貓" ? "貓" : "狗") === kind && pic(a.album_file))
    .sort((x, y) => String(y.animal_opendate || "").localeCompare(String(x.animal_opendate || ""))).slice(0, 24);
  const title = `${b}領養・免費認養｜全台收容所${b}與相似品種・每日更新｜${NAME}`;
  const desc = `想領養${b}？全台公立收容所今天沒有登記為${b}的${spWord(kind)}，收容所每天都有新的毛孩進來。先看看其他正在等家的品種${spWord(kind)}，這一頁每天更新。`.slice(0, 160);
  const faq = BFAQ(b, kind, 0).slice(1);
  const body = `<h1>${esc(b)}領養｜全台收容所的${esc(b)}</h1><p class="meta">${esc(desc)}</p>
<p class="tip">今天全台公立收容所沒有登記為「${esc(b)}」的${spWord(kind)}。收容所每天都有新公告，可以把這一頁加到書籤常回來看；品種是工作人員目測登記的，長得像的也可能登記成其他品種或米克斯。</p>
${same.length ? `<h2>現在有的品種${spWord(kind)}</h2><nav class="cities">${same.map((x) => `<a href="${breedLink(x.breed)}">${esc(x.breed)}（${x.n}）</a>`).join("")}</nav>` : ""}
${fresh.length ? `<h2>最新等待領養的${spWord(kind)}</h2><div class="grid">${fresh.map(itemHTML).join("")}</div>` : ""}
${JOIN}
<h2>${esc(b)}領養常見問題</h2>${faq.map(([q, a]) => `<details class="card" style="margin-top:8px;padding:12px 16px"><summary style="font-weight:800;cursor:pointer">${esc(q)}</summary><p style="margin:8px 0 0">${esc(a)}</p></details>`).join("")}
<a class="btn ghost" href="${SITE}adopt/b/">看全部品種</a><a class="btn ghost" href="${SITE}adopt/">依縣市找領養</a>`;
  const jsonld = { "@context": "https://schema.org", "@graph": [
    { "@type": "CollectionPage", name: `${b}領養`, url: canonical, isPartOf: { "@type": "WebSite", name: NAME, url: SITE } },
    { "@type": "BreadcrumbList", itemListElement: [{ "@type": "ListItem", position: 1, name: "領養", item: `${SITE}adopt/` }, { "@type": "ListItem", position: 2, name: "依品種", item: `${SITE}adopt/b/` }, { "@type": "ListItem", position: 3, name: `${b}領養`, item: canonical }] }] };
  return resp(shell({ title, desc, canonical, body, jsonld }), 200, 1800);
}
async function adoptBreed(b, waitUntil) {
  const canonical = `${SITE}adopt/b/${encodeURIComponent(b)}`;
  let all = [];
  try { all = await loadAll(waitUntil); } catch (_) { return down(canonical); }
  const list = all.filter((a) => breedOf(a) === b).sort((x, y) => (pic(y.album_file) ? 1 : 0) - (pic(x.album_file) ? 1 : 0));
  if (list.length < 1) return KNOWN.has(b) ? noneBreed(b, KNOWN.get(b), all, canonical) : notFound();
  const kind = list[0].animal_kind === "貓" ? "貓" : "狗";
  const byCity = {}; list.forEach((a) => { const c = cityOf(a); if (c) byCity[c] = (byCity[c] || 0) + 1; });
  const cities = Object.entries(byCity).sort((x, y) => y[1] - x[1]);
  const title = `${b}領養｜全台收容所 ${list.length} 隻${b}待領養・免費認養・每日更新｜${NAME}`;
  const aka = /犬$/.test(b) ? `（${b.replace(/犬$/, "狗")}）` : "";
  const desc = `想領養${b}${aka}？全台公立收容所目前有 ${list.length} 隻${b}等待領養（${cities.slice(0, 4).map(([c, n]) => c + " " + n + " 隻").join("、")}）。看照片、性別、收容所電話，領養代替購買。`.slice(0, 160);
  const same = breeds(all).filter((x) => x.breed !== b && x.kind === kind).slice(0, 30);
  const faq = BFAQ(b, kind, list.length);
  const body = `<h1>${esc(b)}領養｜全台待領養的${esc(b)}</h1><p class="meta">${esc(desc)}</p>
<div class="grid">${list.slice(0, 300).map(itemHTML).join("")}</div>
<p class="tip">收容所的品種是工作人員目測登記的，實際以現場看到的為準。想領養前先打電話確認毛孩還在。</p>
${cities.length ? `<h2>各縣市的${esc(b)}</h2><nav class="cities">${cities.map(([c, n]) => `<a href="${SITE}adopt/${encodeURIComponent(c)}/${encodeURIComponent(kind)}">${esc(c)} ${n} 隻</a>`).join("")}</nav>` : ""}
${JOIN}
<h2>${esc(b)}領養常見問題</h2>${faq.map(([q, a]) => `<details class="card" style="margin-top:8px;padding:12px 16px"><summary style="font-weight:800;cursor:pointer">${esc(q)}</summary><p style="margin:8px 0 0">${esc(a)}</p></details>`).join("")}
<h2>其他${spWord(kind)}品種</h2><nav class="cities">${same.map((x) => `<a href="${breedLink(x.breed)}">${esc(x.breed)}（${x.n}）</a>`).join("")}</nav>
<a class="btn ghost" href="${SITE}adopt/b/">看全部品種</a>`;
  const jsonld = { "@context": "https://schema.org", "@graph": [
    { "@type": "CollectionPage", name: `${b}領養`, url: canonical, isPartOf: { "@type": "WebSite", name: NAME, url: SITE } },
    { "@type": "BreadcrumbList", itemListElement: [{ "@type": "ListItem", position: 1, name: "領養", item: `${SITE}adopt/` }, { "@type": "ListItem", position: 2, name: "依品種", item: `${SITE}adopt/b/` }, { "@type": "ListItem", position: 3, name: `${b}領養`, item: canonical }] },
    { "@type": "FAQPage", mainEntity: faq.map(([q, a]) => ({ "@type": "Question", name: q, acceptedAnswer: { "@type": "Answer", text: a } })) }] };
  return resp(shell({ title, desc, canonical, image: list[0] && list[0].album_file, body, jsonld }));
}
async function adoptBreedIndex(waitUntil) {
  const canonical = `${SITE}adopt/b/`;
  let all = [];
  try { all = await loadAll(waitUntil); } catch (_) { return down(canonical); }
  const bs = breeds(all), dogs = bs.filter((x) => x.kind === "狗"), cats = bs.filter((x) => x.kind === "貓");
  const title = `品種狗、品種貓領養｜全台收容所 ${bs.length} 種品種待領養｜${NAME}`;
  const desc = `貴賓、柴犬、約克夏、法鬥、波斯貓…全台公立收容所目前有 ${dogs.length} 種品種狗、${cats.length} 種品種貓等待領養。依品種看照片與收容所電話，每天更新。`.slice(0, 160);
  const nav = (l) => `<nav class="cities">${l.map((x) => `<a href="${breedLink(x.breed)}">${esc(x.breed)}領養（${x.n}）</a>`).join("")}</nav>`;
  const body = `<h1>依品種找領養：品種狗、品種貓</h1><p class="meta">${esc(desc)}</p>
<h2>品種狗領養</h2>${nav(dogs)}<h2>品種貓領養</h2>${nav(cats)}
<p class="tip">收容所的品種是工作人員目測登記的；米克斯（混種）數量最多，請到各縣市頁面看。</p>
${JOIN}<a class="btn ghost" href="${SITE}adopt/">依縣市找領養</a>`;
  return resp(shell({ title, desc, canonical, body }));
}

// sitemap 用：所有待領養毛孩與縣市頁的網址
export async function adoptUrls(waitUntil) {
  const [d, c] = await Promise.all([moaAdopt("狗", waitUntil), moaAdopt("貓", waitUntil)]);
  const all = d.concat(c);
  return { animals: all.map((a) => ({ id: String(a.animal_id), t: String(a.animal_opendate || a.animal_createtime || "").replace(/\//g, "-").slice(0, 10) })),
    shelters: shelterList(all).map((x) => x.pk), breeds: [...new Set([...breeds(all).map((x) => x.breed), ...KNOWN.keys()])] };
}

// 縣市走失頁（lib/seo.js）用：這個縣市的收容所（名稱、電話、地址）。農業部資料讀太久就先不顯示
let SHELTERS = null;   // { t, list }：全台收容所清單，跟著 MEM 一起 10 分鐘更新一次
export async function cityShelters(city, waitUntil, ms = 3500) {
  try {
    if (!SHELTERS || Date.now() - SHELTERS.t > MEM_MS) {
      const all = await Promise.race([loadAll(waitUntil), new Promise((_, no) => setTimeout(() => no(new Error("slow")), ms))]);
      SHELTERS = { t: Date.now(), list: shelterList(all) };
    }
    return SHELTERS.list.filter((s) => s.city === city).slice(0, 8);
  } catch (_) { return []; }
}

// 統計頁（lib/stats.js）用：全台待領養數量，依縣市、狗貓、年齡、結紮整理
export async function adoptStats(waitUntil) {
  const [d, c] = await Promise.all([moaAdopt("狗", waitUntil), moaAdopt("貓", waitUntil)]);
  const byCity = {}; for (const x of CITIES) byCity[x] = { dog: 0, cat: 0 };
  const tally = (list, k) => { for (const a of list) { const ct = cityOf(a); if (ct && byCity[ct]) byCity[ct][k]++; } };
  tally(d, "dog"); tally(c, "cat");
  const all = d.concat(c);
  const wk = Date.now() - 7 * 86400e3;
  const recent = all.filter((a) => { const t = Date.parse(String(a.animal_opendate || a.animal_createtime || "").replace(/\//g, "-")); return t && t >= wk; }).length;
  const child = all.filter((a) => a.animal_age === "CHILD").length;
  const ster = all.filter((a) => a.animal_sterilization === "T").length;
  return { dog: d.length, cat: c.length, total: all.length, byCity, recent7: recent, child, ster, shelters: shelterList(all).length };
}
