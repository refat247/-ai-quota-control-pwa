// Executable oracle for the use-before pace states (review 7). SYNTHETIC data only.
// The reference below is written from the frozen rules (R2, the early OVER-USE floor, owner decision D7), not from
// the app code. It works in whole minutes and tenths of a percent with integer arithmetic, so every threshold is
// exact; the app must land on the same side of every threshold, minute by minute.
'use strict';
const fs=require('node:fs'),as=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const pb=html.match(/function parseBD\(s\)\{[^\n]*\n/),blk=html.match(/\/\*USE-BEFORE-START\*\/([\s\S]*?)\/\*USE-BEFORE-END\*\//);
as.ok(pb&&blk,'use-before block missing');
const U=new Function(pb[0]+blk[1]+';return {ubPace,ubPaceState,ubCreditInfo,ubBoardRows,ubMergeResets,parseBD,ubValidResets,ubSetOwn:typeof ubSetOwn==="function"?ubSetOwn:null};')();
const MIN=60000,H=60*MIN,D=24*H;

// u10: used in tenths of a percent (0..1000). w, r, e: window length, time to reset, time to the usable end
// (verified access end or the pool's own expiry, null if none), all in whole minutes, with 0 < r <= w.
function oracle(u10,w,r,e){
 const sp=w-r,capped=e!==null&&e>0&&e<r,left=capped?e:r;
 const noProj=sp<=0;
 // Projection p: uncapped used/elapsed = u*w/sp; capped, the usage reached by the end at this pace = u*(sp+e)/sp.
 const num=capped?u10*(sp+e):u10*w,den=sp; // p = num/(10*den) percent
 const pGT100=!noProj&&num>1000*den,pGE100=!noProj&&num>=1000*den,pLT60=!noProj&&num<600*den;
 const trusted=!noProj&&(10*sp>=w||u10>=250);
 if(trusted&&u10>=100&&pGT100)return 'over';
 if(!capped&&trusted&&2*sp>=w&&pLT60)return 'under';
 // D7: share left (1000-u10)/1000 vs time left left/w (left <= w here): 40%+ left and at least 25 points more.
 const usesAll=noProj?u10>0:pGE100;
 if((capped||!trusted)&&left<=48*60&&1000-u10>=400&&(1000-u10)*w-1000*left>=250*w&&!usesAll)return 'under';
 return 'ok';
}
const app=(u10,w,r,e)=>{const now=Date.UTC(2026,11,12,10,0);const p=U.ubPace(u10/10,now+r*MIN,w*MIN,now,e===null?null:now+e*MIN);const s=U.ubPaceState(u10/10,p);return s?s.state:'ok';};

// Grid: 5h (credit pools), 24h, 48h and weekly windows; every minute of the first and last 4 hours, every 7 minutes
// between; usable ends from 30 minutes to 100 hours, around 48h and the review cases; usage around each threshold.
const USED=[0,5,10,50,99,100,101,112,150,200,249,250,251,300,400,500,599,600,601,700,900,999,1000];
const ENDS=[null,30,60,61,120,333,360,648,720,1440,2160,2879,2880,2881,3600,4320,5040,6000];
let checked=0;const bad=[];
for(const w of [300,1440,2880,10080]){
 const rs=new Set();
 for(let r=1;r<=w;r++)if(r<=240||r>=w-240||r%7===0)rs.add(r);
 for(const r of rs)for(const e of ENDS)for(const u of USED){
  const want=oracle(u,w,r,e),got=app(u,w,r,e);checked++;
  if(want!==got&&bad.length<12)bad.push({w,r,e,usedPct:u/10,want,got});
 }
}
// Exact float edges from review 7 (T5): gap exactly 25 points must be UNDER; projection exactly 100% never UNDER.
for(const [u,w,r,e] of [[300,1440,1080,648],[112,1440,1398,333]]){const want=oracle(u,w,r,e),got=app(u,w,r,e);checked++;if(want!==got)bad.push({w,r,e,usedPct:u/10,want,got});}
as.deepEqual(bad,[],'pace state differs from the D7 oracle');
as.equal(oracle(300,1440,1080,648),'under');as.equal(oracle(112,1440,1398,333),'ok');
as.equal(oracle(0,10080,10020,3600),'ok','review 7 T1: fresh week, access 60h away, nothing used');

// End to end through the board and the credit evaluator: the access end and the pool's own expiry reach the pace.
{
 const T=s=>U.parseBD(s).ms,NOW=T('2026-12-12 16:00'),iso=new Date(NOW-H).toISOString();
 const sub=o=>Object.assign({id:'o1',provider:'Claude',plan:'O',emails:'',status:'keep'},o);
 const credit=o=>Object.assign({id:'k1',name:'Pool',unit:'usd',limit:1000,used:0,balance:null,minBalance:null,resetAt:'2026-12-19 15:00',firstUseAt:'',windowHours:168,expires:'',recordedAt:iso},o);
 const weekly=(end,used='0')=>U.ubBoardRows({subs:[sub({endDate:end,endDateVerified:true})],quotas:[{id:'q1',subId:'o1',model:'m',window:'weekly',used,nextReset:'2026-12-19 15:00',usageReading:{recordedAt:iso}}],milestones:[]},NOW).find(x=>x.type==='quota').state;
 // T1: access 60h away (more than 48h) is OK on Home and in the credit evaluator; 47h away is UNDER.
 as.equal(weekly('2026-12-15 04:00'),'ok');as.equal(weekly('2026-12-14 15:00'),'under');
 as.equal(U.ubCreditInfo(credit(),NOW,true,U.parseBD('2026-12-15 04:00')).state,'ok');
 as.equal(U.ubCreditInfo(credit({expires:'2026-12-15 04:00'}),NOW).state,'ok','own expiry 60h away');
 as.equal(U.ubCreditInfo(credit({expires:'2026-12-14 15:00'}),NOW).state,'under','own expiry 47h away');
 // T7: an imported non-finite window length gives no pace estimate.
 const inf=U.ubBoardRows({subs:[sub()],quotas:[{id:'q2',subId:'o1',model:'m',window:'custom',cycleHours:'Infinity',used:'10',nextReset:'2026-12-12 17:00',usageReading:{recordedAt:iso}}],milestones:[]},NOW).find(x=>x.type==='quota');
 as.equal(inf.pace,null);as.equal(U.ubPace(10,NOW+H,Infinity,NOW),null);
}

// D3: every own field survives the paste merge, whatever its name (review 7, T1 of the second report).
{
 const names=['__proto__','constructor','toString','hasOwnProperty','valueOf','note'];
 const rec=JSON.parse('{"id":"r1","kind":"weekly","expires":"2026-12-15 12:00","status":"unused",'+names.map((k,i)=>JSON.stringify(k)+':{"v":'+i+'}').join(',')+'}');
 const m=U.ubMergeResets([rec],[{kind:'Weekly',expires:'2026-12-16 12:00'}],i=>'n'+i);
 const out=JSON.parse(JSON.stringify(m.list[0]));
 for(const [i,k] of names.entries())as.deepEqual(Object.getOwnPropertyDescriptor(out,k)?.value,{v:i},'merge kept own '+k);
 as.equal(Object.getPrototypeOf(m.list[0]),Object.prototype,'merge never swaps the prototype');
 const o=U.ubSetOwn({},'__proto__',{x:1});as.ok(Object.prototype.hasOwnProperty.call(o,'__proto__'));as.equal(o.x,undefined);
 // Editor merges use the same helper (Chromium covers the save in use_before_smoke run_review7).
 as.equal((html.match(/if\(prev\)for\(const k of Object\.keys\(prev\)\)if\(!Object\.prototype\.hasOwnProperty\.call\(entry,k\)\)ubSetOwn\(entry,k,prev\[k\]\);/g)||[]).length,1,'credit/reset edit keeps own fields');
 as.equal((html.match(/ubSetOwn\(promo,k,prevDuet\[k\]\)|ubSetOwn\(w,k,p\[k\]\)/g)||[]).length,2,'Duet edit keeps own fields');
 as.ok(!/\)\)(entry|promo|w)\[k\]=/.test(html),'no plain assignment left in the editor merges');
}
// Review 8, V1: a date-only reset with a known window. The reset can be any minute of that Dhaka day; the app may
// show a state only when the frozen rules give it for every one of those minutes. Otherwise (or when the day has
// begun) the 48h fallback applies: 40%+ left and the usable end (access end or the end of the reset day) within 48h.
let dayChecked=0;const dayBad=[];
{
 const T=s=>U.parseBD(s).ms,MINUTE=60000;
 const USED10=[0,100,250,400,500,600,601,700,900];
 const ENDS10=[null,60,600,1440,2160,2879,2881,3600,8000];
 for(const nowText of ['2026-12-13 08:00','2026-12-13 23:30']){
  const NOW=T(nowText),iso=new Date(NOW-MINUTE).toISOString();
  for(const w of [1440,2880,10080])for(const dOff of [1,2,3,4,7,8])for(const e of ENDS10)for(const u of USED10){
   const day=new Date(NOW+21600000+dOff*86400000).toISOString().slice(0,10);
   const dayStart=(T(day)-NOW)/MINUTE; // minutes from now to 00:00 of the reset day
   const states=new Set();for(let k=0;k<1440;k++)states.add(oracle(u,w,dayStart+k,e));
   const usableEnd=Math.min(e===null?Infinity:e,dayStart+1440-1/60000); // the day ends at 23:59:59.999
   const fallback=(1000-u>=400)&&usableEnd<=2880?'under':'ok';
   const want=states.size===1?[...states][0]:fallback;
   const endText=e===null?'':new Date(NOW+e*MINUTE+21600000).toISOString().slice(0,16).replace('T',' ');
   const sub={id:'d1',provider:'Claude',plan:'D',emails:'',status:'keep',endDate:endText,endDateVerified:e!==null};
   const qWin=w===10080?{window:'weekly'}:{window:'custom',cycleHours:String(w/60)};
   const quota=U.ubBoardRows({subs:[sub],quotas:[Object.assign({id:'dq',subId:'d1',model:'m',used:String(u/10),nextReset:day,usageReading:{recordedAt:iso}},qWin)],milestones:[]},NOW).find(x=>x.type==='quota');
   const credit=U.ubCreditInfo({id:'dc',name:'Pool',unit:'count',limit:1000,used:u,balance:null,minBalance:null,resetAt:day,firstUseAt:'',windowHours:w/60,expires:'',recordedAt:iso},NOW,true,e===null?null:U.parseBD(endText));
   for(const [path,got] of [['quota',quota&&quota.state],['credit',credit.state]]){dayChecked++;if(got!==want&&dayBad.length<12)dayBad.push({path,now:nowText,w,day,e,usedPct:u/10,want,got,states:[...states]});}
  }
 }
}
as.deepEqual(dayBad,[],'date-only reset state differs from the frozen rules');

