// Opens the app once, stops the server, then checks it still works. Needs playwright.
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'),assert=require('assert');
const root=path.resolve(__dirname,'../site'),type={html:'text/html',js:'text/javascript',json:'application/json',webmanifest:'application/manifest+json',png:'image/png',woff2:'font/woff2'};
let bump='';const sent=[];
const srv=http.createServer((q,r)=>{const u=q.url.split('?')[0],f=path.join(root,u==='/'?'index.html':u);sent.push(u);fs.readFile(f,(e,b)=>{if(u==='/sw.js'&&bump)b=Buffer.from(b.toString().replace(/right-exit-\w+/,'right-exit-'+bump));r.writeHead(e?404:200,{'content-type':type[f.split('.').pop()]||'text/plain'});r.end(b)})});
const listen=p=>new Promise(r=>srv.listen(p,'127.0.0.1',()=>r(srv.address().port)));
const stop=()=>new Promise(r=>{srv.close(r);srv.closeAllConnections()});
(async()=>{const port=await listen(0),u=`http://127.0.0.1:${port}/`,b=await chromium.launch();
try{const c=await b.newContext({viewport:{width:390,height:844}}),p=await c.newPage(),err=[];p.on('pageerror',e=>err.push(e.message));
 await p.goto(u);await p.waitForFunction(()=>document.getElementById('off').textContent==='Works offline');
 await p.screenshot({path:path.join(__dirname,'first.png')});
 await stop();await p.close();
 const q=await c.newPage();q.on('pageerror',e=>err.push(e.message));await q.goto(u+'?x=1');await q.waitForSelector('.sign');
 await q.waitForTimeout(800);
 await q.fill('#d','martinique');await q.press('#d','Enter');
 assert.match(await q.innerText('#out'),/back of the train[\s\S]*Broadway & W 32 St/i);
 await q.click('[data-t="R17SQ"]');assert.match(await q.innerText('#out'),/front of the train/i);
 const n=await q.evaluate(async()=>{const ix=await(await fetch('data/index.json')).json();let n=0;for(let k=0;k<ix.shards;k++)n+=Object.keys(await(await fetch(`data/st${String(k).padStart(2,'0')}.json`)).json()).length;return[n,ix.stations.length]});assert.equal(n[0],n[1]);
 assert(await q.evaluate(()=>document.fonts.check('16px Inter')&&[...document.fonts].some(f=>f.status==='loaded')));
 await q.screenshot({path:path.join(__dirname,'offline.png')});
 console.log('offline ok:',n[0],'stations with the server stopped');
 // an update replaces the old copy at the next launch, keeping what was typed
 bump='updated';await listen(port);await q.reload();await q.evaluate(()=>navigator.serviceWorker.getRegistration().then(r=>r.update()));
 await q.waitForFunction(()=>navigator.serviceWorker.getRegistration().then(r=>!!r.waiting));await q.close();
 let k;for(let i=0;i<20;i++){const z=await c.newPage();await z.goto(u);await z.waitForSelector('.sign');k=await z.evaluate(()=>caches.keys());const d=await z.inputValue('#d');await z.close();if(k.length===1&&k[0]==='right-exit-updated'){assert.match(d,/Martinique/);break}await new Promise(r=>setTimeout(r,200))}
 assert.deepEqual(k,['right-exit-updated']);assert.deepEqual(err,[]);console.log('update ok');
}finally{await b.close();srv.close();srv.closeAllConnections()}})().catch(e=>{console.error(e);process.exit(1)});
