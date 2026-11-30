import asyncio, json, os, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.async_api import async_playwright

PAGE = b'<!doctype html><title>offline probe</title><p id="probe">offline content</p>'
SW = b"self.addEventListener('install',e=>e.waitUntil(caches.open('probe').then(c=>c.add('/index.html')).then(()=>self.skipWaiting())));self.addEventListener('activate',e=>e.waitUntil(clients.claim()));self.addEventListener('fetch',e=>e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request))));"
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = SW if self.path=='/sw.js' else PAGE
        self.send_response(200); self.send_header('Content-Type','text/javascript' if self.path=='/sw.js' else 'text/html'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self,*a): pass
async def run(name):
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler); t=threading.Thread(target=server.serve_forever,daemon=True); t.start(); origin=f'http://127.0.0.1:{server.server_port}'
    out={'engine':name}; stopped=False
    try:
        with tempfile.TemporaryDirectory(prefix='ack-offline-probe-') as profile:
            async with async_playwright() as p:
                bt=getattr(p,name); kwargs={'headless':True,'executable_path':'/tmp/ack-offline-webkit-deps-ce4696/webkit-headless.sh'}
                if name=='chromium': kwargs['executable_path']='/usr/bin/chromium'
                c=await bt.launch_persistent_context(profile,**kwargs)
                try:
                    out['version']=c.browser.version
                    page=c.pages[0]; await page.goto(origin+'/index.html'); out['swSupport']=await page.evaluate("'serviceWorker' in navigator")
                    await page.evaluate("async()=>{await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; if (!navigator.serviceWorker.controller) await new Promise(r=>navigator.serviceWorker.addEventListener('controllerchange',r,{once:true}));}")
                    out['installed']=await page.evaluate('async()=>await caches.keys()')
                finally: await c.close()
                server.shutdown(); server.server_close(); stopped=True; t.join(2)
                c=await bt.launch_persistent_context(profile,offline=True,**kwargs)
                try:
                    page=c.pages[0]; await page.goto(origin+'/index.html',timeout=15000); out['cold']=await page.locator('#probe').inner_text(); out['cacheAfterRestart']=await page.evaluate('async()=>await caches.keys()')
                finally: await c.close()
    except Exception as e: out['error']=str(e)
    finally:
        if not stopped: server.shutdown(); server.server_close(); t.join(2)
    print(json.dumps(out),flush=True)
async def main():
    for name in ['webkit']: await run(name)
asyncio.run(main())
