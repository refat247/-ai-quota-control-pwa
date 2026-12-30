const LEGACY_PREFIX='ai-quota-shell-ocr-candidate-';
const CACHE_PREFIX='ai-quota-shell-ocr-__OCR_CACHE_CHANNEL__-';
const CACHE=CACHE_PREFIX+'__OCR_CACHE_REVISION__';
const FILES=/* CACHED_ASSETS */[];
const scope=self.registration.scope;
const urls=new Set(FILES.map(path=>new URL(path,scope).href));

self.addEventListener('install',event=>{
 event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll([...urls])).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
 event.waitUntil(caches.keys().then(keys=>Promise.all(
  keys.filter(key=>key!==CACHE&&(key.startsWith(CACHE_PREFIX)||key.startsWith(LEGACY_PREFIX))).map(key=>caches.delete(key))
 )).then(()=>self.clients.claim()));
});
const appUrl=new URL('./',scope).href;
const indexUrl=new URL('./index.html',scope).href;
const scopePath=new URL(scope).pathname;
function isAppDocument(url){
 return url.origin===self.location.origin&&(url.pathname===scopePath||url.pathname===scopePath+'index.html');
}
self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET')return;
 const reqUrl=new URL(request.url);
 if(isAppDocument(reqUrl)){
  if(request.mode==='navigate'){
   event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(appUrl))||(await cache.match(indexUrl))||fetch(request)));
   return;
  }
  event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(appUrl))||(await cache.match(indexUrl))||fetch(request)));
  return;
 }
 if(!urls.has(request.url))return;
 event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(request.url))||fetch(request)));
});
