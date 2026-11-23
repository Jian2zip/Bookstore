const { chromium } = require('playwright');
const fs=require('fs'), http=require('http'), path=require('path');
const dir=__dirname;
const types={'.html':'text/html','.js':'text/javascript','.woff2':'font/woff2','.json':'application/json'};
const srv=http.createServer((q,r)=>{const f=path.join(dir,decodeURIComponent(q.url.split('?')[0]));if(!f.startsWith(dir)||!fs.existsSync(f)){r.writeHead(404);return r.end();}r.writeHead(200,{'Content-Type':types[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r);});
(async()=>{
  await new Promise(r=>srv.listen(0,r));const port=srv.address().port;
  const tl=JSON.parse(fs.readFileSync(dir+'/timeline.json'));
  const mode=process.argv[2]; // "preview s1,s2" or "range a b"
  const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p=await b.newPage({viewport:{width:1080,height:1920}});
  p.on('console',m=>{if(m.type()==='error')console.log('PAGE',m.text());});p.on('pageerror',e=>console.log('PAGEERR',e.message));
  await p.goto(`http://127.0.0.1:${port}/scene3d.html`);await p.waitForFunction(()=>window.ready===true,null,{timeout:60000});
  await p.evaluate(tl=>setup(tl),tl);
  const save=async(i,file)=>{const d=await p.evaluate(i=>frame(i),i);fs.writeFileSync(file,Buffer.from(d.split(',')[1],'base64'));};
  if(mode==='preview'){for(const s of process.argv[3].split(',')){const t0=Date.now();await save(Math.round(+s*30),dir+'/p3_'+s+'.jpg');console.log(s,'ms',Date.now()-t0);}}
  else{const a=+process.argv[3],e=+process.argv[4];fs.mkdirSync(dir+'/frames',{recursive:true});
    for(let i=a;i<e;i++){const f=dir+'/frames/f'+String(i).padStart(5,'0')+'.jpg';if(fs.existsSync(f))continue;await save(i,f);if(i%100===0)console.log('frame',i);}}
  await b.close();srv.close();
})();
