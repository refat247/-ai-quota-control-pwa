(function(){
'use strict';
const rawState=()=>localStorage.getItem(STORE);
let revision,lockedPool;
function choices(target){
 revision=rawState();
 const stored=revision===null?null:JSON.parse(revision);
 if(stored&&JSON.stringify(stored)!==JSON.stringify(data))throw Error('The saved data changed. Close this review and reload the app.');
 lockedPool=target?data.quotas.find(q=>q.id===target):null;
 if(target&&!lockedPool)throw Error('This quota is no longer available.');
 return copy({target:lockedPool?.id||'',plans:data.subs.filter(s=>!lockedPool||s.id===lockedPool.subId)
  .map(({id,provider,plan,emails,cancelDate})=>({id,provider,plan,account:emails,cancelDate})),
  pools:data.quotas.filter(q=>!lockedPool||q.id===lockedPool.id)
  .map(({id,subId,model,window,used,nextReset})=>({id,subId,model,window,used,nextReset}))});
}
const exactReset=value=>/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)&&parseBD(value);
const dateOnly=value=>/^\d{4}-\d{2}-\d{2}$/.test(value)&&parseBD(value)?.dateOnly===true;
function apply({plan,updates,grants,cancellation}){
 if(recoveryRequired||sharedGitHubOrigin||!stableStorage)throw Error('Saving is unavailable on this origin or while recovering data.');
 if(revision!==rawState())throw Error('The saved data changed. Close this review and reload the app.');
 if(lockedPool&&(plan!==lockedPool.subId||updates.some(row=>row.id!==lockedPool.id)||grants.length||cancellation))
  throw Error('This review can only update the selected quota.');
 const next=copy(data),subscription=next.subs.find(s=>s.id===plan);
 if(!subscription)throw Error('Choose the account from this screenshot.');
 if(new Set(updates.map(r=>r.id)).size!==updates.length)throw Error('Choose each target quota once.');
 let count=0;
 for(const row of updates){
  const pool=next.quotas.find(r=>r.id===row.id&&r.subId===plan);
  if(!pool)throw Error('Each quota must belong to the account you selected.');
  if(row.remaining!==''&&!/^\d+(?:\.\d{1,2})?$/.test(row.remaining))throw Error('Use a remaining percentage from 0 to 100.');
  if(row.remaining!==''&&(Number(row.remaining)<0||Number(row.remaining)>100))throw Error('Use a remaining percentage from 0 to 100.');
  if(row.reset&&!exactReset(row.reset))throw Error('Enter a complete Asia/Dhaka reset date and time.');
  if(!row.remaining&&!row.reset)continue;
  if(row.remaining!==''){
   const used=String(Number((100-Number(row.remaining)).toFixed(2)));
   pool.used=used;
   recordUsage(pool,'screenshot');
   count++;
  }
  if(row.reset&&pool.nextReset!==row.reset.replace('T',' ')){pool.nextReset=row.reset.replace('T',' ');count++;}
 }
 if(cancellation){
  if(!dateOnly(cancellation))throw Error('Enter the subscription cancellation date.');
  if(subscription.cancelDate!==cancellation){subscription.cancelDate=cancellation;count++;}
 }
 const occurrences=new Map();
 for(const date of grants){
  if(!dateOnly(date))throw Error('Enter a full-reset expiry date.');
  const i=(occurrences.get(date)||0)+1;
  occurrences.set(date,i);
  const id='ocr-grant:'+plan+':'+date+':'+i;
  if(next.milestones.some(m=>m.id===id))continue;
  next.milestones.push({id,title:'Full reset '+i+' · '+subscription.provider+' / '+subscription.plan,date,kind:'quota-target',note:'Expiry reviewed from screenshot; expiry time unknown.'});
  count++;
 }
 if(!count)return {unchanged:true};
 if(!commit(next))throw Error('Could not save. The app kept the previous data.');
 revision=rawState();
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
 if(editor?.quick&&editor.id===target)closeSheet(()=>launch(target));
}
window.quotaOcrReview={choices,apply,openOverlay,closeOverlay,fromEditor};
})();
