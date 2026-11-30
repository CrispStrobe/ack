import asyncio, json, tempfile, threading, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.async_api import async_playwright
PAGE=b'<!doctype html><p id="probe">offline content</p>'
SW=b"self.addEventListener('install',e=>e.waitUntil(caches.open('probe').then(c=>c.add('/index.html')).then(()=>self.skipWaiting())));self.addEventListener('activate',e=>e.waitUntil(clients.claim()));self.addEventListener('fetch',e=>e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request))));"
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  self.server.requests.append(self.path); d=SW if self.path=='/sw.js' else PAGE; self.send_response(200); self.send_header('Content-Type','text/javascript' if self.path=='/sw.js' else 'text/html'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(d))); self.end_headers(); self.wfile.write(d)
 def log_message(self,*a):pass
async def main():
 s=ThreadingHTTPServer(('127.0.0.1',0),H); s.requests=[]; t=threading.Thread(target=s.serve_forever,daemon=True); t.start(); origin=f'http://127.0.0.1:{s.server_port}'
 try:
  with tempfile.TemporaryDirectory(prefix='ack-wk-persistence-') as profile:
   async with async_playwright() as p:
    bt=p.webkit; args={'headless':True,'executable_path':'/tmp/ack-offline-webkit-deps-ce4696/webkit-headless.sh'}
    c=await bt.launch_persistent_context(profile,**args)
    try:
     page=c.pages[0]; await page.goto(origin+'/index.html'); await page.evaluate("async()=>{localStorage.sentinel='persisted'; await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; if(!navigator.serviceWorker.controller) await new Promise(r=>navigator.serviceWorker.addEventListener('controllerchange',r,{once:true}));}")
     print(json.dumps({'before':await page.evaluate('async()=>({cache:await caches.keys(),regs:(await navigator.serviceWorker.getRegistrations()).map(r=>r.scope),local:localStorage.sentinel})')}),flush=True)
    finally:await c.close()
    print(json.dumps({'profileFiles':[os.path.relpath(os.path.join(d,f),profile) for d,_,fs in os.walk(profile) for f in fs]}),flush=True)
    c=await bt.launch_persistent_context(profile,**args)
    try:
     page=c.pages[0]; await page.goto(origin+'/index.html'); print(json.dumps({'after':await page.evaluate('async()=>({cache:await caches.keys(),regs:(await navigator.serviceWorker.getRegistrations()).map(r=>r.scope),local:localStorage.sentinel})'),'requests':s.requests}),flush=True)
     if not await page.evaluate('navigator.serviceWorker.controller !== null'):
      await page.evaluate("async()=>{await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; if(!navigator.serviceWorker.controller) await new Promise(r=>navigator.serviceWorker.addEventListener('controllerchange',r,{once:true}));}")
     await c.set_offline(True); await page.close(); s.shutdown(); s.server_close(); t.join(2)
     page=await c.new_page(); await page.goto(origin+'/index.html',timeout=10000); print(json.dumps({'sameBrowserOfflineNewPage':await page.locator('#probe').inner_text()}),flush=True)
    finally:await c.close()
 finally:
  if t.is_alive():s.shutdown();s.server_close();t.join(2)
asyncio.run(main())
