// 汪喵回家 service worker（快取名稱由 build.sh 依網站版本自動填入）
// 只快取網站外殼，讓離線時也能打開；資料（Supabase）一律走網路，不快取。
const CACHE = 'wanghome-v3.17.0';
// 不放 './index.html'：Cloudflare 會把 /index.html 轉址到 /，快取到轉址回應會讓離線開不起來
const SHELL = ['./', './manifest.webmanifest', './icon.svg', './icon-192.png', './icon-512.png', './duo.webp', './vendor/supabase-js-2.118.0.js'];
// 地圖程式（Leaflet）第一次用到地圖時才下載並快取；檔名含版本號，放在不隨發版清除的快取裡
const VENDOR = 'wanghome-vendor';

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== VENDOR).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;           // CDN、Supabase、地圖圖磚不處理
  const scope = new URL(self.registration.scope).pathname;
  const isShell = url.pathname === scope || url.pathname === scope + 'index.html';
  if (req.mode === 'navigate' && !isShell) return;      // 分享頁（/s/、/f/）等直接走網路，不覆蓋快取
  if (isShell && req.mode === 'navigate') {
    // 打開網站：有存過就先用手機裡的版本（秒開），同時在背景下載最新版存起來；
    // 有新版時網頁會自己發現（version.json）並重新整理，所以不會一直停在舊版
    const net = fetch(req).then(r => { if (r.ok && r.type === 'basic' && !r.redirected) { const c = r.clone(); return caches.open(CACHE).then(x => x.put('./', c)).then(() => r); } return r; });
    e.waitUntil(net.catch(() => {}));
    e.respondWith(caches.match('./').then(c => c || net).catch(() => net));
    return;
  }
  if (isShell) {
    // 網頁（不是打開頁面的請求，例如檢查新版）：先拿最新版，失敗才用快取；只快取正常回應
    e.respondWith(fetch(req).then(r => { if (r.ok && r.type === 'basic' && !r.redirected) { const c = r.clone(); return caches.open(CACHE).then(x => x.put('./', c)).then(() => r, () => r); }
      // 主機暫時出錯（5xx）：有快取就先用快取版本
      if (r.status >= 500) return caches.match('./').then(c => c || r); return r; })
      .catch(() => caches.match('./')));
    return;
  }
  if (url.pathname === scope + 'walk.js' || url.pathname === scope + 'walk.css') {
    // 散步冒險的程式：先拿最新版，沒網路時用上次存的（散步途中訊號不好也能打開）
    const key = scope + url.pathname.slice(scope.length);
    e.respondWith(fetch(req).then(r => { if (r.ok && r.type === 'basic') { const c = r.clone(); caches.open(CACHE).then(x => x.put(key, c)); } return r; }).catch(() => caches.match(key).then(c => c || Response.error())));
    return;
  }
  if (url.pathname.startsWith(scope + 'vendor/')) {
    e.respondWith(caches.match(req).then(r => r || fetch(req).then(res => { if (res.ok && res.type === 'basic') { const c = res.clone(); caches.open(VENDOR).then(x => x.put(req, c)); } return res; })));
    return;
  }
  e.respondWith(caches.match(req).then(r => r || fetch(req)));
});
