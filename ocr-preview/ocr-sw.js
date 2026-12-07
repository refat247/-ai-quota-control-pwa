const CACHE='ai-quota-shell-ocr-candidate-v1';
const FILES=/* CACHED_ASSETS */[];
const scope=self.registration.scope;
const urls=new Set(FILES.map(path=>new URL(path,scope).href));

self.addEventListener('install',event=>{
 event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll([...urls])).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET'||!urls.has(request.url))return;
 event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(request.url))||fetch(request)));
});