// Review 8, V3: credit thresholds come from the amounts. Exact integer reference (BigInt) for 24h pools, 8h spent,
// usable end e minutes away: D7 share and gap at, just below and just above 40% left, up to 10^11 units.
let amountChecked=0;const amountBad=[];
{
 const NOW=U.parseBD('2026-12-13 08:00').ms,iso=new Date(NOW-60000).toISOString(),B=BigInt;
 for(const L of [1000,1000000,2000000000,100000000000])for(const e of [180,216])for(const dUsed of [-1,0,1]){
  const used=L*0.6+dUsed,left=L-used,w=1440,sp=480,r=w-sp;
  // capped (e < r): projection = used/L*100*(sp+e)/sp; D7 needs left/L >= 0.4, left/L - e/w >= 0.25, projection < 100
  const share40=B(10)*B(left)>=B(4)*B(L),gap=B(4)*B(left)*B(w)-B(4)*B(e)*B(L)>=B(L)*B(w),usesAll=B(used)*B(sp+e)>=B(L)*B(sp);
  const trustedOver=(B(10)*B(sp)>=B(w)||B(4)*B(used)>=B(L))&&B(10)*B(used)>=B(L)&&B(used)*B(sp+e)>B(L)*B(sp);
  const want=trustedOver?'over':share40&&gap&&!usesAll?'under':'ok';
  const resetText=new Date(NOW+r*60000+21600000).toISOString().slice(0,16).replace('T',' '),expText=new Date(NOW+e*60000+21600000).toISOString().slice(0,16).replace('T',' ');
  const got=U.ubCreditInfo({id:'a1',name:'Count',unit:'count',limit:L,used,balance:null,minBalance:null,resetAt:resetText,firstUseAt:'',windowHours:24,expires:expText,recordedAt:iso},NOW).state;
  amountChecked++;if(got!==want)amountBad.push({L,used,e,want,got});
 }
}
as.deepEqual(amountBad,[],'credit amount thresholds differ from the exact reference');
as.equal(U.ubCreditInfo({id:'a2',name:'Count',unit:'count',limit:2000000000,used:1200000001,balance:null,minBalance:null,resetAt:'2026-12-13 16:00',firstUseAt:'',windowHours:24,expires:'2026-12-13 11:00',recordedAt:new Date(U.parseBD('2026-12-13 08:00').ms-60000).toISOString()},U.parseBD('2026-12-13 08:00').ms).state,'ok','review 8 V3 case');

// Review 8, V2: a reset kind must be the string itself.
as.equal(U.ubValidResets([{id:'r1',kind:['weekly'],expires:'2026-12-20 04:00',status:'unused'}]),false);
as.equal(U.ubValidResets([{id:'r1',kind:'weekly',expires:'2026-12-20 04:00',status:'unused'}]),true);
console.log(`PASS: use-before oracle — ${checked} pace cases match the D7 decision table; ${dayChecked} date-only reset days and ${amountChecked} amount-ratio cases match; access-end/expiry caps end to end; non-finite window; own fields incl. __proto__ kept`);
