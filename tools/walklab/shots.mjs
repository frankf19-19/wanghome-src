// 散步冒險畫面截圖（模擬登入＋假資料，地圖用真的）：node tools/walklab/shots.mjs（先 bash build.sh）
import {chromium,devices} from 'playwright';import http from 'http';import fs from 'fs';import path from 'path';
const root=path.join(process.cwd(),'dist');const srv=http.createServer((q,r)=>{let p=decodeURIComponent(q.url.split('?')[0]);if(p.endsWith('/'))p+='index.html';const f=path.join(root,p);fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'content-type':{'.js':'text/javascript','.css':'text/css','.html':'text/html','.webp':'image/webp','.png':'image/png','.json':'application/json','.svg':'image/svg+xml'}[ext]||'application/octet-stream'});r.end(d)})}).listen(8765);
const th=process.env.TH||'b',O='shots/';fs.mkdirSync(O,{recursive:true});
const b64=o=>Buffer.from(JSON.stringify(o)).toString('base64url');const UID='11111111-2222-3333-4444-555555555555',PID='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee';
const jwt=b64({alg:'HS256'})+'.'+b64({sub:UID,role:'authenticated',aud:'authenticated',exp:Math.floor(Date.now()/1000)+7200})+'.s';
const user={id:UID,aud:'authenticated',role:'authenticated',email:'t@wm.test',app_metadata:{provider:'email'},user_metadata:{},created_at:'2026-01-01'};
const sess={access_token:jwt,token_type:'bearer',expires_in:7200,expires_at:Math.floor(Date.now()/1000)+7200,refresh_token:'r',user};
const now=new Date().toISOString(),LAT=25.0300,LNG=121.5330;const today=new Date(Date.now()+8*3600e3).toISOString().slice(0,10);
const pet={id:PID,owner_id:UID,name:'豆豆',species:'dog',sex:'male',breed:'柴犬',colour:'黃',art:null,photos:[],features:''};
const walks=[...Array(9)].map((_,i)=>({walked_on:new Date(Date.now()-i*86400e3).toISOString().slice(0,10),minutes:30+i*3,moods:['happy'],km:1.2+i*0.3,loot:{bone:3,ball:2,star:i%3?0:1},route:null,spots:null,note:i?null:'今天在公園遇到柴犬',photo:null,weather:{t:24,code:1},id:'w'+i,pet_id:PID,created_at:now}));
const R={is_admin:true,walk_board:[{pet_id:PID,name:'豆豆',species:'dog',breed:'柴犬',colour:'黃',art:null,owner_name:'我',mine:true,km:5.2,days:4,minutes:150,today:true,cells:86},{pet_id:'p9',name:'Lucky',species:'dog',breed:'黃金獵犬',colour:'金',art:null,owner_name:'小明',mine:false,km:7.8,days:5,minutes:220,today:false,cells:41}],
 walk_inbox:{waves:[],gifts:[],gifts_left:3},walk_meet_active:[],walk_friend_pets:[],walk_my_notes:[],walk_nearby:[{user_id:'u3',pet_id:'p3',name:'麻糬',species:'dog',breed:'柯基',colour:'黃白',art:null,owner_name:'小華',dist:400,xp:350,friend:null,liked:false,has_card:true,waved:false}],walk_notes_near:[],
 walk_game:{ok:true,coins:320,bxp:80,gear:{rope:1,col1:0},eq:{weapon:'rope',collar:'col1'},sold:{},kills:{leaf:3,bubble:1},meta:{}}};
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']});
const c=await b.newContext({...devices['iPhone 13'],viewport:{width:390,height:844},locale:'zh-TW',geolocation:{latitude:LAT,longitude:LNG,accuracy:8},permissions:['geolocation']});
await c.addInitScript(()=>{try{localStorage.setItem('wm_walk_web','1');localStorage.setItem('wm_wk_share','1');localStorage.setItem('wm_walk_tut','2');localStorage.setItem('wm_wk_parks_aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',JSON.stringify([['a','大安森林公園','park',12,'2026-11-01','2026-12-02'],['b','民榮公園','park',6,'2026-11-10','2026-12-01'],['c','華山大草原狗狗公園','dog_park',2,'2026-11-20','2026-11-28'],['d','青年公園遊樂場','playground',1,'2026-12-01','2026-12-01'],['e','大湖公園','park',3,'2026-11-15','2026-11-30'],['f','雙溪河濱公園','park',1,'2026-12-02','2026-12-02'],['g','櫻花步道','park',4,'2026-11-11','2026-11-29']]))}catch(_){}});
await c.route(/supabase\.co/,async x=>{const rq=x.request(),u=rq.url(),a=rq.headers()['accept']||'';const J=(o,s=200)=>x.fulfill({status:s,contentType:'application/json',body:JSON.stringify(o)});
 if(/\/auth\/v1\//.test(u)){if(/\/user/.test(u))return J(user);return J(sess)}
 const rp=u.match(/rpc\/([a-z_]+)/);if(rp)return J(R[rp[1]]!==undefined?R[rp[1]]:null);
 if(/\/pets\?/.test(u))return J(a.includes('object')?pet:[pet]);
 if(/profiles/.test(u))return J(a.includes('object')?{id:UID,username:'tester',display_name:'測試員'}:[{id:UID,username:'tester'}]);
 if(/pet_walks/.test(u))return J(walks);if(/pet_walk_ext/.test(u))return J(a.includes('object')?null:[]);
 if(/pet_game/.test(u))return J(a.includes('object')?{pet_id:PID,coins:320,bxp:80,gear:{rope:1,col1:0},eq:{weapon:'rope',collar:'col1'},sold:{},kills:{leaf:3},meta:{}}:[]);
 if(/storage\/v1/.test(u))return x.fulfill({status:404,body:''});
 return J(a.includes('object')?null:[])});
const p=await c.newPage();const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message.slice(0,200)));p.on('console',m=>{if(m.type()==='error'&&!/Failed to load|net::ERR|404/.test(m.text()))errs.push('CON '+m.text().slice(0,160))});
const S=async n=>{await p.waitForTimeout(700);await p.screenshot({path:O+th+'-'+n+'.jpg',type:'jpeg',quality:70})};
await p.goto('http://localhost:8765/?v9='+th+'#/login?mode=login');await p.waitForTimeout(2000);
{const mb=await p.$('#btnMode');if(mb&&/密碼/.test(await mb.textContent()))await mb.click();await p.fill('#em','t@wm.test').catch(()=>{});await p.fill('#pw','x').catch(()=>{});await p.click('#btnGo').catch(()=>{});await p.waitForTimeout(2500)}
await p.goto('http://localhost:8765/?v9='+th+'#/pet/'+PID+'/walks');await p.waitForTimeout(5000);await S('01-home');
for(const t of ['diary','col','rank']){const e=await p.$(`.wkt [data-t="${t}"]`);if(e){await e.click();await p.waitForTimeout(1500);await S('02-tab-'+t)}}
{const e=await p.$('.wkt [data-t="col"]');if(e){await e.click();await p.waitForTimeout(800);await p.evaluate(()=>{const x=document.querySelector('.wk-stp');x&&x.scrollIntoView({block:'center'})});await S('02-stamps')}}
{const e=await p.$('.wkt [data-t="rank"]');if(e){await e.click();await p.waitForTimeout(1500);const b2=await p.$('[data-bm="ex"]');if(b2){await b2.click();await p.evaluate(()=>{const x=document.querySelector('#wkBoard');x&&x.scrollIntoView({block:'center'})});await S('02-board-ex')}}}
await p.goto('http://localhost:8765/?v9='+th+'#/pet/'+PID+'/walks/shop');await p.waitForTimeout(4000);await S('03-shop');
await p.goto('http://localhost:8765/?v9='+th+'#/pet/'+PID+'/walks/go');await p.waitForTimeout(9000);await S('04-go-start');
// 模擬往東北走 600 公尺
for(let i=1;i<=40;i++){await c.setGeolocation({latitude:LAT+i*0.00012,longitude:LNG+i*0.00008,accuracy:8});await p.evaluate(()=>{try{navigator.geolocation.getCurrentPosition(()=>{})}catch(_){}});await p.waitForTimeout(600)}
await p.waitForTimeout(4000);await S('05-go-walked');{const q=await p.$('#wgQ');if(q&&await q.isVisible()){await q.click();await S('05b-quest-open');await q.click()}}
await p.evaluate(()=>window.scrollTo(0,700));await S('06-go-scrolled');await p.evaluate(()=>window.scrollTo(0,0));
const st=await p.evaluate(()=>{try{return JSON.stringify({m:Math.round(WKL.m),items:(WKL.items||[]).length,mon:!!WKL.mon,pts:WKL.pts.length})}catch(e){return e.message}});console.log('state',st);
// 發現新公園卡片
const disc=await p.evaluate(()=>{try{const c=WKL.cur||WKL.pts[WKL.pts.length-1];WKL.osm=WKL.osm||{st:[]};WKL.osm.st=WKL.osm.st||[];WKL.osm.st.push({id:'t1',k:'park',n:'民榮公園',p:[c[0]+0.0002,c[1]]});for(let i=-3;i<=3;i++)for(let j=-3;j<=3;j++)WKL.cells&&WKL.cells.add((Math.round(c[0]/.0005)+i)+'_'+(Math.round(c[1]/.0005)+j));WKL._discT=0;wkDisc({name:'豆豆'},WKL.petId);return 'ok'}catch(e){return e.message}});await p.waitForTimeout(1500);await S('08-discover');console.log('state disc',disc);await p.waitForTimeout(5000);await S('09-explore');
// 叫出小怪對戰
const fought=await p.evaluate(()=>{try{if(!WKL.mon){const c=WKL.cur||WKL.pts[WKL.pts.length-1];WKL.mon={k:'frog',p:[c[0]+0.0001,c[1]],t:Date.now()}}WKL.fight=WKL.mon;WKL.onUi&&WKL.onUi();return 'ok'}catch(e){return e.message}});await p.waitForTimeout(3000);await S('07-fight');
await p.goto('http://localhost:8765/?v9='+th+'#/pet/'+PID+'/walks');await p.waitForTimeout(4000);
{const e=await p.$('.wkt [data-t="adv"]');if(e){await e.click();await p.waitForTimeout(1200)}}await p.evaluate(()=>{const x=document.querySelector('.wk-q');x&&x.scrollIntoView({block:'center'})});await S('08-quests');
const rs=await p.evaluate(()=>{try{sessionStorage.clear();walkResult({name:'豆豆',kind:'dog'},{at:Date.now(),km:2.35,minutes:45,ss:{k:3,nc:42,st:2,pf:1,c:85},loot:{bone:1,ball:2,stick:1}},location.hash.split('/')[2]);return 'ok'}catch(e){return e.message}});await p.waitForTimeout(2600);await S('09-result');
console.log('result',rs);console.log('fight',fought);console.log('errs',errs.join('\n'));await b.close();srv.close();
