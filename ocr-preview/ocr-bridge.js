(function(){
'use strict';
const rawState=()=>localStorage.getItem(STORE);
const safeBridgeError=message=>{const err=Error(message);err.safeOcrMessage=message;return err;};
let revision,lockedPool;
function guardOpen(){
 return guardWriteEntry('edit');
}
function isCurrent(){
 try{return !recoveryRequired&&!sharedGitHubOrigin&&stableStorage&&hasWebLocks&&revision===rawState();}
 catch(_){return false;}
}
function choices(target){
 if(recoveryRequired||sharedGitHubOrigin||!stableStorage||!hasWebLocks)throw safeBridgeError('Saving is unavailable on this origin, browser, or while recovering data.');
 revision=rawState();
 let stored=null;
 if(revision!==null){
  try{stored=JSON.parse(revision);}
  catch(_){throw safeBridgeError('Saved data could not be read. Close this review and reload the app.');}
 }
 if(stored&&JSON.stringify(stored)!==JSON.stringify(data))throw safeBridgeError('The saved data changed. Close this review and reload the app.');
 lockedPool=target?data.quotas.find(q=>q.id===target):null;
 if(target&&!lockedPool)throw safeBridgeError('This quota is no longer available.');
 return copy({target:lockedPool?.id||'',plans:data.subs.filter(s=>!lockedPool||s.id===lockedPool.subId)
  .map(s=>({id:s.id,provider:s.provider,plan:s.plan,account:planAccountText(s),cancelDate:s.cancelDate})),
  pools:data.quotas.filter(q=>!lockedPool||q.id===lockedPool.id)
  .map(({id,subId,model,scope,window,used,nextReset})=>({id,subId,model,scope,window,used,nextReset}))});
}
const exactReset=value=>/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)&&parseBD(value);
const dateOnly=value=>/^\d{4}-\d{2}-\d{2}$/.test(value)&&parseBD(value)?.dateOnly===true;
async function apply({plan,updates,grants,cancellation,stillOwned=null}){
 if(stillOwned&&!stillOwned())return {cancelled:true};
 if(recoveryRequired||sharedGitHubOrigin||!stableStorage||!hasWebLocks)throw safeBridgeError('Saving is unavailable on this origin, browser, or while recovering data.');
 if(revision!==rawState())throw safeBridgeError('The saved data changed. Close this review and reload the app.');
 if(lockedPool&&(plan!==lockedPool.subId||updates.some(row=>row.id!==lockedPool.id)||grants.length||cancellation))
  throw safeBridgeError('This review can only update the selected quota.');
 const snap=JSON.stringify(data),next=copy(data),subscription=next.subs.find(s=>s.id===plan);
 if(!subscription)throw safeBridgeError('Choose the account from this screenshot.');
 if(new Set(updates.map(r=>r.id)).size!==updates.length)throw safeBridgeError('Choose each target quota once.');
 let count=0;
 for(const row of updates){
  const pool=next.quotas.find(r=>r.id===row.id&&r.subId===plan);
  if(!pool)throw safeBridgeError('Each quota must belong to the account you selected.');
  if(row.remaining!==''&&!/^\d+(?:\.\d{1,2})?$/.test(row.remaining))throw safeBridgeError('Use a remaining percentage from 0 to 100.');
  if(row.remaining!==''&&(Number(row.remaining)<0||Number(row.remaining)>100))throw safeBridgeError('Use a remaining percentage from 0 to 100.');
  if(row.reset&&!exactReset(row.reset))throw safeBridgeError('Enter a complete Asia/Dhaka reset date and time.');
  if(!row.remaining&&!row.reset)continue;
  if(row.remaining!==''){
   const used=String(Number((100-Number(row.remaining)).toFixed(2)));
   pool.used=used;
   recordUsage(pool,'screenshot');
   count++;
  }
  if(row.reset&&pool.nextReset!==row.reset.replace('T',' ')){
   const nextStr=row.reset.replace('T',' '),prevR=parseBD(pool.nextReset),newR=parseBD(nextStr),nowMs=Date.now(),dayStr=today();
   const prevPassed=Boolean(prevR&&(prevR.dateOnly?prevR.ymd<dayStr:prevR.ms<=nowMs));
   const newFuture=Boolean(newR&&(newR.dateOnly?newR.ymd>=dayStr:newR.ms>nowMs));
   if(row.remaining===''&&prevPassed&&newFuture)delete pool.usageReading;
   pool.nextReset=nextStr;count++;
  }
 }
 if(cancellation){
  if(!dateOnly(cancellation))throw safeBridgeError('Enter the subscription cancellation date.');
  if(subscription.cancelDate!==cancellation){subscription.cancelDate=cancellation;count++;}
 }
 const occurrences=new Map();
 for(const date of grants){
  if(!dateOnly(date))throw safeBridgeError('Enter a full-reset expiry date.');
  const i=(occurrences.get(date)||0)+1;
  occurrences.set(date,i);
  const id='ocr-grant:'+plan+':'+date+':'+i;
  if(next.milestones.some(m=>m.id===id))continue;
  next.milestones.push({id,title:'Full reset '+i+' · '+subscription.provider+' / '+subscription.plan,date,kind:'quota-target',note:'Expiry reviewed from screenshot; expiry time unknown.'});
  count++;
 }
 if(!count)return {unchanged:true};
 if(stillOwned&&!stillOwned())return {cancelled:true};
 const ok=await commitLocked(next,stillOwned,snap);
 if(stillOwned&&!stillOwned())return {cancelled:true};
 if(!ok){
  if(lastCommitStatus==='unverified')throw safeBridgeError('Save could not be read back to verify. Browser storage may hold the new data; export a backup and reload to check.');
  throw safeBridgeError('Could not save. The app kept the previous data.');
 }
 try{revision=rawState();}catch(_){}
 return {unchanged:false};
}
function openOverlay(dialog){
 if(overlayMode)return false;
 dialog.showModal();
 history.pushState({quotaOverlay:'ocr'},'',location.href);
 overlayMode='ocr';
 return true;
}
function closeOverlay(){if(overlayMode==='ocr')releaseOverlay();}
function fromEditor(target,launch){
 if(!guardOpen())return;
 if(editor?.quick&&editor.id===target)closeSheet(()=>launch(target));
}
window.quotaOcrReview={guardOpen,isCurrent,choices,apply,openOverlay,closeOverlay,fromEditor};
})();
