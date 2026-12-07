const CACHE_PREFIX='ai-quota-shell-ocr-candidate-';
const CACHE=CACHE_PREFIX+'__OCR_CACHE_REVISION__';
const FILES=/* CACHED_ASSETS */[];
const scope=self.registration.scope;
const urls=new Set(FILES.map(path=>new URL(path,scope).href));

self.addEventListener('install',event=>{
 event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll([...urls])).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
 event.waitUntil(caches.keys().then(keys=>Promise.all(
  keys.filter(key=>key.startsWith(CACHE_PREFIX)&&key!==CACHE).map(key=>caches.delete(key))
 )).then(()=>self.clients.claim()));
});
self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET'||!urls.has(request.url))return;
 event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(request.url))||fetch(request)));
});
