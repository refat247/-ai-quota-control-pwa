(function(){
'use strict';
const months='january february march april may june july august september october november december'.split(' ');
const monthPattern=months.map(m=>m.length===3?m:m.slice(0,3)+'(?:'+m.slice(3)+')?').join('|');
const monthFirst=new RegExp('\\b('+monthPattern+')\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:,?\\s+(20\\d{2}))?\\b','i');
const dayFirst=new RegExp('\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+('+monthPattern+')\\.?(?:,?\\s+(20\\d{2}))?\\b','i');
const percent=/(?<![\d.-])\b(\d{1,3}(?:\.\d{1,2})?)\s*%(?:\s*(used|remaining|left|of\s+total)\b)?/gi;
const clean=value=>String(value||'').normalize('NFKC').replace(/[|©®™]/g,' ').replace(/\bfullreset\b/gi,'Full reset').replace(/\s+/g,' ').trim();

function dateEvidence(text){
 const iso=text.match(/\b(20\d{2})-(\d{2})-(\d{2})\b/);
 const first=text.match(monthFirst),last=text.match(dayFirst);
 if(!iso&&!first&&!last)return null;
 const mon=iso?Number(iso[2]):months.findIndex(m=>m.startsWith((first?.[1]||last?.[2]).slice(0,3).toLowerCase()))+1;
 const day=Number(iso?.[3]||first?.[2]||last?.[1]),year=iso?.[1]||first?.[3]||last?.[3]||'';
 const stamp=new Date(Date.UTC(Number(year||2000),mon-1,day));
 if(stamp.getUTCMonth()+1!==mon||stamp.getUTCDate()!==day)return null;
 const partial=String(mon).padStart(2,'0')+'-'+String(day).padStart(2,'0');
 return {partial,year,date:year+'-'+partial,shown:(first||last||iso)[0]};
}

function knownReset(text){
 const date=dateEvidence(text);
 const offsetPattern=/\b(?:UTC|GMT)\s*[+-]\s*\d+(?:(?:[:.]\d+)+)?/gi;
 const offsets=text.match(offsetPattern)||[];
 const dhakaOffset=/^(?:UTC|GMT)\s*\+\s*0?6(?::?00)?$/i;
 if(!date?.year||offsets.some(offset=>!dhakaOffset.test(offset))||
    (!offsets.length&&!/\bAsia\/Dhaka\b/i.test(text)))return '';
 const clock=text.replace(offsetPattern,' ').match(/\b(\d{1,2}):(\d{2})(?:\s*([ap])\.?m\.?)?\b/i);
 if(!clock)return '';
 let hour=Number(clock[1]);const mins=Number(clock[2]);
 if(mins>59||hour>23||(clock[3]&&(hour<1||hour>12)))return '';
 if(clock[3])hour=hour%12+(clock[3].toLowerCase()==='p'?12:0);
 return date.date+'T'+String(hour).padStart(2,'0')+':'+clock[2];
}

function metricLabel(line,group){
 if(/^\s*weekly\s+super\s*grok\b/i.test(line))return ['supergrok','Weekly SuperGrok',''];
 if(/^\s*weekly\s+grok\s+bot\b/i.test(line))return ['grokbot','Weekly Grok Bot',''];
 if(/\ball\s+models\b/i.test(line))return ['allmodels','All models weekly',''];
 if(/\bcurrent\s+(?:usage|session)\b/i.test(line))return ['current',/session/i.test(line)?'Current session':'Current usage',''];
 if(/\bweekly\s+(?:(?:usage|rate)\s+)?limit\b/i.test(line))return [group+'weekly',(group?group+' · ':'')+'Weekly limit',group&&/\bremaining\b/i.test(line)?'remaining':''];
 if(/\b(?:5\s*[-–]?\s*(?:hour|hr|h)|five[ -]hour)\s*(?:(?:usage|rate)\s*)?limit\b/i.test(line)||group&&/\bhour\s+limit\s+remaining\b/i.test(line))return [group+'short',(group?group+' · ':'')+(group?'Short window':'5-hour limit'),group&&/\bremaining\b/i.test(line)?'remaining':''];
 return null;
}

function parse(text){
 const lines=String(text).split(/\r?\n/).map(clean).filter(Boolean),rows=[],grants=[];
 let group='',current=null,cancellation=null,grantCount=null,grantPending=false,carry=null;
 const subscriptionContext=lines.some(line=>/\bsubscription\b/i.test(line));
 for(const [index,line] of lines.entries()){
  if(/^Gemini\s+models\s*$/i.test(line))group='Gemini models';
  if(/^(?:Claude\s+(?:and|&)\s+GPT)\s+models\s*$/i.test(line))group='Claude and GPT models';
  const label=metricLabel(line,group);
  if(label){
   current={key:label[0],label:label[1],direction:label[2],seen:new Set(),reset:'',resetText:'',ambiguous:false};
   if(carry!=null&&label[2]==='remaining')current.seen.add(carry);
   carry=null;rows.push(current);
  }
  if(/\b(?:usage credits|monthly limit|limit resets|full reset)\b/i.test(line)&&!label)current=null;
  if(current&&/\bresets?\b/i.test(line)){
   current.resetText=line.slice(line.search(/\bresets?\b/i),line.length).slice(0,90);
   current.reset=knownReset(current.resetText);
  }
  if(current){
   const nextLabel=group&&metricLabel(lines[index+1]||'',group);
   const leading=line.match(/^(\d{1,3}(?:\.\d{1,2})?)\s*%$/);
   if(nextLabel?.[2]==='remaining'&&leading&&current.seen.size&&+leading[1]<=100){
    carry=+leading[1];
    continue;
   }
   for(const match of line.matchAll(percent)){
    const value=Number(match[1]),direction=(match[2]||current.direction).toLowerCase();
    if(value>100)continue;
    if(direction==='used')current.seen.add(Number((100-value).toFixed(2)));
    else if(direction==='left'||direction==='remaining')current.seen.add(value);
    else current.ambiguous=true;
   }
  }
  if(/\bfull\s+reset\b/i.test(line)){
   grantPending=true;
   const count=line.match(/\bfull\s+reset\b\s*[·•:x×-]?\s*(\d{1,2})\b/i);
   grantCount=count&&+count[1]>0&&+count[1]<=12?+count[1]:null;
  }
  if(grantPending&&/\ball\s+expires?\b/i.test(line)){
   const date=dateEvidence(line);
   if(date&&grantCount)for(let i=0;i<grantCount;i++)grants.push(date);
   grantPending=false;
  }else if(grantPending&&/\bexpires?\b/i.test(line)){
   const date=dateEvidence(line);
   if(date)grants.push(date);
   grantPending=false;
  }
  if(/\bcancel(?:s|led|ed|lation)?\b/i.test(line)||subscriptionContext&&/\b(?:will end|ends)\s+on\b/i.test(line)){
   const date=dateEvidence(line);
   if(date&&(!cancellation||date.year&&date.partial===cancellation.partial))cancellation=date;
  }
 }
 return {rows:rows.map(({seen,...row})=>({...row,remaining:seen.size===1&&!row.ambiguous?[...seen][0]:null})),grants,cancellation};
}

function confirmed(values,key){
 const counts=new Map();
 for(const value of values){
  if(value==null||value==='')continue;
  const label=key?key(value):String(value),entry=counts.get(label)||{value,count:0};
  entry.count++;counts.set(label,entry);
 }
 const sorted=[...counts.values()].sort((a,b)=>b.count-a.count);
 return sorted[0]?.count>=2&&(!sorted[1]||sorted[0].count>sorted[1].count)?sorted[0].value:null;
}

function combine(passes){
 const parsed=passes.map(parse),keys=new Set(parsed.flatMap(p=>p.rows.map(r=>r.key)));
 const rows=[...keys].map(key=>{
  const matches=parsed.map(p=>p.rows.filter(r=>r.key===key)).map(rows=>rows.length===1?rows[0]:null);
  const label=matches.find(Boolean)?.label;
  if(!label)return null;
  const remaining=confirmed(matches.map(r=>r?.remaining));
  const reset=confirmed(matches.map(r=>r?.reset));
  const resetText=confirmed(matches.map(r=>r?.resetText));
  return {key,label,remaining,reset:reset||'',resetText:resetText||''};
 }).filter(Boolean);
 const grants=confirmed(parsed.map(p=>p.grants.length?p.grants:null),values=>values.map(d=>d.date).join('|'))||[];
 const cancellation=confirmed(parsed.map(p=>p.cancellation),d=>d.date);
 return {rows,grants,cancellation};
}

window.quotaOcrEvidence={parse,combine,dateEvidence,knownReset};
})();
