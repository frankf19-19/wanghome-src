import {chromium} from 'playwright';import http from 'http';import fs from 'fs';import path from 'path';
const root=process.cwd();const srv=http.createServer((q,r)=>{let p=decodeURIComponent(q.url.split('?')[0]);if(p.endsWith('/'))p+='index.html';const f=path.join(root,p);fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}const ext=path.extname(f);r.writeHead(200,{'content-type':{'.js':'text/javascript','.css':'text/css','.html':'text/html','.webp':'image/webp','.png':'image/png'}[ext]||'application/octet-stream'});r.end(d)})}).listen(8799);
const views=(process.env.VIEWS||'base:z=17;z16:z=16;z18:z=18').split(';').map(s=>s.split(':'));
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']});fs.mkdirSync('shots',{recursive:true});
for(const [n,qs] of views){const p=await b.newPage({viewport:{width:390,height:700},deviceScaleFactor:2});const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
  await p.goto('http://localhost:8799/tools/maplab/index.html?'+qs+'&extra='+(process.env.EXTRA||''));try{await p.waitForFunction(()=>document.title==='ready'||document.title.startsWith('err'),null,{timeout:60000})}catch(_){}
  const t=await p.title();await p.screenshot({path:`shots/map-${n}.jpg`,type:'jpeg',quality:80});console.log(n,t,errs.slice(0,3).join(' | '));await p.close()}
await b.close();srv.close();
