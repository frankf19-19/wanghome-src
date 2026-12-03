// 正式站檢查：所有頁面有沒有程式錯誤、登入頁三個登入按鈕會不會帶到正確的登入網站、Supabase 登入設定
import {chromium,devices} from 'playwright';import fs from 'fs';
const BASE='https://wangmiaotw.com/';const out=[];const P=s=>{out.push(s);console.log(s)};
const R=['#/','#/lost','#/seen','#/new','#/found/new?k=seen','#/photo','#/injured','#/adopt','#/rehome','#/pals','#/health','#/me','#/login','#/learn','#/fav','#/intake','#/about','#/privacy','#/terms','#/stats'];
const b=await chromium.launch();
for(const th of ['b','c'])for(const dv of ['m','d']){const errs=[];
  const c=await b.newContext(dv==='m'?{...devices['iPhone 13'],viewport:{width:390,height:844},locale:'zh-TW'}:{viewport:{width:1280,height:860},locale:'zh-TW'});
  const p=await c.newPage();p.on('pageerror',e=>errs.push(p.url().split('#')[1]+' PAGEERR '+e.message.slice(0,200)));
  p.on('console',m=>{if(m.type()==='error'&&!/Failed to load resource|net::ERR|google|gsi|FedCM|third-party/i.test(m.text()))errs.push(p.url().split('#')[1]+' CONSOLE '+m.text().slice(0,200))});
  await p.goto(BASE+'?v9='+th+'#/');await p.waitForTimeout(3000);
  // 第一個案件頁
  const cid=await p.$eval('a[href^="#/case/"]',a=>a.getAttribute('href')).catch(()=>null);
  for(const r of (cid?[...R,cid,cid.replace('#/case/','#/report/')]:R)){await p.evaluate(h=>location.hash=h,r);await p.waitForTimeout(1800);
    const t=await p.evaluate(()=>document.querySelector('#app')?.innerText.length||0);if(t<20)errs.push(r+' EMPTY');}
  await p.screenshot({path:`shots/lc_${th}${dv}_last.jpg`,type:'jpeg',quality:60});
  P(`[${th}${dv}] routes ${R.length+(cid?2:0)} errors ${errs.length}`);errs.forEach(e=>P('  '+e));await c.close()}
// 登入按鈕
for(const which of ['line','apple','google']){const c=await b.newContext({...devices['iPhone 13'],locale:'zh-TW'});const p=await c.newPage();
  const urls=[];c.on('page',np=>np.on('framenavigated',f=>urls.push(f.url())));p.on('framenavigated',f=>{if(f===p.mainFrame())urls.push(f.url())});
  p.on('request',r=>{const u=r.url();if(/line\.me|apple\.com|google\.com\/o\/oauth|accounts\.google|supabase\.co\/auth\/v1\/authorize/.test(u))urls.push(u)});
  await p.goto(BASE+'?v9=b#/login');await p.waitForTimeout(3000);
  const btn=await p.$(`[data-social=${which}]`);if(!btn){P(`login ${which}: 沒有按鈕`);await c.close();continue}
  if(which==='google'){const ifr=await p.$('iframe[src*="accounts.google.com"]');P(`login google: 按鈕 ${ifr?'Google 官方按鈕已載入':'一般按鈕'}`);}
  await btn.click({force:true}).catch(e=>P(which+' click err '+e.message));await p.waitForTimeout(5000);
  const hit=urls.map(u=>{try{return new URL(u).host+new URL(u).pathname}catch(_){return u}}).filter(u=>/line\.me|apple\.com|google\.com|supabase\.co\/auth/.test(u));
  P(`login ${which}: ${[...new Set(hit)].slice(0,4).join(' | ')||'(沒有跳轉) 目前網址 '+p.url()}`);
  await p.screenshot({path:`shots/lc_login_${which}.jpg`,type:'jpeg',quality:60}).catch(()=>{});await c.close()}
// Supabase 登入設定
const st=await fetch('https://nopyhfpaykkiieudvoko.supabase.co/auth/v1/settings',{headers:{apikey:'sb_publishable_WCeVQIAPH0UEEzhTwovqkg_lJ8Qjydb'}}).then(r=>r.json()).catch(e=>({err:String(e)}));
P('auth settings: email '+st.external?.email+' google '+st.external?.google+' apple '+st.external?.apple+' signup_disabled '+st.disable_signup+' autoconfirm '+st.mailer_autoconfirm);
const hz=await fetch('https://nopyhfpaykkiieudvoko.supabase.co/auth/v1/health',{headers:{apikey:'sb_publishable_WCeVQIAPH0UEEzhTwovqkg_lJ8Qjydb'}}).then(r=>r.status).catch(()=>0);P('auth health '+hz);
const mf=await fetch(BASE+'app-live/manifest.json?x='+Date.now()).then(r=>r.json()).catch(()=>({}));P('app-live '+mf.build+' files '+(mf.files||[]).length);
fs.writeFileSync('shots/live_check.txt',out.join('\n'));await b.close();
