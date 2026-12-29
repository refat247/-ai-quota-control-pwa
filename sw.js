const CACHE='ai-quota-shell-v3-6-3';
const ASSETS=['./','./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png'];
const scopePath=new URL(self.registration.scope).pathname;
function isAppDocument(url){return url.origin===self.location.origin&&(url.pathname===scopePath||url.pathname===scopePath+'index.html');}
self.addEventListener('install',event=>{event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',event=>{event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('ai-quota-shell-')&&key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',event=>{const req=event.request;if(req.method!=='GET')return;const url=new URL(req.url);if(url.origin!==self.location.origin)return;if(req.mode==='navigate'&&isAppDocument(url)){event.respondWith(fetch(req).then(res=>{if(res.ok){const c=res.clone();caches.open(CACHE).then(cache=>cache.put('./index.html',c))}return res}).catch(()=>caches.match('./index.html').then(v=>v||caches.match('./'))));return;}event.respondWith(caches.match(req).then(v=>v||fetch(req)))});