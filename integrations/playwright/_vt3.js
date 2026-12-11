const {chromium}=require('./node_modules/playwright-core');
const http=require('http'), fs=require('fs'), path=require('path');
const root='/root/Claude-Workspace/ferrule/site';
const MIME={'.css':'text/css','.js':'application/javascript','.svg':'image/svg+xml','.png':'image/png'};
const srv=http.createServer((q,s)=>{
  let rel=q.url.split('?')[0].replace(/^\/Ferrule/,'');
  let p=path.join(root, rel || '/');
  if (p.endsWith('/')) p += 'index.html';
  fs.readFile(p,(e,d)=>{
    if(e){ s.writeHead(404); s.end('nf'); return; }
    s.writeHead(200,{'Content-Type':MIME[path.extname(p)]||'text/html'}); s.end(d);
  });
}).listen(8785, async ()=>{
  try {
    const b=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
    const pg=await b.newPage({viewport:{width:1280,height:900}});
    await pg.goto('http://127.0.0.1:8785/Ferrule/',{waitUntil:'networkidle'});
    const caps=await pg.evaluate(()=>({svt:typeof document.startViewTransition,
      name:CSS.supports('view-transition-name: nav-active'),
      nav:document.querySelectorAll('.nav a').length,
      cur:(document.querySelector('.nav a[aria-current]')||{}).textContent}));
    console.log('caps:', JSON.stringify(caps));
    await pg.click('.nav a[href$="method/"]');
    await pg.waitForLoadState('networkidle');
    const after=await pg.evaluate(()=>({url:location.pathname,
      cur:(document.querySelector('.nav a[aria-current]')||{}).textContent,
      after:getComputedStyle(document.querySelector('.nav a[aria-current]'),'::after').transform}));
    console.log('after:', JSON.stringify(after));
    await b.close();
  } catch(e){ console.log('ERR', e.message.split('\n')[0]); }
  srv.close();
});
