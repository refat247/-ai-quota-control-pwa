// Executable oracle for the use-before pace states (review 7). SYNTHETIC data only.
// The reference below is written from the frozen rules (R2, the early OVER-USE floor, owner decision D7), not from
// the app code. It works in whole minutes and tenths of a percent with integer arithmetic, so every threshold is
// exact; the app must land on the same side of every threshold, minute by minute.
'use strict';
const fs=require('node:fs'),as=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const pb=html.match(/function parseBD\(s\)\{[^\n]*\n/),blk=html.match(/\/\*USE-BEFORE-START\*\/([\s\S]*?)\/\*USE-BEFORE-END\*\//);
as.ok(pb&&blk,'use-before block missing');
const U=new Function(pb[0]+blk[1]+';return {ubPace,ubPaceState,ubCreditInfo,ubBoardRows,ubMergeResets,parseBD,ubSetOwn:typeof ubSetOwn==="function"?ubSetOwn:null};')();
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
console.log(`PASS: use-before oracle — ${checked} pace cases match the D7 decision table; access-end/expiry caps end to end; non-finite window; own fields incl. __proto__ kept`);
