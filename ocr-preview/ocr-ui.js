/* One on-device review flow for the original PWA. The worker never writes app data. */
(function(){
'use strict';
const BASE=new URL('ocr/',document.baseURI);
const modes=[6,11,11];
const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $=id=>document.getElementById(id);
let barcode=null,catalog=null,generation=0,saveToken=0,preview=null,returnFocusEl=null,activeWorker=null;
async function stopActiveWorker(){
 const w=activeWorker;activeWorker=null;
 if(w){try{await w.terminate();}catch(_){}}
}
const template=`
<dialog id="ocr-review" aria-labelledby="ocr-heading">
 <div class="ocr-top"><h2 id="ocr-heading">Scan quota screenshot</h2><button class="btn" id="ocr-close" type="button">Close</button></div>
 <p id="ocr-status" role="status" aria-live="polite" tabindex="-1"></p>
 <div class="ocr-content">
 <p class="help-note" id="ocr-intro"></p>
 <label>Screenshot <input id="ocr-file" type="file" accept="image/png,image/jpeg,image/webp"></label>
 <img id="ocr-image" alt="Selected screenshot" hidden>
 <div id="ocr-fields" hidden>
  <label>Account <select id="ocr-account"></select></label>
  <p id="ocr-plan-help" class="help-note"></p>
  <h3>Quota readings</h3><div id="ocr-quotas"></div><button id="ocr-add-quota" class="btn" type="button">Add a quota reading</button>
  <div id="ocr-plan-extras">
   <h3>Free-reset expiry</h3><div id="ocr-grants"></div><button id="ocr-add-grant" class="btn" type="button">Add a free reset</button>
   <h3>Subscription cancellation</h3><div id="ocr-expiry"></div>
  </div>
  <details id="ocr-text-wrap"><summary>Read text</summary><pre id="ocr-text"></pre></details>
  <label class="ocr-check"><input type="checkbox" id="ocr-confirm"> I checked these fields and the account against the screenshot.</label>
  <button class="btn primary" id="ocr-save" disabled type="button">Confirm &amp; save</button>
 </div>
 </div>
</dialog>`;

function stopPreview(){
 if(preview)URL.revokeObjectURL(preview);
 preview=null;
 $('ocr-image').removeAttribute('src');
 $('ocr-image').hidden=true;
}

function clear(){
 generation++;
 saveToken++;
 void stopActiveWorker();
 stopPreview();
 $('ocr-file').value='';
 $('ocr-fields').hidden=true;
 $('ocr-quotas').replaceChildren();
 $('ocr-grants').replaceChildren();
 $('ocr-text').textContent='';
 $('ocr-confirm').checked=false;
 $('ocr-save').disabled=true;
 $('ocr-status').textContent='';
 $('ocr-text-wrap').open=false;
 $('ocr-review').querySelector('.ocr-content').scrollTop=0;
}

function mount(){
 document.querySelectorAll('[data-ocr-entry]:empty').forEach(slot=>{
  const button=document.createElement('button');button.className='btn primary';
  button.type='button';button.className+=' ocr-launch';button.textContent='Scan screenshot';
  button.addEventListener('click',()=>{
   const target=slot.dataset.ocrEntry;
   if(target)window.quotaOcrReview.fromEditor(target,t=>open(t,button));
   else open(undefined,button);
  });
  slot.append(button);
 });
}

function safeStatusText(error,fallback){
 return error&&typeof error.safeOcrMessage==='string'?error.safeOcrMessage:fallback;
}
function open(target,opener=null){
 if($('ocr-review').open)return;
 if(window.quotaOcrReview.guardOpen&&!window.quotaOcrReview.guardOpen())return;
 returnFocusEl=opener||document.activeElement;
 clear();
 try{catalog=window.quotaOcrReview.choices(target);}
 catch(error){catalog=null;$('ocr-status').textContent=safeStatusText(error,'Saved data could not be opened. Close this review and reload the app.');}
 if(!window.quotaOcrReview.openOverlay($('ocr-review')))return;
 $('ocr-intro').textContent=catalog?.target?
  `Updating ${[catalog.plans[0]?.plan,catalog.plans[0]?.account,catalog.pools[0].model].filter(Boolean).join(' · ')}. Match the screenshot to this quota before saving. The image stays on this device.`:
  'Pick an image, check the suggestions, then choose the account and quota. The image stays on this device.';
 $('ocr-file').disabled=!catalog;
 if(catalog)$('ocr-file').focus();
}

function renderSuggestions(suggestions,text){
 $('ocr-account').innerHTML='<option value="">Choose account…</option>'+catalog.plans.map(p=>
  `<option value="${escape(p.id)}">${escape([p.provider,p.plan,p.account].filter(Boolean).join(' · '))}</option>`).join('');
 $('ocr-plan-help').textContent=catalog.plans.length?'Choose the account shown in the screenshot.':'Add the account and quota pools from Plans first.';
 $('ocr-quotas').replaceChildren();
 $('ocr-grants').replaceChildren();
 const locked=Boolean(catalog.target);
 $('ocr-account').disabled=locked;
 $('ocr-add-quota').hidden=locked;
 $('ocr-plan-extras').hidden=locked;
 if(locked){
  const pool=catalog.pools[0];
  $('ocr-account').value=pool.subId;
  $('ocr-plan-help').textContent='Check this account and quota against the screenshot.';
  const match=suggestions.rows.length===1?suggestions.rows[0]:null;
  const correctWindow=match&&(pool.window==='weekly'?/\bweekly\b/i.test(match.label):
   pool.window==='5h'?/\b5[- ]hour\b/i.test(match.label):false);
  addQuota(correctWindow?match:{label:'Enter the reading from this quota'});
 }else suggestions.rows.forEach(addQuota);
 suggestions.grants.forEach(addGrant);
 const expiry=locked?null:suggestions.cancellation;
 $('ocr-expiry').innerHTML=`<label>Date <input id="ocr-cancel-date" type="date" value="${escape(expiry?.year?expiry.date:'')}"></label>${expiry?`<p class="help-note">Read: ${escape(expiry.shown)}${expiry.year?'':' · year unverified'}</p>`:''}`;
 $('ocr-text').textContent=text;
 $('ocr-fields').hidden=false;
 $('ocr-confirm').checked=false;
 updateForm();
}

function addQuota(row={}){
 const frag=document.createElement('div');frag.className='ocr-field-row';
 frag.innerHTML=`<strong>${escape(row.label||'Additional quota')}</strong>
 <label>Target quota <select data-ocr-pool></select></label>
 <label>Remaining % <input data-ocr-percent type="number" min="0" max="100" step="0.01" placeholder="Unknown" value="${escape(row.remaining??'')}"></label>
 <label>Reset in Asia/Dhaka <input data-ocr-reset type="datetime-local" value="${escape(row.reset||'')}"></label>
 ${row.resetText?`<p class="help-note">Read: ${escape(row.resetText)}${row.reset?'':' · exact time unverified'}</p>`:''}`;
 $('ocr-quotas').append(frag);
 poolOptions(frag.querySelector('[data-ocr-pool]'));
}

function addGrant(value={}){
 const row=document.createElement('div');row.className='ocr-field-row';
 row.innerHTML=`<label>Full-reset expiry <input type="date" data-ocr-grant value="${escape(value.year?value.date:'')}"></label>
 ${value.shown?`<p class="help-note">Read: ${escape(value.shown)}${value.year?'':' · year unverified'}</p>`:''}`;
 $('ocr-grants').append(row);
}

function poolOptions(select){
 const plan=$('ocr-account').value,previous=select.value;
 const pools=plan?catalog.pools.filter(p=>p.subId===plan):[];
 select.innerHTML='<option value="">Skip / choose target…</option>'+pools.map(p=>{
  const mk=String(p.model||'').trim().toLowerCase();
  const same=pools.filter(x=>x.window===p.window&&String(x.model||'').trim().toLowerCase()===mk);
  let suffix='';
  if(same.length>1){
   const sc=String(p.scope||'').trim();
   const sameScope=same.filter(x=>String(x.scope||'').trim().toLowerCase()===sc.toLowerCase());
   suffix=sc&&sameScope.length===1?sc:sc?`${sc} #${sameScope.indexOf(p)+1}`:`Pool ${same.indexOf(p)+1}`;
  }
  const label=suffix?[p.model,p.window,suffix].join(' · '):p.model+' · '+p.window;
  return `<option value="${escape(p.id)}">${escape(label)}</option>`;
 }).join('');
 if(pools.some(p=>p.id===previous))select.value=previous;
 if(catalog.target){
  select.value=catalog.target;
  select.disabled=true;
 }
}
function updateForm(){
 $('ocr-save').disabled=!$('ocr-confirm').checked||!$('ocr-account').value;
}
function reviewedChange(){
 saveToken++;
 $('ocr-confirm').checked=false;
 updateForm();
}
async function save(){
 if(window.quotaOcrReview.isCurrent&&!window.quotaOcrReview.isCurrent()){
  announceSave('The saved data changed or saving is unavailable. Close this review and reload the app.');return;
 }
 const plan=$('ocr-account').value;
 if(!plan||!$('ocr-confirm').checked)return;
 const inputs=[...$('ocr-fields').querySelectorAll('input')];
 if(inputs.some(input=>!input.validity.valid)){
  const invalid=inputs.find(input=>!input.validity.valid);invalid.reportValidity();return;
 }
 const updates=[...$('ocr-quotas').children].map(row=>({
  id:row.querySelector('[data-ocr-pool]').value,remaining:row.querySelector('[data-ocr-percent]').value,
  reset:row.querySelector('[data-ocr-reset]').value
 })).filter(row=>row.id);
 const grants=catalog.target?[]:[...$('ocr-grants').querySelectorAll('input')].map(r=>r.value).filter(Boolean);
 const cancellation=catalog.target?'':$('ocr-cancel-date').value;
 if(!updates.some(row=>row.remaining||row.reset)&&!grants.length&&!cancellation){
  announceSave('Select a quota with a confirmed value or enter a verified date.');return;
 }
 const token=++saveToken;
 const stillOwned=()=>token===saveToken&&$('ocr-review').open;
 try{
  const result=await window.quotaOcrReview.apply({plan,updates,grants,cancellation,stillOwned});
  if(!stillOwned()||result?.cancelled)return;
  $('ocr-confirm').checked=false; updateForm();
  announceSave(result.unchanged?'These fields already match the saved record.':'Saved and verified in this browser.');
 }catch(error){
  if(!stillOwned())return;
  announceSave(safeStatusText(error,'Could not save. The app kept the previous data.'));
 }
}

function announceSave(message){
 const status=$('ocr-status');
 status.textContent=message;
 status.focus({preventScroll:true});
}

const safeOcrError=message=>{const err=Error(message);err.safeOcrMessage=message;return err;};
function loadEngine(){
 if(window.Tesseract)return Promise.resolve();
 if(!barcode)barcode=new Promise((resolve,reject)=>{
  const asset=document.createElement('script');
  asset.src=new URL('tesseract.min.js',BASE).href;
  asset.onload=resolve;asset.onerror=()=>reject(safeOcrError('OCR assets are unavailable.'));
  document.head.append(asset);
 }).catch(error=>{barcode=null;throw error;});
 return barcode;
}

function timeLimit(task,ms){
 let timer;
 return Promise.race([task,new Promise((_,reject)=>{
  timer=setTimeout(()=>reject(safeOcrError('The OCR pass did not finish in time.')),ms);
 })]).finally(()=>clearTimeout(timer));
}

async function readImageDimensions(file){
 if(!file||typeof file.slice!=='function')return null;
 const valid=d=>d&&Number.isInteger(d.width)&&Number.isInteger(d.height)&&d.width>0&&d.height>0?d:null;
 try{
  const buf=await file.slice(0,65536).arrayBuffer(),v=new DataView(buf),n=buf.byteLength;
  if(n>=24&&v.getUint32(0)===0x89504e47&&v.getUint32(4)===0x0d0a1a0a)return valid({width:v.getUint32(16),height:v.getUint32(20)});
  if(n>=30&&v.getUint32(0)===0x52494646&&v.getUint32(8)===0x57454250){
   const tag=v.getUint32(12);
   if(tag===0x56503858)return valid({width:(v.getUint8(24)|(v.getUint8(25)<<8)|(v.getUint8(26)<<16))+1,height:(v.getUint8(27)|(v.getUint8(28)<<8)|(v.getUint8(29)<<16))+1});
   if(tag===0x5650384c&&v.getUint8(20)===0x2f){const b=v.getUint32(21,true);return valid({width:(b&0x3fff)+1,height:((b>>14)&0x3fff)+1});}
   if(tag===0x56503820&&v.getUint8(23)===0x9d&&v.getUint8(24)===0x01&&v.getUint8(25)===0x2a)return valid({width:v.getUint16(26,true)&0x3fff,height:v.getUint16(28,true)&0x3fff});
  }
  if(n>=4&&v.getUint16(0)===0xffd8){
   const total=Number.isFinite(file.size)&&file.size>0?file.size:n;
   let pos=2;
   for(let hops=0;hops<128&&pos+4<=total;hops++){
    let b=buf,dv=v,off=pos,avail=n-pos;
    if(pos+16>n){
     b=await file.slice(pos,Math.min(total,pos+16)).arrayBuffer();
     dv=new DataView(b);off=0;avail=b.byteLength;
    }
    if(avail<2)break;
    let skip=0;
    while(skip<avail&&dv.getUint8(off+skip)===0xff)skip++;
    if(skip===avail){pos+=skip;continue;}
    if(skip===0)break;
    const m=dv.getUint8(off+skip);
    pos+=skip+1;
    if(m===0xd9||m===0xda)break;
    if(m===0x01||(m>=0xd0&&m<=0xd8))continue;
    let hdr=b,hdv=dv,hoff=off+skip+1,havail=avail-skip-1;
    if(havail<7&&pos+2<=total){
     hdr=await file.slice(pos,Math.min(total,pos+9)).arrayBuffer();
     hdv=new DataView(hdr);hoff=0;havail=hdr.byteLength;
    }
    if(havail<2)break;
    const len=hdv.getUint16(hoff);
    if(len<2||pos+len>total)break;
    if(m>=0xc0&&m<=0xcf&&m!==0xc4&&m!==0xc8&&m!==0xcc){
     if(len<7||havail<7)break;
     return valid({height:hdv.getUint16(hoff+3),width:hdv.getUint16(hoff+5)});
    }
    pos+=len;
   }
  }
 }catch(_){}
 return null;
}
async function scan(file){
 if(!catalog||!$('ocr-review').open)return;
 if(window.quotaOcrReview.isCurrent&&!window.quotaOcrReview.isCurrent()){
  $('ocr-status').textContent='The saved data changed or saving is unavailable. Close this review and reload the app.';
  $('ocr-file').value='';return;
 }
 const current=++generation;
 saveToken++;
 await stopActiveWorker();
 if(current!==generation)return;
 stopPreview();
 $('ocr-fields').hidden=true;
 $('ocr-confirm').checked=false;
 $('ocr-save').disabled=true;
 let bitmap,worker,canvas;
 try{
  if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>15*1024*1024)
   throw safeOcrError('Choose PNG, JPEG or WebP up to 15 MB.');
  $('ocr-status').textContent='Opening screenshot…';
  const dims=await readImageDimensions(file);
  if(current!==generation)return;
  if(!dims)throw safeOcrError('Could not verify screenshot dimensions safely. Choose a standard PNG, JPEG or WebP image.');
  if(dims.width*dims.height>25_000_000)throw safeOcrError('Screenshot is too large to scan safely.');
  bitmap=await createImageBitmap(file);
  if(current!==generation)return;
  if(bitmap.width*bitmap.height>25_000_000)throw safeOcrError('Screenshot is too large to scan safely.');
  preview=URL.createObjectURL(file); $('ocr-image').src=preview; $('ocr-image').hidden=false;
  $('ocr-status').textContent='Loading local OCR…';
  await timeLimit(loadEngine(),12000);
  if(current!==generation)return;
  const startup=window.Tesseract.createWorker('eng',1,{
   workerPath:new URL('worker.min.js',BASE).href,corePath:new URL('core/',BASE).href,langPath:new URL('lang/',BASE).href,
   gzip:true,workerBlobURL:false,cacheMethod:'none'
  });
  try{worker=await timeLimit(startup,18000);}
  catch(error){startup.then(late=>Promise.resolve(late.terminate()).catch(()=>{}),()=>{});throw error;}
  if(current!==generation){try{await worker.terminate();}catch(_){}worker=null;return;}
  activeWorker=worker;
  const passes=[];
  canvas=document.createElement('canvas');
  for(const [index,mode] of modes.entries()){
   if(current!==generation)return;
   $('ocr-status').textContent='Reading screenshot on this device… '+(passes.length+1)+'/'+modes.length;
   const scale=Math.min(index===2?0.85:1,1800/Math.max(bitmap.width,bitmap.height));
   canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
   const ctx=canvas.getContext('2d');ctx.filter=index===2?'grayscale(1) contrast(1.25)':'grayscale(1)';
   ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
   try{
    await timeLimit(worker.setParameters({tessedit_pageseg_mode:String(mode)}),6000);
    passes.push((await timeLimit(worker.recognize(canvas),15000)).data.text);
   }
   catch(error){if(!passes.length)throw error;break;}
  }
  if(current!==generation)return;
  renderSuggestions(window.quotaOcrEvidence.combine(passes),passes.join('\n———\n'));
  $('ocr-status').textContent='Read complete. Confirm the account and fields. Blank fields need verification.';
 }catch(error){
  if(current!==generation)return;
  $('ocr-status').textContent='OCR could not complete. '+safeStatusText(error,'Try another screenshot or enter values manually.');
  if(preview)renderSuggestions({rows:[],grants:[],cancellation:null},'');
 }finally{
  if(canvas)canvas.width=canvas.height=1;
  if(bitmap)bitmap.close();
  if(activeWorker===worker)activeWorker=null;
  if(worker){try{await worker.terminate();}catch(_){}}
  if(current===generation)$('ocr-file').value='';
 }
}

document.body.insertAdjacentHTML('beforeend',template);
$('ocr-close').addEventListener('click',()=>{saveToken++;generation++;void stopActiveWorker();window.quotaOcrReview.closeOverlay();});
$('ocr-review').addEventListener('cancel',event=>{
 event.preventDefault();
 saveToken++;generation++;void stopActiveWorker();
 window.quotaOcrReview.closeOverlay();
});
$('ocr-review').addEventListener('close',()=>{
 clear();
 mount();
 const target=returnFocusEl&&returnFocusEl.isConnected?returnFocusEl:document.querySelector('.ocr-launch');
 returnFocusEl=null;
 if(target)target.focus();
 else{const h=document.querySelector('#appview h1, #appview h2');if(h){if(!h.hasAttribute('tabindex'))h.setAttribute('tabindex','-1');h.focus({preventScroll:true});}}
});
$('ocr-file').addEventListener('change',e=>{if(e.target.files[0])void scan(e.target.files[0]).catch(()=>{});});
$('ocr-account').addEventListener('change',()=>{
 $('ocr-quotas').querySelectorAll('select').forEach(poolOptions);reviewedChange();
});
$('ocr-add-quota').addEventListener('click',()=>{addQuota();reviewedChange();});
$('ocr-add-grant').addEventListener('click',()=>{addGrant();reviewedChange();});
$('ocr-confirm').addEventListener('change',()=>{if(!$('ocr-confirm').checked)saveToken++;updateForm();});
$('ocr-fields').addEventListener('input',event=>{if(event.target.id!=='ocr-confirm')reviewedChange();});
$('ocr-save').addEventListener('click',save);
const ocrObserver=new MutationObserver(mount);
const ocrRoots=['appview','sheetFields'].map(id=>document.getElementById(id)).filter(Boolean);
(ocrRoots.length?ocrRoots:[document.body]).forEach(root=>ocrObserver.observe(root,{childList:true,subtree:true}));
mount();
})();
