'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),cp=require('node:child_process'),path=require('node:path');
const root=path.resolve(__dirname,'..'),read=f=>fs.readFileSync(path.join(root,f),'utf8');
const version=require('../package.json').version,html=read('index.html'),sw=read('sw.js'),m=JSON.parse(read('manifest.webmanifest'));
assert.equal(version,'3.8.0');
// Release rule (3.4.1): every place a user or an installed app reads the version names the same one, and the
// first What's new entry is for it, so a release can no longer ship under the previous number.
{
  const v=version,dash=v.replace(/\./g,'-');
  const checks=[
    ['README',read('README.md').includes(`**Version:** ${v}`)],
    ['README_BN',read('README_BN.txt').includes(`v${v}`)],
    ['CHANGELOG',read('CHANGELOG.md').includes(`## [${v}]`)&&read('CHANGELOG.md').includes('## [3.3.1]')],
    ['VERSION',html.includes(`VERSION='${v}'`)],
    ['title',html.includes(`<title>AI Quota Control · Mobile PWA v${v}</title>`)],
    ['footer',html.includes(`id="footerVersion">v${v} ·`)],
    ['chip',html.includes(`id="versionChip" type="button" aria-label="App version ${v},`)&&html.includes(`>v${v}</button></div></header>`)],
    ['notice',html.includes(`Updated to v${v} · See what's new`)],
    ['bootstrap',html.includes(`"version": "${v}",`)],
    ['cache',sw.includes(`CACHE='ai-quota-shell-v${dash}'`)],
    ['ocr build title',read('scripts/build-ocr-preview.cjs').includes(`Mobile PWA v${v}</title>`)],
  ];
  for(const [name,ok] of checks)assert.ok(ok,`version ${v} missing or stale in ${name}`);
  const first=html.slice(html.indexOf('const releaseHistory=[')).match(/\[\s*"([^"]+)"/);
  assert.ok(first&&first[1].startsWith(v+' '),`first What's new entry must be for ${v}`);
}
assert.ok(html.startsWith('<!DOCTYPE html>')&&!html.slice(16,50).includes('<!DOCTYPE html>'));
assert.match(html,/sharedGitHubOrigin=location\.origin==='https:\/\/refat247\.github\.io'/);
assert.match(html,/function importDataset\(x(?:,|\))/);
assert.ok(html.includes('if(sharedGitHubOrigin||recoveryRequired||!hasWebLocks||!validDataset(data))'));
assert.ok(html.includes('function recoveryPage()'));
assert.ok(html.includes('function homeRenderFailure(error)'));
assert.ok(html.includes('view=homeRenderFailure(error)'));
assert.ok(html.includes("HOME_PREF_STORE='ai-quota-ui-preferences-v1'"));
assert.ok(html.includes('function homeMatchingProviders()'));
assert.ok(html.includes('function saveHomePreferences()'));
assert.ok(html.includes('data-home-filter'));
assert.ok(html.includes('data-home-density'));
assert.ok(html.includes('homeQuickChips(rows)'));
assert.ok(html.includes('home-usage-legend'));
assert.ok(html.includes('function homeUsageTone(q)'));
for(const f of ['visualHome','visualQuotas','visualPlans','visualDates','visualMeter','visualDialog'])assert.ok(html.includes('function '+f+'('),f+' missing');
assert.ok(html.includes('id="cockpitDialog"'));
assert.ok(html.includes('data-open-provider'));
assert.ok(html.includes('data-quota-list'));
assert.ok(html.includes('data-date-mode'));
assert.match(html,/commitLocked\(next(?:,|\))/);

assert.ok(html.includes('function isGrokProvider(provider)'));
assert.match(html,/function validDataset\(x\)/);
assert.match(html,/function exportJSON\(\)/);
assert.ok(html.includes('pasteImport'));
assert.ok(html.includes("q.window==='5h'"));
assert.ok(html.includes('localStorage.getItem(STORE)!==raw'));
assert.ok(html.includes('Save changes</button>'));
assert.ok(html.includes('quotaOnboarding=true'));
assert.ok(html.includes('Step 1 of 2: Create a Plan first'));
assert.ok(html.includes('Step 2 of 2: Choose the new Plan'));
assert.ok(!html.includes('Save + download HTML'));
assert.ok(sw.includes('ai-quota-shell-v'+version.replace(/\./g,'-')));
assert.equal(m.display,'standalone');
for(const f of ['index.html','sw.js','manifest.webmanifest','icon-192.png','icon-512.png'])assert.ok(fs.existsSync(path.join(root,f)));
for(const icon of m.icons)assert.ok(fs.existsSync(path.join(root,icon.src)));
for(const f of ['index.html','sw.js','manifest.webmanifest','README.md','README_BN.txt','CHANGELOG.md']){
 const v=read(f);assert.ok(!/[a-zA-Z0-9._%+-]+@(?:gmail|yahoo|hotmail|outlook)\.com/i.test(v),`${f} contains an account email`);
}
assert.ok(!fs.existsSync(path.join(root,'AI_Quota_PRIVATE_One_Time_Import.json')));
cp.execFileSync(process.execPath,['--check',path.join(root,'sw.js')]);
const script=html.match(/<script>\s*(\(\(\)=>\{'use strict';[\s\S]*?)<\/script>/);
assert.ok(script&&script[1].length>1000);
cp.execFileSync(process.execPath,['--check','-'],{input:script[1],stdio:['pipe','pipe','pipe']});
const fb=JSON.parse(read('firebase.json'));
assert.equal(fb.hosting.public,'dist');
const rootRule=fb.hosting.headers.find(r=>r.source==='/');
assert.ok(rootRule?.headers.some(h=>h.key==='Cache-Control'&&h.value==='no-cache'),'Firebase root must revalidate');
console.log('PASS: versions, privacy smoke, valid asset references, JS syntax, Firebase deployment boundary');
// A109 repair source invariants. Chromium covers rendered UX separately.
for(const phrase of ['function rankedQuotas(', 'function compactQuotaCard(', 'data-date-shift', 'id="sheetError"', 'maxHiddenUsed('])assert.ok(html.includes(phrase),'A109 missing '+phrase);
// Paste-usage-text parser. SYNTHETIC samples only: written from public descriptions, NOT real /usage or /status output.
{
 const blk=html.match(/\/\*USAGE-PARSER-START\*\/([\s\S]*?)\/\*USAGE-PARSER-END\*\//);
 assert.ok(blk,'usage parser block missing');
 const {parseUsageText,matchUsageRows,usageConflicts}=new Function(blk[1]+';return {parseUsageText,matchUsageRows,usageConflicts};')();
 const NOW='2026-11-23 23:24';
 // 1. Claude-style, "used" wording, multi-line layout.
 let r=parseUsageText('Current session\n████░░░░ 12% used\nResets 3pm (Asia/Dhaka)\n\nCurrent week (all models)\n██░░ 34% used\nResets Nov 27, 9am (Asia/Dhaka)\n\nCurrent week (Sonnet only)\n 5% used\nResets Nov 27, 9am (Asia/Dhaka)\n',NOW);
 assert.ok(r.ok);assert.equal(r.detected,'claude');assert.equal(r.rows.length,3);
 assert.deepEqual(r.rows.map(x=>[x.window,x.used,x.hint,x.reset]),[['5h',12,'','2026-11-24 15:00'],['weekly',34,'','2026-11-27 09:00'],['weekly',5,'sonnet','2026-11-27 09:00']]);
 // 2. Codex-style: REMAINING must be converted to used; unit-less percent is skipped, never guessed.
 r=parseUsageText('Rate limits:\n  5h limit: [████░░] 96% left (resets 14:30)\n  Weekly limit: [███] 94% remaining (resets 14:30 on 28 Nov)\n  Context window: 100% left\n',NOW);
 assert.ok(r.ok);assert.equal(r.detected,'codex');
 assert.deepEqual(r.rows.map(x=>[x.window,x.used,x.reset]),[['5h',4,'2026-11-24 14:30'],['weekly',6,'2026-11-28 14:30']]);
 r=parseUsageText('Weekly limit: 40%\n5h limit: remaining: 70% (resets in 2h 15m)\n',NOW);
 assert.equal(r.rows.length,1);assert.equal(r.rows[0].used,30);assert.equal(r.rows[0].reset,'2026-11-24 01:39');
 assert.equal(r.skipped.length,1);assert.match(r.skipped[0].reason,/unclear/);
 r=parseUsageText('5h limit: 96% (3h left)',NOW);assert.equal(r.ok,false,'"3h left" must not be read as the percent unit');
 // 3. Missing / foreign-timezone reset: value parsed, reset left unchanged (null).
 r=parseUsageText('Current session\n 12% used\n',NOW);assert.equal(r.rows[0].reset,null);assert.equal(r.rows[0].resetNote,'');
 r=parseUsageText('Current session\n 12% used\nResets 3pm (Europe/London)\n',NOW);assert.equal(r.rows[0].reset,null);assert.match(r.rows[0].resetNote,/timezone/);
 r=parseUsageText('Current session\n 12% used\nResets 3pm (https://user:SECRET@example.test/?q=1)\n',NOW);assert.equal(r.rows[0].reset,null);assert.match(r.rows[0].resetNote,/timezone/);assert.ok(!/SECRET|example\.test|user:/.test(r.rows[0].resetNote),'R8 timezone diagnostic must not echo input');
 r=parseUsageText('Current session\n 12% used\nResets someday soon\n',NOW);assert.equal(r.rows[0].reset,null);assert.match(r.rows[0].resetNote,/not understood/);assert.ok(!r.rows[0].resetNote.includes('someday'),'R8 unparseable reset diagnostic must not echo input');
 // 4. Garbage / empty / oversized text: clear error, no rows.
 for(const g of ['','   ','hello world','Battery 50% used','\u0000\u0001{}[]','x'.repeat(20001)]){const q=parseUsageText(g,NOW);assert.equal(q.ok,false,JSON.stringify(g).slice(0,20));assert.ok(q.error);}
 assert.equal(parseUsageText('Current session\n 120% used',NOW).ok,false,'out-of-range percent rejected');
 // 5. Mapping: provider + window; ambiguity and duplicates are never resolved silently.
 const subs=[{id:'c1',provider:'Claude Pro (synthetic)'},{id:'c2',provider:'Claude Max (synthetic)'},{id:'g1',provider:'ChatGPT Plus (synthetic)'},{id:'x1',provider:'SuperGrok'}];
 const quotas=[{id:'qc1w',subId:'c1',model:'Claude weekly all',window:'weekly'},{id:'qc1s',subId:'c1',model:'Claude Sonnet weekly',window:'weekly'},{id:'qc2w',subId:'c2',model:'Claude weekly all',window:'weekly'},{id:'qc15',subId:'c1',model:'Claude session',window:'5h'},{id:'qg5',subId:'g1',model:'Codex',window:'5h'},{id:'qgw',subId:'g1',model:'Codex',window:'weekly'},{id:'qxw',subId:'x1',model:'Grok',window:'weekly'}];
 r=parseUsageText('Current session\n 12% used\nCurrent week (all models)\n 34% used\nCurrent week (Sonnet only)\n 5% used\nCurrent week (Opus only)\n 1% used',NOW);
 let m=matchUsageRows(r.rows,'claude',subs,quotas);
 assert.deepEqual(m.map(x=>x.status),['matched','ambiguous','matched','unmatched']);
 assert.deepEqual([...m[1].candidates].sort(),['qc1s','qc1w','qc2w']);
 assert.equal(m[1].candidates.length,3,'two Claude accounts + Sonnet pool all weekly candidates for an unhinted row');
 assert.equal(m[2].poolId,'qc1s');assert.equal(m[0].poolId,'qc15');
 r=parseUsageText('5h limit: 96% left\nWeekly limit: 94% left',NOW);
 m=matchUsageRows(r.rows,'codex',subs,quotas);assert.deepEqual(m.map(x=>x.poolId),['qg5','qgw']);
 assert.equal(matchUsageRows(r.rows,null,subs,quotas)[0].status,'unmatched','undetected provider never auto-maps');
 assert.deepEqual(usageConflicts(['qg5','qg5','skip','skip','']),['qg5']);
 assert.deepEqual(usageConflicts(['qg5','qgw','skip','']),[]);
 // Same text pasted twice => both rows auto-map to the same single pool => conflict that blocks Confirm.
 r=parseUsageText('5h limit: 96% left\n5h limit: 90% left',NOW);m=matchUsageRows(r.rows,'codex',subs,quotas);
 assert.deepEqual(usageConflicts(m.map(x=>x.poolId)),['qg5']);
 // 6. Synthetic values in the layout of the Claude desktop Usage page and the ChatGPT/Codex Usage & billing page (no real account values).
 // Label, then reset line, then percent. Weekly Claude reset has a time but no date => not applied. Unrelated lines must not create rows.
 r=parseUsageText('Your usage Pro\nOn track. You should reach today\u2019s reset with room to spare.\nCurrent session\nResets at 3:10 AM\n12% used\nThis week\nResets at 7:30 AM\n63% used\nLimit resets\nFull reset\nExpires Dec 14, 2:00 AM GMT+6\nUsage credits\n$0\nAvailable for any task.\n','2026-11-24 00:25');
 assert.ok(r.ok);assert.equal(r.detected,'claude');
 assert.deepEqual(r.rows.map(x=>[x.window,x.used,x.reset]),[['5h',12,'2026-11-24 03:10'],['weekly',63,null]]);
 assert.match(r.rows[1].resetNote,/no date/);
 r=parseUsageText('Usage & billing\nPlan limits\nShared across Codex, Work, Workspace Agents, and ChatGPT for Excel.\nChat conversations are not included.\n5-hour limit\nResets in 42m\n71% left\nWeekly limit\nResets in 2d 5h\n55% left\nAllow your assistant to use resets\nAllow your assistant to use a reset only when you explicitly request it during a conversation and your current limit has 10% or less remaining. Resets are never used automatically.\nUsage limit resets\nUse a reset to restore your 5-hour limit, weekly limit, or both\nAvailable 2\nFull reset (Weekly + 5 hr)\nExpires Dec 3, 2:15 AM GMT+6\n','2026-11-24 00:28');
 assert.ok(r.ok);assert.equal(r.detected,'codex');
 assert.deepEqual(r.rows.map(x=>[x.window,x.used,x.reset]),[['5h',29,'2026-11-24 01:10'],['weekly',45,'2026-11-26 05:28']]);
 // 7. F01/F02 paste parser precision & strict bounds: reject 1000%, -5%, invalid hour/minute (10:75), trailing garbage; preserve 99.999%.
 r=parseUsageText('Codex weekly limit 1000% used',NOW);
 assert.equal(r.ok,false,'F01 1000% used must not parse as 0%');
 r=parseUsageText('Codex weekly limit -5% used',NOW);
 assert.equal(r.ok,false,'F01 -5% used must not parse as 5%');
 r=parseUsageText('Codex weekly limit 99.999% used',NOW);
 assert.ok(r.ok&&r.rows.length===1&&r.rows[0].used===99.999,'F01 99.999% used preserves precision (< 100)');
 r=parseUsageText('Codex weekly limit 55% used resets 2027-01-05 10:75',NOW);
 assert.ok(r.ok&&r.rows[0].reset===null&&/not understood/i.test(r.rows[0].resetNote),'F02 10:75 must not roll over to 11:15');
 r=parseUsageText('Codex weekly limit 55% used resets in 2 hours garbage',NOW);
 assert.ok(r.ok&&r.rows[0].reset===null&&/not understood/i.test(r.rows[0].resetNote),'F02 trailing garbage in relative duration must be rejected');
 // Invariants: no network primitives, storage key unchanged.
 assert.ok(!/fetch\(|XMLHttpRequest|sendBeacon|WebSocket/.test(html.replace(/self\.addEventListener[^\n]*/,'')),'index.html must stay network-free');
 assert.ok(html.includes("STORE='ai-quota-control-center-v1'"));
 console.log('PASS: paste-usage parser (normal, remaining-vs-used, missing reset, garbage, duplicate/ambiguous pools) — synthetic samples only');
}
{
 const fs2=require('fs'),as=require('assert');
 const idx=fs2.readFileSync('index.html','utf8'),bld=fs2.readFileSync('scripts/build-ocr-preview.cjs','utf8'),ui=fs2.readFileSync('ocr-preview/ocr-ui.js','utf8'),host=fs2.readFileSync('scripts/build-hosting.cjs','utf8');
 as.ok(idx.includes('data-usage-verify'),'manual review flow preserved');
 as.ok(!/tesseract|__quotaUsageParser/i.test(idx),'production index.html must not contain OCR engine or preview hooks');
 as.ok(!/ocr/i.test(host.replace(/data-ocr-slot/g,'')),'production hosting build must not mention OCR');
 as.ok(bld.includes('ocr/ocr-evidence.js')&&bld.includes("'ocr-bridge.js'")&&bld.includes('data-ocr-entry')&&bld.includes('Content-Security-Policy'),'candidate-only OCR bundle and CSP');
 as.ok(!/fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage/.test(ui),'ocr-ui.js has no network/storage primitives');
 console.log('PASS: OCR preview boundary (production untouched, no storage/network in ocr-ui.js)');
}

{
 const fs=require('fs'),as=require('assert'),window={};
 new Function('window',fs.readFileSync('ocr-preview/ocr-evidence.js','utf8'))(window);
 const {combine,knownReset}=window.quotaOcrEvidence;
 const clear='Current usage 14% used\nResets Wednesday, 9 Dec at 20:45\nWeekly limit 6% used';
 as.deepEqual(combine([clear,clear,'Current usage 77% used']).rows.map(r=>r.remaining),[86,94]);
 const ambiguous='Weekly SuperGrok Limit\n0% of total\nResets Wed, 9 Dec, 8:45 pm';
 as.equal(combine([ambiguous,ambiguous,ambiguous]).rows[0].remaining,null);
 as.equal(combine([ambiguous,ambiguous,ambiguous]).rows[0].reset,'');
 as.equal(knownReset('Resets 9 Dec 2026 20:45 GMT+6'),'2026-12-09T20:45');
 as.equal(knownReset('Resets 9 Dec 2026 20:45 GMT-6'),'');
 as.equal(knownReset('Resets 9 Dec 2026 20:45 GMT+6:30'),'');
 as.equal(knownReset('Resets 9 Dec 2026 20:45 UTC+06:30 (Asia/Dhaka)'),'');
 as.equal(knownReset('Resets 9 Dec 2026 UTC+06:00 at 8:45 pm'),'2026-12-09T20:45');
 as.equal(knownReset('Resets 9 Dec 2026 UTC+06:00'),'');
 as.equal(knownReset('Resets in 4 hours'),'');
 const grants='Full reset · 3\nAll expire 18 Dec';
 as.equal(combine([grants,grants,grants]).grants.length,3);
 const uncounted=grants+'\nFull reset\nAll expire 20 Dec\nAll expire 21 Dec';
 as.deepEqual(combine([uncounted,uncounted,uncounted]).grants.map(g=>g.partial),['12-18','12-18','12-18']);
 const end='ChatGPT Plus Subscription\nCancels Dec 15\nYour subscription will end on December 15, 2026.';
 as.equal(combine([end,end,end]).cancellation.date,'2026-12-15');
 console.log('PASS: OCR evidence requires agreeing passes, explicit balance direction, and scoped time evidence');
}

{
 const as=require('assert'),fs3=require('fs');
 const html3=fs3.readFileSync('index.html','utf8'),blk3=html3.match(/\/\*USAGE-PARSER-START\*\/([\s\S]*?)\/\*USAGE-PARSER-END\*\//);
 const {parseUsageText:pu}=new Function(blk3[1]+';return {parseUsageText};')();
 const T='Usage limit resets\nAvailable 3\nFull reset (Weekly + 5 hr)\nExpires Dec 3, 2:15 AM GMT+6\nFull reset (Weekly + 5 hr)\nExpires Dec 5, 6:40 AM GMT+6\nFull reset (Weekly + 5 hr)\nExpires Dec 15, 1:05 AM GMT+6\n';
 let r3=pu(T,'2026-11-24 00:28');
 as.ok(r3.ok&&r3.rows.length===0&&r3.resets.items.length===3&&r3.resets.avail===3,'full resets parsed');
 as.equal(r3.resets.items[0].expires,'2026-12-03 02:15');as.equal(r3.resets.items[2].expires,'2026-12-15 01:05');
 r3=pu('Full reset\nExpires Dec 3, 2:15 AM GMT-5\nFull reset\nExpires 2:15 AM GMT+6\nFull reset (Weekly)\n','2026-11-24 00:28');
 as.equal(r3.ok,false,'foreign-tz, time-only and missing-expiry full resets must be left out');
 r3=pu('Current week (all models)\n 34% used\n'+T,'2026-11-24 00:28');
 as.ok(r3.rows.length===1&&r3.resets.items.length===3,'usage rows and full resets coexist');
 console.log('PASS: full-reset list parser (3 items, foreign timezone/time-only/missing expiry left out, coexists with usage rows)');
}

{
 const as=require('assert'),fs4=require('fs');
 const h4=fs4.readFileSync('index.html','utf8'),b4=h4.match(/\/\*USAGE-PARSER-START\*\/([\s\S]*?)\/\*USAGE-PARSER-END\*\//);
 const {parseUsageText:pu4,matchUsageRows:mu4}=new Function(b4[1]+';return {parseUsageText,matchUsageRows};')();
 const N4='2026-11-24 01:47';
 // Synthetic values in the Gemini app, Antigravity and Grok layouts (no real account values).
 let g=pu4("Usage limits PRO\nYour plan's limits determine how much you can use Gemini over time.\nUpdated just now\nCurrent usage 3% used\nResets at 6:20 am\nWeekly limit 17% used\nResets on 26 November at 3:40 am\n",N4);
 as.equal(g.detected,'gemini');as.equal(g.rows.length,2);as.equal(g.rows[0].window,'unknown');as.equal(g.rows[0].reset,null);as.equal(g.rows[1].used,17);as.equal(g.rows[1].reset,'2026-11-26 03:40');
 let a4=pu4('Usage\nGemini Models\nWeekly limit 44% left\nResets in 3d 9h\n5h limit 62% left\nResets in 2h 5m\nClaude and GPT models\nWeekly limit 73% left\nResets in 5d 2h\n5h limit 100% left\nGemini 4 Argon 58% left\nWeekly limit, resets in 3d 11h\n',N4);
 as.equal(a4.detected,'antigravity');as.deepEqual(a4.rows.map(r=>[r.label,r.used]),[['Gemini Models · Weekly limit',56],['Gemini Models · 5h limit',38],['Claude and GPT models · Weekly limit',27],['Claude and GPT models · 5h limit',0]]);
 as.equal(a4.rows[0].reset,'2026-11-27 10:47');
 let k=pu4('Usage\nWeekly SuperGrok Limit\n7% of total Resets Thu, 26 Nov,\n8:15 pm\nGrok Build 7% of total\nWeekly Grok Bot Limit\n38% used Resets Fri, 27 Nov, 2:50am\n',N4);
 as.equal(k.detected,'grok');as.equal(k.rows.length,1);as.equal(k.rows[0].used,38);as.equal(k.rows[0].reset,'2026-11-27 02:50');
 // Unknown window must never auto-match one pool silently when several exist; unit-less "of" lines stay rejected.
 const subs=[{id:'s1',provider:'Google Gemini'}],qs=[{id:'a',subId:'s1',window:'5h',model:'x'},{id:'b',subId:'s1',window:'weekly',model:'y'}];
 as.equal(mu4([{id:0,window:'unknown',hint:''}],'gemini',subs,qs)[0].status,'ambiguous');
 as.equal(pu4('Weekly limit 40% of your plan',N4).ok,false);
 as.equal(pu4('Appearance This week 63% used\nResets at 7:30 AM\nLED Weekly limit 45% used',N4).rows.map(r=>r.label).join('|'),'This week|Weekly limit');
 console.log('PASS: Gemini / Antigravity / Grok layouts (synthetic values), unknown window needs explicit pool');
}

{
 // Use-before board, pace estimate, Full reset inventory and credit pools. SYNTHETIC data only.
 const as=require('assert'),fs5=require('fs');
 const h5=fs5.readFileSync('index.html','utf8');
 const pb=h5.match(/function parseBD\(s\)\{[^\n]*\n/),b5=h5.match(/\/\*USE-BEFORE-START\*\/([\s\S]*?)\/\*USE-BEFORE-END\*\//);
 as.ok(pb&&b5,'use-before block missing');
 const U=new Function(pb[0]+b5[1]+';return {ubPace,ubQuotaState,ubCreditInfo,ubBoardRows,ubValidResets,ubValidCredits,ubMergeResets,ubResetKind,ubResetValue,ubPct,ubUsed,ubReadingMs,parseBD,ubPoolRows:typeof ubPoolRows==="function"?ubPoolRows:null};')();
 const T=s=>U.parseBD(s).ms,H=3600000,D=24*H,NOW=T('2026-12-12 16:00');
 // R2 pace: weekly window, 3.5 days left => elapsed 0.5; 30% used => projected 60%, 70% over 3.5 days => 20%/day.
 let p=U.ubPace(30,NOW+3.5*D,7*D,NOW);
 as.equal(p.elapsed,0.5);as.equal(p.projected,60);as.equal(Math.round(p.perDay*1000)/1000,20);
 as.equal(U.ubPace(NaN,NOW+D,7*D,NOW),null);as.equal(U.ubPace(10,NOW-1,7*D,NOW),null,'past reset has no pace');
 p=U.ubPace(10,NOW+7*D,7*D,NOW);as.equal(p.projected,null,'no projection at elapsed 0');
 const st=(o)=>U.ubQuotaState(Object.assign({window:'weekly',passed:false,readingAgeMs:H,windowMs:7*D,now:NOW},o)).state;
 as.equal(st({used:25,resetMs:NOW+2*D}),'under','25% used with 2 days left of 7 -> projected 35%');
 as.equal(st({used:60,resetMs:NOW+5*D}),'over','60% used 2 days into a week -> projected 210%');
 as.equal(st({used:50,resetMs:NOW+3.5*D}),'ok');
 as.equal(st({used:5,resetMs:NOW+6.9*D}),'ok','tiny early usage is not flagged');
 as.equal(st({used:50,resetMs:NOW+3.5*D,readingAgeMs:25*H}),'stale');
 as.equal(st({used:50,resetMs:NOW+3.5*D,readingAgeMs:NaN}),'stale');
 as.equal(st({used:NaN,resetMs:NOW+D}),'stale');
 as.equal(st({used:50,passed:true}),'stale');
 as.equal(st({used:100,resetMs:NOW+D}),'over');
 as.equal(st({window:'5h',used:95,windowMs:5*H,readingAgeMs:H}),'over');
 as.equal(st({window:'5h',used:20,windowMs:5*H,readingAgeMs:6*H}),'stale','5-hour reading older than 5h');
 // R4 credit pools: rolling window from first use, minimum balance, deadline.
 const iso=new Date(NOW-H).toISOString();
 let c={id:'c1',name:'Daily cap',unit:'usd',limit:7500,used:900,balance:null,minBalance:null,resetAt:'',firstUseAt:'2026-12-12 05:40',windowHours:24,expires:'',recordedAt:iso};
 let info=U.ubCreditInfo(c,NOW);
 as.equal(info.next.ms,T('2026-12-13 05:40'));as.ok(info.fromFirst);as.equal(info.left,6600);
 as.equal(info.state,'ok','12% of a 24h cap used with 43% of the window gone is on pace (review D2)');
 as.equal(U.ubCreditInfo(Object.assign({},c,{firstUseAt:'2026-12-12 02:00'}),NOW).state,'under','12% used with 58% of the window gone');
 as.equal(U.ubCreditInfo(Object.assign({},c,{limit:600,used:20,firstUseAt:'2026-12-12 09:00'}),NOW).state,'ok','early in a 24h window is not under-use (review D2)');
 c=Object.assign({},c,{used:null,limit:null,balance:820,minBalance:500,firstUseAt:'',windowHours:null,expires:'2026-12-19'});
 info=U.ubCreditInfo(c,NOW);as.equal(info.balanceOk,true);as.equal(info.next.dateOnly,true);as.equal(info.state,'ok');
 as.equal(U.ubCreditInfo(Object.assign({},c,{balance:300}),NOW).balanceOk,false);
 as.equal(U.ubCreditInfo(Object.assign({},c,{recordedAt:undefined}),NOW).state,'stale');
 as.equal(U.ubCreditInfo(Object.assign({},c,{expires:'2026-12-11'}),NOW).state,'stale','ended pool needs a check');
 // Validation of the optional fields.
 as.ok(U.ubValidResets(undefined)&&U.ubValidCredits(undefined),'absent fields are valid');
 as.ok(U.ubValidResets([{id:'r1',kind:'full',expires:'2026-12-13 04:25',status:'unused'},{id:'r2',kind:'weekly',expires:'',status:'used'}]));
 for(const bad of [[{id:'r1',kind:'full',expires:'2026-12-13 04:25',status:'unused'},{id:'r1',kind:'5h',expires:'',status:'used'}],[{id:'r1',kind:'monthly',expires:'',status:'unused'}],[{id:'r1',kind:'full',expires:'13 Dec',status:'unused'}],[{id:'r1',kind:'full',expires:'',status:'expired'}],{},'x',[null]])as.equal(U.ubValidResets(bad),false,JSON.stringify(bad));
 const good={id:'c1',name:'Pool',unit:'usd',limit:100,used:10,balance:null,minBalance:null,resetAt:'',firstUseAt:'',windowHours:null,expires:''};
 as.ok(U.ubValidCredits([good]));
 for(const patch of [{used:101},{limit:0},{unit:'eur'},{name:' '},{windowHours:0},{used:-1},{used:1.5},{expires:'soon'},{recordedAt:'yesterday'}])as.equal(U.ubValidCredits([Object.assign({},good,patch)]),false,JSON.stringify(patch));
 // R3 paste -> inventory merge: kinds mapped, duplicates skipped, nothing removed.
 as.equal(U.ubResetKind('Weekly + 5 hr'),'full');as.equal(U.ubResetKind('Full reset'),'full');as.equal(U.ubResetKind('Weekly'),'weekly');as.equal(U.ubResetKind('5 hr'),'5h');
 const existing=[{id:'r0',kind:'full',expires:'2026-12-03 02:15',status:'used'}];
 let m=U.ubMergeResets(existing,[{kind:'Weekly + 5 hr',expires:'2026-12-03 02:15'},{kind:'Weekly + 5 hr',expires:'2026-12-05 06:40'}],i=>'n'+i);
 as.equal(m.added,1);as.equal(m.known,1);as.deepEqual(m.list.map(r=>[r.id,r.status]),[['r0','used'],['n0','unused']]);
 as.equal(existing.length,1,'input list not mutated');
 m=U.ubMergeResets(m.list,[{kind:'Weekly + 5 hr',expires:'2026-12-05 06:40'}],i=>'n'+i);as.equal(m.added,0);
 // Value of pressing a reset now: the owner's two conditions, numbers only.
 const rd={usageReading:{recordedAt:iso}};
 let v=U.ubResetValue([{window:'weekly',used:'95',nextReset:'2026-12-16 10:00',...rd},{window:'5h',used:'',nextReset:'',...rd}],NOW);
 as.equal(v.blocked,true);as.equal(v.spendTime,true);as.equal(v.weeklyUsed,95);as.ok(Number.isNaN(v.fiveUsed));
 v=U.ubResetValue([{window:'weekly',used:'40',nextReset:'2026-12-12 20:00',...rd}],NOW);as.equal(v.blocked,false);as.equal(v.spendTime,false);
 // R1 board: >20 pools, 6 resets, 3 credit pools; future deadlines ascending, undated last; cancelled/ended access excluded.
 const subs=[],quotas=[];
 for(let i=0;i<6;i++)subs.push({id:'s'+i,provider:i===0?'Claude':'Synthetic '+i,plan:'Plan '+i,emails:'',status:'keep'});
 subs.push({id:'gone',provider:'Synthetic X',plan:'Cancelled',emails:'',status:'cancelled'});
 for(let i=0;i<22;i++)quotas.push({id:'q'+i,subId:'s'+(i%6),model:'Pool '+i,window:i%3===0?'5h':'weekly',used:String((i*7)%100),nextReset:i===21?'':`2026-12-${String(13+(i*5)%9).padStart(2,'0')} ${String(i%24).padStart(2,'0')}:15`,cycleHours:'',usageReading:{source:'manual',recordedAt:iso}});
 quotas.push({id:'qx',subId:'gone',model:'Gone',window:'weekly',used:'0',nextReset:'2026-12-13 01:00'});
 subs[1].fullResets=[0,1,2].map(i=>({id:'r'+i,kind:'full',expires:`2026-12-${13+i*6} 04:25`,status:'unused'}));
 subs[2].fullResets=[{id:'r3',kind:'weekly',expires:'2026-12-14',status:'unused'},{id:'r4',kind:'5h',expires:'2026-12-20 12:00',status:'used'},{id:'r5',kind:'full',expires:'2026-12-10 12:00',status:'unused'}];
 subs[3].creditPools=[Object.assign({},good,{id:'k1',expires:'2026-12-19',recordedAt:iso}),Object.assign({},good,{id:'k2',unit:'count',limit:600,used:20,windowHours:24,firstUseAt:'2026-12-12 09:00',recordedAt:iso}),Object.assign({},good,{id:'k3',limit:null,used:null,balance:820,minBalance:500,recordedAt:iso})];
 subs[0].duet={weekly:{limit:50000,used:1200,reset:'2026-12-16 07:00'},daily:{limit:7500,used:900,reset:'2026-12-13 05:40'},expires:'2027-01-20 12:00',recordedAt:iso};
 const rows=U.ubBoardRows({subs,quotas,milestones:[]},NOW);
 as.equal(rows.filter(r=>r.type==='quota').length,22);as.equal(rows.filter(r=>r.type==='reset').length,4,'used and expired resets leave the board');
 as.equal(rows.filter(r=>r.type==='credit').length,5,'3 credit pools + 2 Duet windows');
 as.ok(!rows.some(r=>r.subId==='gone'),'cancelled plan excluded');
 const dated=rows.filter(r=>r.deadline&&(r.deadline.dateOnly?r.deadline.ms+D-1:r.deadline.ms)>NOW);
 as.ok(dated.length>=25);
 // Order by the EFFECTIVE deadline: a date-only day counts until 23:59:59.999 Dhaka (review 3, M4).
 const eff=r=>r.deadline.dateOnly?r.deadline.ms+D-1:r.deadline.ms;
 for(let i=1;i<dated.length;i++)as.ok(eff(dated[i-1])<=eff(dated[i]),'deadline order at '+i);
 as.equal(rows.indexOf(dated[dated.length-1]),dated.length-1,'undated rows come after dated rows');
 as.equal(eff(rows[0]),Math.min(...dated.map(eff)));
 as.ok(rows.some(r=>r.state==='under')&&rows.some(r=>r.state==='over')&&rows.some(r=>r.state==='ok'));
 // Data without new fields stays valid and unchanged by board computation.
 const plain={subs:[{id:'a',provider:'P',plan:'Q',emails:'',status:'keep'}],quotas:[{id:'b',subId:'a',model:'M',window:'weekly',used:'10',nextReset:'2026-12-14 10:00'}],milestones:[]};
 const before=JSON.stringify(plain);U.ubBoardRows(plain,NOW);as.equal(JSON.stringify(plain),before);
 as.equal(rows.find(r=>r.id==='q21').deadline,null);

 // Regressions for the independent review of e3462fe (D1-D3, D5-D8, D10, D16). SYNTHETIC data only.
 {
  const sub=o=>Object.assign({id:'z1',provider:'Claude',plan:'Z',emails:'',status:'keep'},o);
  const qz=o=>Object.assign({id:'zq',subId:'z1',model:'All',window:'weekly',used:'20',nextReset:'2026-12-18 16:00',usageReading:{recordedAt:iso}},o);
  // D1: verified access end before the reset caps pace and deadlines.
  let r=U.ubBoardRows({subs:[sub({endDate:'2026-12-13 16:00',endDateVerified:true,fullResets:[{id:'f1',kind:'full',expires:'2026-12-20 04:00',status:'unused'}],creditPools:[Object.assign({},good,{id:'k9',limit:1000,used:100,expires:'2026-12-25',recordedAt:iso})]})],quotas:[qz()],milestones:[]},NOW);
  const rq=r.find(x=>x.type==='quota');
  as.equal(rq.deadline.what,'Access ends');as.equal(rq.state,'under','80% left with access ending in 24h');
  as.ok(rq.pace.capped&&Math.round(rq.pace.projected)===40&&Math.round(rq.pace.perDay)===80,JSON.stringify(rq.pace));
  as.equal(r.find(x=>x.type==='reset').deadline.what,'Access ends');as.equal(r.find(x=>x.type==='reset').state,'under');
  as.equal(r.find(x=>x.type==='credit').deadline.what,'Access ends');as.equal(r.find(x=>x.type==='credit').state,'under');
  r=U.ubBoardRows({subs:[sub({endDate:'2026-12-30 16:00',endDateVerified:true})],quotas:[qz()],milestones:[]},NOW);
  as.equal(r[0].deadline.what,'Resets');as.equal(r[0].pace.capped,false,'a later access end changes nothing');
  // D3: a passed reset is stale even with a later expiry; the same for an ended first-use window.
  const cz=Object.assign({},good,{id:'k8',limit:10000,used:3400,resetAt:'2026-12-11 05:40',windowHours:24,expires:'2027-01-20 12:00',recordedAt:iso});
  as.equal(U.ubCreditInfo(cz,NOW).state,'stale');as.equal(U.ubCreditInfo(cz,NOW).why,'Reset passed · check provider');
  as.equal(U.ubCreditInfo(Object.assign({},cz,{resetAt:'',firstUseAt:'2026-12-11 09:00'}),NOW).state,'stale','ended first-use window');
  as.equal(U.ubCreditInfo(Object.assign({},cz,{resetAt:'2026-12-11 05:40'}),NOW,false).state,'stale','Duet path too');
  // D6: balance below the minimum is not OK.
  as.equal(U.ubCreditInfo(Object.assign({},good,{limit:null,used:null,balance:200,minBalance:500,expires:'2026-12-20',recordedAt:iso}),NOW).state,'over');
  // D7: plain-text percent, escaped once at the sink.
  as.equal(U.ubPct(0.005),'<0.01%');as.equal(U.ubPct(12.345),'12.35%');
  // D10: whitespace usage is unknown, not 0%.
  as.ok(Number.isNaN(U.ubUsed('   '))&&U.ubUsed(' 40 ')===40&&Number.isNaN(U.ubUsed('')));
  r=U.ubBoardRows({subs:[sub()],quotas:[qz({used:'   '})],milestones:[]},NOW);as.equal(r[0].state,'stale');as.equal(r[0].why,'Usage unknown');
  // D16b: a passed quota shows its passed date and sorts after future deadlines.
  r=U.ubBoardRows({subs:[sub()],quotas:[qz({id:'p1',nextReset:'2026-12-10 10:00'}),qz({id:'p2',nextReset:'2026-12-14 10:00'})],milestones:[]},NOW);
  as.deepEqual(r.map(x=>x.id),['p2','p1']);as.equal(r[1].deadline.what,'Reset passed');as.equal(r[1].state,'stale');
  // D16a: Duet weekly gets 7-day pace math.
  r=U.ubBoardRows({subs:[sub({duet:{weekly:{limit:5000,used:4500,reset:'2026-12-17 16:00'},daily:null,expires:'',recordedAt:iso}})],quotas:[],milestones:[]},NOW);
  as.equal(r[0].state,'over');
  // D16c: an all-unknown credit pool is rejected, as the editor does; unknown keys stay allowed for forward compatibility.
  as.equal(U.ubValidCredits([Object.assign({},good,{limit:null,used:null,balance:null})]),false);
  as.equal(U.ubValidCredits([Object.assign({},good,{futureField:1})]),true);
  // D5: two separate resets with the same expiry stay two; a repeat paste adds nothing; the cap is reported.
  let mz=U.ubMergeResets([],[{kind:'Full reset (Weekly + 5 hr)',expires:'2026-12-20 04:00'},{kind:'Full reset (Weekly + 5 hr)',expires:'2026-12-20 04:00'}],i=>'m'+i);
  as.equal(mz.added,2);as.equal(mz.known,0);
  mz=U.ubMergeResets(mz.list,[{kind:'Weekly + 5 hr',expires:'2026-12-20 04:00'},{kind:'Weekly + 5 hr',expires:'2026-12-20 04:00'},{kind:'Weekly + 5 hr',expires:'2026-12-20 04:00'}],i=>'x'+i);
  as.equal(mz.added,1);as.equal(mz.known,2);
  mz=U.ubMergeResets(Array.from({length:59},(_,i)=>({id:'r'+i,kind:'5h',expires:'',status:'used'})),[{kind:'Full',expires:'2026-12-20 04:00'},{kind:'Full',expires:'2026-12-21 04:00'},{kind:'Full',expires:'2026-12-22 04:00'}],i=>'y'+i);
  as.equal(mz.added,1);as.equal(mz.dropped,2);as.equal(mz.list.length,60);
  // D8: passed readings cannot prove "blocked"; the blocked weekly pool's own reset is the natural one.
  as.equal(U.ubResetValue([{window:'weekly',used:'95',nextReset:'2026-12-10 10:00',...rd}],NOW).blocked,false);
  const vz=U.ubResetValue([{window:'weekly',used:'95',nextReset:'2026-12-17 16:00',...rd},{window:'weekly',used:'20',nextReset:'2026-12-13 02:00',...rd}],NOW);
  as.equal(vz.naturalMs,T('2026-12-17 16:00'));as.equal(vz.spendTime,true);
  as.ok(Number.isNaN(U.ubResetValue([{window:'weekly',used:'  ',nextReset:'2026-12-17 16:00'}],NOW).weeklyUsed));
 }
 // Regressions for the independent re-review of 7f5ad432 (N1-N8, early-window threshold). SYNTHETIC data only.
 {
  const END={endDate:'2026-12-13 16:00',endDateVerified:true};
  const sub=o=>Object.assign({id:'y1',provider:'Claude',plan:'Y',emails:'',status:'keep'},o);
  const qy=o=>Object.assign({id:'yq',subId:'y1',model:'All',window:'weekly',used:'20',nextReset:'2026-12-18 16:00',usageReading:{recordedAt:iso}},o);
  const cy=o=>Object.assign({},good,{id:'y9',limit:10000,used:2000,resetAt:'2026-12-18 16:00',windowHours:168,recordedAt:iso},o);
  const one=(s,q=[])=>U.ubBoardRows({subs:[sub(s)],quotas:q,milestones:[]},NOW)[0];
  // N1: paced credit and Duet weekly are capped by the verified access end and by the pool's own expiry.
  let r=one(Object.assign({creditPools:[cy()]},END));as.equal(r.state,'under');as.equal(r.why,'Large share likely unused before access ends');
  r=one({creditPools:[cy({expires:'2026-12-13 16:00'})]});as.equal(r.state,'under','80% left, pool expires in 24h');
  r=one(Object.assign({duet:{weekly:{limit:10000,used:2000,reset:'2026-12-18 16:00'},daily:null,expires:'',recordedAt:iso}},END));as.equal(r.state,'under');
  r=one({creditPools:[cy()]});as.equal(r.state,'over','without a cap the same pool projects 140%');
  // N3: Duet readings age like every other manual reading; legacy Duet without a time is stale.
  const dw={weekly:{limit:10000,used:5000,reset:'2026-12-15 16:00'},daily:null,expires:''};
  as.equal(one({duet:Object.assign({},dw,{recordedAt:new Date(NOW-25*H).toISOString()})}).why,'Old reading');
  as.equal(one({duet:dw}).why,'Reading time unknown');
  as.equal(one({duet:Object.assign({},dw,{recordedAt:iso})}).state,'ok');
  // N5: stale or undated readings cannot prove "blocked"; 5h-only blocks use the 5h reset; access end caps spend time.
  as.equal(U.ubResetValue([qy({used:'95',usageReading:{recordedAt:new Date(NOW-30*H).toISOString()}})],NOW).blocked,false);
  as.equal(U.ubResetValue([qy({used:'95',usageReading:undefined})],NOW).blocked,false);
  as.equal(U.ubResetValue([qy({window:'5h',used:'95',usageReading:{recordedAt:new Date(NOW-6*H).toISOString()}})],NOW).blocked,false);
  let v5=U.ubResetValue([qy({window:'5h',used:'95',nextReset:'2026-12-12 18:00'}),qy({id:'w',used:'40'})],NOW);
  as.equal(v5.blocked,true);as.equal(v5.naturalMs,T('2026-12-12 18:00'));as.equal(v5.spendTime,false,'5h block clears in 2h');
  as.equal(U.ubResetValue([qy({used:'95'})],NOW,T('2026-12-13 04:00')).spendTime,false,'access ends in 12h');
  // N6: $0 balance is not unused credit; a positive balance expiring within 48h is.
  const bal=o=>cy(Object.assign({limit:null,used:null,resetAt:'',windowHours:null},o));
  as.equal(one(Object.assign({creditPools:[bal({balance:0})]},END)).state,'ok');
  r=one({creditPools:[bal({balance:2000,expires:'2026-12-13 16:00'})]});as.equal(r.state,'under');as.equal(r.why,'Large share unused · ends within 48h');
  // N7: undated reset with access ending soon; date-only access end; passed reset not masked; capped over wording.
  as.equal(one(END,[qy({nextReset:''})]).state,'under');
  r=one({endDate:'2026-12-13',endDateVerified:true},[qy({nextReset:'2026-12-13 10:00'})]);as.equal(r.deadline.what,'Resets');
  let rs=U.ubBoardRows({subs:[sub({endDate:'2026-12-20 16:00',endDateVerified:true})],quotas:[qy({id:'p',nextReset:'2026-12-10 10:00'}),qy({id:'f',nextReset:'2026-12-18 10:00'})],milestones:[]},NOW);
  as.deepEqual(rs.map(x=>x.id+':'+x.deadline.what),['f:Resets','p:Reset passed']);
  as.equal(one(END,[qy({used:'60'})]).why,'Ahead of pace · may run out before access ends');
  // N8: date-only first use is rejected on import, as in the editor.
  as.equal(U.ubValidCredits([cy({firstUseAt:'2026-12-12',resetAt:'',windowHours:24})]),false);
  as.equal(U.ubValidCredits([cy({firstUseAt:'2026-12-12 05:00',resetAt:'',windowHours:24})]),true);
  // Early-window threshold: 10% in the first hour is not over-use; 30% in the first hour still is.
  as.equal(st({used:10,resetMs:NOW+7*D-H}),'ok');as.equal(st({used:30,resetMs:NOW+7*D-H}),'over');
  as.equal(U.ubCreditInfo(cy({limit:100,used:10,resetAt:'2026-12-13 15:50',windowHours:24}),NOW).state,'ok');
 }
 // Review 3 of 1a44bba4 (M3-M7, M9, boundary): one evaluation, one date-only policy. SYNTHETIC data only.
 {
  const sub=o=>Object.assign({id:'x1',provider:'Claude',plan:'X',emails:'',status:'keep'},o);
  const cx=o=>Object.assign({},good,{id:'x9',limit:10000,used:2000,resetAt:'2026-12-18 16:00',windowHours:168,recordedAt:iso},o);
  const rowsOf=(s,q=[])=>U.ubBoardRows({subs:[sub(s)],quotas:q,milestones:[]},NOW);
  const END=U.parseBD('2026-12-13 16:00');
  // M3: a passed expiry ends the pool even when a later reset is recorded; it leaves the board (credit and Duet).
  let i=U.ubCreditInfo(cx({expires:'2026-12-11 16:00'}),NOW);as.equal(i.ended,true);as.equal(i.why,'Ended · expiry passed');
  as.equal(rowsOf({creditPools:[cx({expires:'2026-12-11 16:00'})]}).length,0);
  as.equal(rowsOf({duet:{weekly:{limit:10000,used:2000,reset:'2026-12-18 16:00',recordedAt:iso},daily:null,expires:'2026-12-11 16:00'}}).length,0);
  // M4: effective deadline order (date-only 13 Dec after 13 Dec 12:00); a date-only end ~56h away is not "within 48h".
  as.deepEqual(rowsOf({fullResets:[{id:'a',kind:'full',expires:'2026-12-13',status:'unused'},{id:'b',kind:'full',expires:'2026-12-13 12:00',status:'unused'}]}).map(x=>x.id),['b','a']);
  as.equal(rowsOf({fullResets:[{id:'c',kind:'full',expires:'2026-12-14',status:'unused'}]})[0].state,'ok');
  as.equal(U.ubCreditInfo(cx({limit:10000,used:1000,windowHours:null,resetAt:'',expires:'2026-12-14'}),NOW).state,'ok');
  // M5: board and provider sheet share one result; an early capped projection is never flipped to UNDER by the 48h rule.
  const c5=cx();
  as.equal(U.ubCreditInfo(c5,NOW,true,END).state,rowsOf({creditPools:[c5],endDate:'2026-12-13 16:00',endDateVerified:true})[0].state);
  as.equal(U.ubCreditInfo(c5,NOW,true,END).state,'under');
  const early=cx({resetAt:'2026-12-19 15:00'});
  as.equal(rowsOf({creditPools:[early],endDate:'2026-12-13 16:00',endDateVerified:true})[0].state,'ok','500% projection is too early to call, never UNDER');
  // M6: access already ended -> no spend time; the 5h-only block names its own kind.
  let v=U.ubResetValue([{id:'q',subId:'x1',window:'weekly',used:'90',nextReset:'2026-12-18 16:00',usageReading:{recordedAt:iso}}],NOW,NOW-60000);
  as.equal(v.spendTime,false);as.equal(v.accessEnded,true);
  v=U.ubResetValue([{id:'q',subId:'x1',window:'5h',used:'95',nextReset:'2026-12-12 20:00',usageReading:{recordedAt:iso}}],NOW);
  as.equal(v.naturalKind,'5h');
  // M7: paced credit pools carry the same pace estimate as quotas.
  i=U.ubCreditInfo(c5,NOW,true,END);as.ok(i.pace&&i.pace.capped&&Math.round(i.pace.projected)===40);as.ok(Math.abs(i.usedPct-20)<1e-9);
  // M9: Duet windows read their own reading time; the shared legacy time is only a fallback.
  const old=new Date(NOW-30*H).toISOString();
  let rd=rowsOf({duet:{weekly:{limit:10000,used:2000,reset:'2026-12-18 16:00',recordedAt:iso},daily:{limit:1000,used:100,reset:'2026-12-13 10:00',recordedAt:old},expires:'',recordedAt:old}});
  as.equal(rd.find(x=>x.id==='duet-weekly').why!=='Old reading',true);as.equal(rd.find(x=>x.id==='duet-daily').why,'Old reading');
  rd=rowsOf({duet:{weekly:{limit:10000,used:2000,reset:'2026-12-18 16:00'},daily:null,expires:'',recordedAt:old}});
  as.equal(rd[0].why,'Old reading','legacy shared time still ages');
  // Boundary: exactly 100% projected (10% used at 10% spent) is on pace, not over.
  as.equal(st({used:10,resetMs:NOW+0.9*7*D}),'ok');
 }
 // Review 4 of 33c52900 (P2, P4, P5, P6, P7, M7): one evaluation and one renderer for board and sheet. SYNTHETIC only.
 {
  const sub=o=>Object.assign({id:'x1',provider:'Claude',plan:'X',emails:'',status:'keep'},o);
  const cx=o=>Object.assign({},good,{id:'x9',limit:10000,used:2000,resetAt:'2026-12-18 16:00',windowHours:168,recordedAt:iso},o);
  const qx=(id,o)=>Object.assign({id,subId:'x1',model:id,window:'weekly',used:'5',nextReset:'',usageReading:{recordedAt:iso}},o);
  const rowsOf=(s,q=[])=>U.ubBoardRows({subs:[sub(s)],quotas:q,milestones:[]},NOW);
  // P2: pace cannot judge (date-only reset today; custom without a cycle) -> 40%+ left near the reset is UNDER.
  const r2=rowsOf({},[qx('wk',{nextReset:'2026-12-12'}),qx('cu',{window:'custom',cycleHours:'',nextReset:'2026-12-12 19:00'}),qx('far',{nextReset:'2026-12-16'})]);
  as.equal(r2.find(r=>r.id==='wk').state,'under');as.equal(r2.find(r=>r.id==='cu').why,'Large share unused · reset within 48h');
  as.equal(r2.find(r=>r.id==='far').state,'ok','date-only reset ~4 days away is not near');
  // P4a: a cap from the pool's own expiry is named as expiry, not access end.
  let i=U.ubCreditInfo(cx({used:8000,expires:'2026-12-13 04:00'}),NOW);
  as.equal(i.pace.capWhat,'expiry');as.equal(i.why,'Ahead of pace · may run out before it ends');
  i=U.ubCreditInfo(cx({used:8000}),NOW,true,U.parseBD('2026-12-13 04:00'));as.equal(i.pace.capWhat,'access end');
  // P4b: an ended pool's deadline is its past end, never a future reset.
  i=U.ubCreditInfo(cx({expires:'2026-12-11 16:00'}),NOW);as.equal(i.deadline.what,'Ended');as.ok(i.deadline.ms<NOW);
  // P4c: access ended -> the pool is history ("Access ended"), not OVER-USE.
  i=U.ubCreditInfo(cx({used:8000}),NOW,true,NOW-600000);as.equal(i.ended,true);as.equal(i.why,'Access ended');as.equal(i.deadline.what,'Access ended');
  // One set of rows: the sheet's rows are the board's rows plus ended history (credit and Duet).
  const sx=sub({creditPools:[cx({id:'live'}),cx({id:'gone',expires:'2026-12-11 16:00'})],duet:{weekly:{limit:10000,used:2000,reset:'2026-12-18 16:00',recordedAt:new Date(NOW-30*H).toISOString()},daily:null,expires:''}});
  const pr=U.ubPoolRows(sx,NOW),br=U.ubBoardRows({subs:[sx],quotas:[],milestones:[]},NOW);
  as.deepEqual(pr.filter(r=>!r.history).map(r=>[r.id,r.state,r.why]),br.map(r=>[r.id,r.state,r.why]));
  as.deepEqual(pr.filter(r=>r.history).map(r=>r.id),['gone']);as.equal(pr.find(r=>r.duet).why,'Old reading');
  // M7: at the limit the estimate is kept (0%/day).
  i=U.ubCreditInfo(cx({used:10000}),NOW);as.equal(i.why,'At limit');as.ok(i.pace&&i.pace.perDay===0);
  // P5: only a 5-hour reset unused -> a weekly block does not count; under 24h of verified access is No.
  const wk=[qx('w',{used:'95',nextReset:'2026-12-15 16:00'})];
  let v=U.ubResetValue(wk,NOW,null,['5h']);as.equal(v.blocked,false);as.equal(v.naturalKind,'5h');
  v=U.ubResetValue(wk,NOW,null,['full']);as.equal(v.blocked,true);as.equal(v.spendTime,true);
  v=U.ubResetValue([qx('w',{used:'95',nextReset:'2026-12-15'})],NOW,NOW+3*H,['full']);as.equal(v.spendTime,false);
 }
 {
  // P6: resets past the 20 read are reported, not dropped silently.
  const ps=html.slice(html.indexOf('const UP_PROV_RE='),html.indexOf('/*USAGE-PARSER-END*/'));
  const {upParseResets}=new Function(pb[0]+ps+';return {upParseResets};')();
  const r=upParseResets('Usage limit resets\n'+Array(21).fill('Full reset (Weekly) · Expires Dec 15, 10:00 AM (GMT+6)').join('\n'),'2026-12-12 10:00');
  as.equal(r.items.length,20);as.ok(/^1 more full reset was not read/.test(r.notes[0]),r.notes[0]);
 }
 // Review 5 of bf146f7e (Q1, Q2, Q4, Q6): SYNTHETIC only.
 {
  const sub=o=>Object.assign({id:'x1',provider:'Claude',plan:'X',emails:'',status:'keep'},o);
  const cx=o=>Object.assign({},good,{id:'x9',limit:10000,used:0,resetAt:'',windowHours:24,recordedAt:iso},o);
  // Q1: a 24h window that starts right now is too early to call, not UNDER (credit, first use, custom quota).
  as.equal(U.ubCreditInfo(cx({resetAt:'2026-12-13 16:00'}),NOW).state,'ok');
  as.equal(U.ubCreditInfo(cx({firstUseAt:'2026-12-12 16:00'}),NOW).state,'ok');
  as.equal(U.ubBoardRows({subs:[sub()],quotas:[{id:'c24',subId:'x1',model:'m',window:'custom',cycleHours:'24',used:'0',nextReset:'2026-12-13 16:00',usageReading:{recordedAt:iso}}],milestones:[]},NOW)[0].state,'ok');
  as.equal(U.ubCreditInfo(cx({resetAt:'2026-12-12 20:00'}),NOW).state,'under','late in a 24h window with all left is still UNDER');
  // Q2: a passed credit reset shows its own past date, also when a later verified access end exists.
  let i=U.ubCreditInfo(cx({windowHours:168,used:2000,resetAt:'2026-12-12 10:00'}),NOW);as.equal(i.deadline.what,'Reset passed');
  i=U.ubCreditInfo(cx({windowHours:168,used:2000,resetAt:'2026-12-12 10:00'}),NOW,true,U.parseBD('2026-12-20 16:00'));as.equal(i.deadline.what,'Reset passed');
  i=U.ubCreditInfo(cx({firstUseAt:'2026-12-11 08:00'}),NOW);as.equal(i.deadline.what,'Window ended');
  // Q4: a cancelled plan's pools are history (sheet), never a risk state.
  const r=U.ubPoolRows(sub({status:'cancelled',creditPools:[cx({windowHours:168,used:8000,resetAt:'2026-12-18 16:00'})]}),NOW)[0];
  as.deepEqual([r.state,r.why,r.history,r.info.pace],['stale','Plan cancelled',true,null]);
  // Q6: short verified access is reported as such; a 5-hour-only reset uses a 1h threshold.
  let v=U.ubResetValue([{id:'w',subId:'x1',window:'weekly',used:'95',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso}}],NOW,NOW+3*H,['full']);
  as.deepEqual([v.spendTime,v.shortAccess],[false,true]);
  v=U.ubResetValue([{id:'f',subId:'x1',window:'5h',used:'95',nextReset:'2026-12-12 20:00',usageReading:{recordedAt:iso}}],NOW,null,['5h']);
  as.deepEqual([v.blocked,v.spendTime,v.needMs],[true,true,H]);
 }
 // Review 6 of 2ee93850 (S1, S2, S5, S7) and the owner's UNDER-USE rule: SYNTHETIC only.
 {
  const sub=o=>Object.assign({id:'y1',provider:'Claude',plan:'Y',emails:'',status:'keep'},o);
  const cy=o=>Object.assign({},good,{id:'y9',limit:10000,used:0,resetAt:'',windowHours:24,recordedAt:iso},o);
  const END2=U.parseBD('2026-12-12 18:00'),N1=NOW+60000;
  const quota=(used,t)=>U.ubBoardRows({subs:[sub({endDate:'2026-12-12 18:00',endDateVerified:true})],quotas:[{id:'c24',subId:'y1',model:'m',window:'custom',cycleHours:'24',used,nextReset:'2026-12-13 16:00',usageReading:{recordedAt:new Date(t-60000).toISOString()}}],milestones:[]},t)[0].state;
  // S5: access ends in 2h on a 24h window. Nothing used: UNDER at minute 0 and minute 1. 5% used: OK at both.
  for(const t of [NOW,N1]){
   as.equal(U.ubCreditInfo(cy({resetAt:'2026-12-13 16:00'}),t,true,END2).state,'under','capped 24h credit, nothing used');
   as.equal(U.ubCreditInfo(cy({resetAt:'2026-12-13 16:00',used:500}),t,true,END2).state,'ok','capped 24h credit, fast start');
   as.equal(quota('0',t),'under');as.equal(quota('5',t),'ok');
  }
  // The rule keeps an uncapped fresh window OK and an uncapped 12% at 43% elapsed on pace (D2, Q1).
  as.equal(U.ubCreditInfo(cy({resetAt:'2026-12-13 16:00'}),N1).state,'ok');
  // S1: a 5h block with 5h and weekly resets unused presses the 5h reset: 1h threshold.
  let v=U.ubResetValue([{id:'f',subId:'y1',window:'5h',used:'96',nextReset:'2026-12-12 19:00',usageReading:{recordedAt:iso}},{id:'w',subId:'y1',window:'weekly',used:'19',nextReset:'2026-12-18 16:00',usageReading:{recordedAt:iso}}],NOW,NOW+2*H,['5h','weekly']);
  as.deepEqual([v.blocked,v.pressKind,v.spendTime],[true,'5h',true]);
  // S7: a date-only natural reset two days ahead is surely 24h+ away; one tomorrow is undecided; today is No.
  const wk=d=>[{id:'w',subId:'y1',window:'weekly',used:'97',nextReset:d,usageReading:{recordedAt:iso}}];
  as.equal(U.ubResetValue(wk('2026-12-14'),NOW,null,['weekly']).spendTime,true);
  as.equal(U.ubResetValue(wk('2026-12-13'),NOW,null,['weekly']).spendTime,null);
  as.equal(U.ubResetValue(wk('2026-12-12'),NOW,null,['weekly']).spendTime,false);
  // S2: the same expiry in two spellings is one reset.
  const m6=U.ubMergeResets([{id:'r1',kind:'weekly',expires:'2026-12-15T12:00',status:'unused'}],[{kind:'Weekly',expires:'2026-12-15 12:00'}],i=>'n'+i);
  as.deepEqual([m6.added,m6.known],[0,1]);
 }
 // Render and write paths for review 3 and 4 (static source checks; Chromium covers behaviour in use_before_smoke).
 as.ok(html.includes('if(stableStorage&&!storeIsCurrent()){alert(STALE_TAB_MESSAGE);return false;}'),'M1/M2 commit-time guard');
 as.ok(html.includes('const items=ubPoolRows(s,now).filter(r=>!r.duet).map(row=>{')&&html.includes("promo=s.duet,rows=ubPoolRows(s,now).filter(r=>r.duet);"),'P3/P4 sheet uses the board rows');
 as.equal((html.match(/ubStatusMarkup\(/g)||[]).length,5,'one status renderer: defined once, used by board, credit sheet, Duet sheet and the open-sheet live refresh');
 as.ok(html.includes('refreshOpenSheetStatus();')&&html.includes("dlg.querySelectorAll('[data-ub-sub]')"),'S9 open sheet refreshes with the board');
 as.ok(html.includes('raw===null?!storeKeySeen&&!data.meta.revision')&&html.includes('lastSaved=true;storeKeySeen=true;'),'S6 vanished stored copy is not a first run');
 as.ok(html.includes("left for ${span}")&&html.includes('Balance unknown · minimum $'),'S3 minutes, S8 unknown balance');
 as.ok(html.includes('.duet-card dd small{display:block')&&html.includes('.btn.ub-toggle{min-height:44px'),'Q5/Q7 sheet lines and toggle target');
 as.equal((html.match(/if\(prev\)for\(const k of Object\.keys\(prev\)\)if\(!Object\.prototype\.hasOwnProperty\.call\(entry,k\)\)ubSetOwn\(entry,k,prev\[k\]\);/g)||[]).length,1,'P7/S4 edit keeps unknown own fields');
 as.ok(html.includes("dlg.querySelectorAll('[data-reset-inv]')")&&html.includes('const p=resetLiveParts(s,now);'),'T2/T4 reset inventory refreshes from the same parts as its first render');
 as.ok(!/\(k in (entry|promo|w)\)/.test(html),'S4 no prototype-sensitive key check in the editor merges');
 as.ok(!html.includes('promo.recordedAt=new Date().toISOString();'),'M9 Duet save no longer re-stamps unconditionally');
 as.ok(!/fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|document\./.test(b5[1]),'use-before block stays pure');
 // 3.6.3 M1–M8 & R1–R8 hardening checks (D-01–D-08).
 as.ok(Number.isNaN(U.ubUsed(false))&&Number.isNaN(U.ubUsed(true))&&Number.isNaN(U.ubUsed([]))&&Number.isNaN(U.ubUsed([50])),'R2/R6 ubUsed rejects booleans and arrays');
 as.strictEqual(U.ubUsed(0),0);as.strictEqual(U.ubUsed('0'),0);as.ok(Number.isNaN(U.ubUsed('   ')));
 as.ok(html.includes('http-equiv="Content-Security-Policy"'),'M3 base index.html has CSP meta');
 as.ok(html.includes('function guardWriteEntry('),'R7 centralized entry guard');
 as.ok(!html.includes("alert('Paste import failed: '+e.message)")&&!html.includes("alert('Import failed: '+err.message)"),'R8 no raw JSON.parse error echo');
 as.ok(read('ocr-preview/ocr-ui.js').includes('safeOcrMessage')&&!read('ocr-preview/ocr-ui.js').includes('+error.message')&&!read('ocr-preview/ocr-ui.js').includes('=error.message')&&!read('ocr-preview/ocr-ui.js').includes('announceSave(error.message)'),'R8 OCR UI safe error messages');
 as.ok(read('ocr-preview/ocr-bridge.js').includes('safeBridgeError')&&read('ocr-preview/ocr-bridge.js').includes('await commitLocked(next,stillOwned,snap)')&&read('ocr-preview/ocr-bridge.js').includes('function guardOpen()')&&read('ocr-preview/ocr-bridge.js').includes('function isCurrent()')&&read('ocr-preview/ocr-bridge.js').includes('account:planAccountText(s)'),'R8/R3/R1/R7/I8 OCR bridge safe errors, Web Lock commit with base snapshot, open/current guards, planAccountText, and ownership');
 as.ok(read('ocr-preview/ocr-ui.js').includes('saveToken++')&&read('ocr-preview/ocr-ui.js').includes('stillOwned')&&read('ocr-preview/ocr-ui.js').includes('stopActiveWorker')&&read('ocr-preview/ocr-ui.js').includes('try{await worker.terminate();}catch(_){}')&&read('ocr-preview/ocr-ui.js').includes('returnFocusEl'),'R1/R7/R8/M5/I5 OCR UI ownership token, single active worker, safe worker teardown, and opener focus return');
 as.ok(read('ocr-preview/ocr-sw.js').includes("const appUrl=new URL('./',scope).href")&&read('ocr-preview/ocr-sw.js').includes('if(isAppDocument(reqUrl))')&&read('ocr-preview/ocr-sw.js').includes('(await cache.match(appUrl))'),'R4 OCR SW caches and serves appUrl ./ offline while scoping app document');
 as.ok(sw.includes('function isAppDocument(url)')&&sw.includes("const ASSETS=['./','./manifest.webmanifest','./icon-192.png','./icon-512.png']")&&sw.includes("if(isAppDocument(url))"),'R4/M5 manual sw.js precaches single canonical ./ entry and scopes app document');
 as.ok(html.includes('const hasWebLocks=')&&html.includes("const WRITE_LOCK='ai-quota-control-center-v1-write'")&&html.includes('navigator.locks.request(WRITE_LOCK')&&html.includes('const expectedSnapshot=baseSnapshot!==null?baseSnapshot:JSON.stringify(data)')&&html.includes("if(stillOwned&&!stillOwned())return 'cancelled'")&&html.includes("outcome='unverified'"),'R1/R2/R3/R8 fail-closed Web Locks + base snapshot + ownership + honest read-back unverified status');
 as.ok(html.includes('function validRenewDayStrict(')&&html.includes('function validRenewDay(')&&html.includes('function validRevision(')&&html.includes('function optStr(')&&html.includes('function optBool(')&&html.includes('function optDate(')&&html.includes('function validCycleHours(')&&html.includes('function validCycleHoursLegacy(')&&html.includes('function validUsageReading('),'R2/R5 strict editor renewDay/cycleHours, legacy-compatible load/import, dates, revision, meta/bool, provenance, optional strings');
 as.ok(html.includes('curRev>=Number.MAX_SAFE_INTEGER?1:curRev+1')&&html.includes('if(!validDataset(candidate))throw new Error'),'R2/R5 safe revision wrap and final candidate validation');
 as.ok(html.includes("res==='lock_unavailable'||res==='lock_failed'")&&html.includes("return 'lock_unavailable'"),'R8 isolated lock failure/unavailable handling');
 as.ok(html.includes("$('#filePicker').addEventListener('cancel'")&&html.includes("input.value='';")&&html.includes('MAX_BACKUP_FILE_BYTES=16*1024*1024'),'R1/R5/R7 filePicker cancel, immediate reset, and 16MB UTF-8 limit');
 as.ok(html.includes("if(!root.querySelector('button[data-tab]'))")&&html.includes("const t=$('#appview [data-quota-list]')")&&html.includes("else if(b.dataset.tab){changeTab(b.dataset.tab);focusSectionHeading($('#appview'));}")&&html.includes('replaceKeepingFocus(el,usagePanelHTML())')&&html.includes('aria-labelledby="cockpitDialogTitle"'),'I5/M7 nav, Quotas toggle, content tab shortcuts, Paste Usage focus, and dynamic dialog labelling');
 as.ok(html.includes('const stale=Number.isFinite(remaining)&&quotaLastSaved(q,now,day);')&&html.includes('function ubReadingMs(q)')&&html.includes('renderQuotaList(true)')&&html.includes('function resetWithinAccess('),'R6 unified provenance/freshness and access-end cap across board, KPI, sheet, weekly tiles, startCheck, and detailed list tick');
 as.ok(html.includes('if(editor)editor.cancelled=true;')&&html.includes('if(editor)editor.editToken++;')&&html.includes('const seq=++usageSeq,myTabSeq=tabSeq,owned=')&&html.includes("if(t!==tab){++tabSeq;++usageSeq;++fileImportSeq;++editorOpenSeq;fileImportTab=null;if(fileImportLaunch&&fileImportLaunch!=='stale')fileImportLaunch='stale';}"),'R1 immediate closeSheet, editor input/change, tab switch, and usageDraft cancel/change ownership');
 as.ok(html.includes("return row.duet?'d:'+row.subId+':'+row.key:'c:'+row.subId+':'+(row.c?row.c.id:'');"),'I5 nested board row keys include plan ID');
 as.ok(html.includes('input::placeholder,textarea::placeholder{color:#486169;opacity:1}')&&html.includes('.sheet-close{border:0;background:#f0f3f9;color:var(--muted);width:44px;height:44px;min-width:44px;min-height:44px;'),'M6/M7 explicit >=4.5:1 placeholder color/opacity and 44x44 .sheet-close');
 as.ok(!html.includes('[data-quota-view="overview"] .home-filter-chips .chip{white-space:normal;min-height:40px'),'M6 Home filter chips >=44px');
 as.ok(html.includes("navigator.locks.request('si-public-resets-v1-write'")&&html.includes("navigator.locks.request(LAST_SEEN_VERSION_KEY+'-write'"),'M2/R3/R7 auxiliary si-public-resets-v1 and LAST_SEEN_VERSION_KEY writes gated and serialized under Web Locks');
 as.ok(html.includes("const allowedEntry=entryTab==='backup'||(entryTab==='overview'&&!data.subs.length)")&&html.includes('if(el&&el.validity&&el.validity.badInput)')&&html.includes('editorOpenSeq===myEditSeq&&!editor'),'R8 D01 badInput guard, D02 empty-Home/Backup file import ownership, D03 duplicate editorOpenSeq ownership');
 as.ok(html.includes("if(identityChanged||(prevPassed&&String(previous.nextReset??'')!==String(obj.nextReset??'')&&!usedUpdated))delete obj.usageReading;")&&html.includes('const fresh=age>=0&&age<(q.window===\'5h\'?5:24)*3600000;')&&html.includes("s.status==='cancelled'"),'R8 D04 cleared passed reset drops stale provenance, D05 weeklyPriority freshness, D06 cancelled plan Last saved');
 as.ok(html.includes("if(was==='editor'){if(typeof overlayNext!=='function')returnToProvider=null;closeSheetCore();}")&&html.includes("short:`${s.plan} · expected renewal day`,acct:planAccountText(s)")&&html.includes('function datesLiveParts()'),'R8 D07 cancel focus return, D08 Dates account disambiguation, D09 Dates live tick refresh');
 as.ok(read('ocr-preview/ocr-ui.js').includes('if(!dims)throw safeOcrError(')&&read('ocr-preview/ocr-ui.js').includes('for(let hops=0;hops<128&&pos+4<=total;hops++)'),'R8 D10 bounded multi-marker JPEG dimensions check and fail-closed rejection');
 as.ok(read('scripts/verify-ocr-hosting.cjs').includes('requiredPrecache')&&read('scripts/verify-ocr-hosting.cjs').includes('--revision')&&read('.github/workflows/verify.yml').includes('--revision')&&read('.github/workflows/firebase-hosting-release.yml').includes('--revision'),'R8 D11 SW precache asset set check and D12 expected revision SHA check');
 as.ok(html.includes('function planStatusKnown(v){return typeof v===\'string\'&&Object.hasOwn(statusNames,v);}')&&html.includes('function poolDisambigSuffix(q,siblings)')&&html.includes('function updatePublicResetStatus()')&&html.includes('releaseOverlay(()=>{render();restoreDialogOpener();})')&&html.includes("if(b.dataset.quick){if(!guardWriteEntry('edit'))return;")&&html.includes('editorOpenSeq===myEditSeq&&!overlayMode&&!editor'),'R9 F03-F08 nested overlay ownership, Pin focus return, pool scope/ordinal disambiguation, Dates cached tick, pre-overlay guard, and prototype-safe statusNames');
 // D10 behavioral check: readImageDimensions parses JPEG SOF0 past 64 KiB EXIF/APP1 via bounded marker hops and returns null on corrupt data.
 {
  const ocrSrc=read('ocr-preview/ocr-ui.js');
  const fnStart=ocrSrc.indexOf('async function readImageDimensions(file){');
  const fnEnd=ocrSrc.indexOf('\nasync function scan(file){',fnStart);
  as.ok(fnStart>0&&fnEnd>fnStart,'extract readImageDimensions');
  const fn=require('node:vm').runInNewContext('('+ocrSrc.slice(fnStart,fnEnd)+')',{DataView,Number,Math});
  // Build JPEG: SOI + 2x 36000-byte APP1 segments (>72 KiB total) + SOF0 (width=7000, height=4000) + EOI.
  const segLen=36000;
  const jpeg=Buffer.alloc(2+(2+segLen)*2+11+2);
  let p=0;
  jpeg.writeUInt16BE(0xffd8,p);p+=2;
  for(let k=0;k<2;k++){jpeg.writeUInt16BE(0xffe1,p);jpeg.writeUInt16BE(segLen,p+2);p+=2+segLen;}
  jpeg.writeUInt16BE(0xffc0,p);jpeg.writeUInt16BE(9,p+2);jpeg[p+4]=8;jpeg.writeUInt16BE(4000,p+5);jpeg.writeUInt16BE(7000,p+7);p+=11;
  jpeg.writeUInt16BE(0xffd9,p);
  const mkFile=buf=>({size:buf.length,slice:(a,b)=>({async arrayBuffer(){const s=buf.subarray(a,b);return s.buffer.slice(s.byteOffset,s.byteOffset+s.byteLength);}})});
  Promise.all([fn(mkFile(jpeg)),fn(mkFile(Buffer.from('not-an-image')))]).then(([big,bad])=>{
   as.deepEqual(big,{width:7000,height:4000},'D10 JPEG >64KiB APP1 dimensions');
   as.equal(bad,null,'D10 invalid image returns null for fail-closed rejection');
  }).catch(err=>{console.error(err);process.exit(1);});
 }
 as.ok(html.includes("if(!row||typeof row!=='object'||Array.isArray(row))return `${section}, row ${index+1} — entry must be an object.`"),'D02 importDateError guards null/non-object rows');
 as.ok(html.includes("setTimeout(()=>done('pending'),4000)"),'D03 SW update check timeout stays pending while installing');
 as.ok(html.includes('.public-resets a{display:inline-flex;align-items:center;min-height:44px;min-width:44px'),'D15 announcement source link >= 44px');
 as.ok(read('ocr-preview/ocr-ui.js').includes('async function readImageDimensions(file)'),'D13 OCR header dimensions check before bitmap decode');
 as.ok(read('ocr-preview/ocr-bridge.js').includes('if(!guardOpen())return;')&&read('ocr-preview/ocr-bridge.js').includes("if(lastCommitStatus==='unverified')"),'D08/D10 OCR bridge fromEditor guard and unverified read-back status');
 // D04 + D05(R10) + D12 unit & perf checks: blank usage -> blockedUnknown=true; fresh weekly 40% + stale 5h 98% -> blockedUnknown=true; 250 date-only pools evaluate fast (<100ms).
 as.equal(U.ubResetValue([{window:'weekly',used:'',nextReset:'2026-12-17 16:00'}],NOW).blockedUnknown,true,'D04 blank weekly reading marks blockedUnknown');
 as.equal(U.ubResetValue([{window:'weekly',used:'40',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'manual'}},{window:'5h',used:'98',nextReset:'2026-12-14 14:00',usageReading:{recordedAt:new Date(NOW-6*H).toISOString(),source:'manual'}}],NOW).blockedUnknown,true,'D05 fresh weekly <90% + stale 5h must report blockedUnknown=true');
 as.equal(U.ubResetValue([{window:'weekly',used:'40',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'manual'}},{window:'5h',used:'20',nextReset:'2026-12-14 14:00',usageReading:{recordedAt:iso,source:'manual'}}],NOW).blockedUnknown,false,'D05 all relevant pools fresh <90% reports blockedUnknown=false');
 as.ok(html.includes('function canonicalUsedText(v)')&&html.includes('if(fileImportLaunch&&fileImportLaunch!==\'stale\')fileImportLaunch=\'stale\'')&&html.includes("cockpitQuotaMode==='grid'")&&html.includes('try{render();}catch(_){}')&&html.includes("window.addEventListener('offline',updatePublicResetStatus)")&&html.includes('min-height:44px;font-size:13px'),'R10 D02/D03/D04/D06/D09/D10 canonical numeric display, stale picker launch invalidation, Paste view ownership, isolated render error boundary, connectivity status-only update, and 44px .form-select');
 as.ok(sw.includes('caches.open(CACHE).then(cache=>cache.match(appUrl))')&&sw.includes('event.waitUntil(caches.open(CACHE).then(cache=>cache.put(appUrl,c))')&&!sw.includes('caches.match('),'R10 D07 sw.js scopes fallback to current CACHE and tracks navigation cache.put via event.waitUntil');
 as.ok(read('scripts/build-ocr-preview.cjs').includes(`'<title>AI Quota Control · v${version}'`)&&read('scripts/verify-ocr-hosting.cjs').includes('expectedTitle')&&read('ocr-preview/ocr-ui.js').includes('${sc} #${sameScope.indexOf(p)+1}'),'R10 D08 OCR same-scope ordinal disambiguation and D11 Production title version assertion');
 as.ok(read('.github/workflows/verify.yml').indexOf('npm run build:hosting')<read('.github/workflows/verify.yml').indexOf('browser_smoke.py')&&read('tests/browser_smoke.py').includes("DIST=ROOT/'dist'"),'R10 D12 CI builds dist/ before browser_smoke.py and browser_smoke.py serves/reads dist/');
 // F01(R10) unit check: date-only access end whose earliest (11h) < 24h <= latest (35h) returns spendTime=null (Unknown).
 {
  const dec30_13=Date.UTC(2026,11,30,7,0); // 2026-12-30 13:00 Dhaka
  const dec31={ms:Date.UTC(2026,11,30,18,0),dateOnly:true,ymd:'2026-12-31'};
  const f01=U.ubResetValue([{window:'weekly',used:'97',nextReset:'2027-01-02 12:00',usageReading:{recordedAt:new Date(dec30_13-30*60000).toISOString(),source:'manual'}}],dec30_13,dec31,['weekly']);
  as.equal(f01.blocked,true,'F01 weekly 97% is blocked');
  as.equal(f01.spendTime,null,'F01 date-only access end straddling 24h threshold must be Unknown (null)');
 }
 as.ok(html.includes('function resetExceedsEnd(r,end)')&&html.includes('const launchSeq=++fileImportSeq;')&&html.includes("typeof s.provider==='string'")&&html.includes('const cancelledOpen=tab===\'subscriptions\'&&$(\'#cancelledPlans\')?.open;')&&html.includes('if(lc&&lc.textContent!==lt)lc.textContent=lt;')&&read('ocr-preview/ocr-ui.js').includes("['appview','sheetFields']"),'R10 final polish F01-F09 checks');
 {
  const subs250=[],qs250=[];
  for(let i=0;i<250;i++){subs250.push({id:'p'+i,provider:'Claude',plan:'Plan '+i,emails:'',status:'keep'});qs250.push({id:'q'+i,subId:'p'+i,model:'W',window:'weekly',used:String(i%95),nextReset:'2026-12-15',usageReading:{recordedAt:iso,source:'manual'}});}
  const t0=Date.now();const r250=U.ubBoardRows({subs:subs250,quotas:qs250,milestones:[]},NOW);const dt=Date.now()-t0;
  as.equal(r250.length,250);as.ok(dt<100,`D12 250 date-only pools took ${dt}ms (expected <100ms)`);
 }
 as.ok(!html.includes('timezone "')&&!html.includes('not understood: "'),'R8 no raw timezone/reset interpolation');
 // D03/D06/D07 unit tests: provenance source filtering, stale pace suppression, & cycleHours legacy vs out-of-range bounds.
 as.equal(U.ubReadingMs({usageReading:{recordedAt:iso,source:'bogus'}}),null,'D06 ubReadingMs rejects unknown source');
 as.ok(Number.isFinite(U.ubReadingMs({usageReading:{recordedAt:iso,source:'manual'}})),'D06 ubReadingMs accepts manual source');
 as.ok(Number.isFinite(U.ubReadingMs({usageReading:{recordedAt:iso}})),'D06 ubReadingMs keeps compatibility with undated-source fixtures');
 as.equal(U.ubResetValue([{window:'weekly',used:'95',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'unknown'}}],NOW).blocked,false,'D06 bogus provenance source cannot prove blocked');
 as.equal(U.ubBoardRows({subs:[{id:'s1',provider:'Claude',plan:'P',emails:'',status:'keep'}],quotas:[{id:'q1',subId:'s1',model:'M',window:'weekly',used:'20',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:new Date(NOW-48*H).toISOString(),source:'manual'}}],milestones:[]},NOW)[0].pace,null,'D06 stale weekly reading suppresses pace estimate');
 as.ok(U.ubBoardRows({subs:[{id:'s1',provider:'Claude',plan:'P',emails:'',status:'keep'}],quotas:[{id:'q1',subId:'s1',model:'M',window:'custom',cycleHours:'9000',used:'10',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'manual'}}],milestones:[]},NOW)[0].pace!==null,'D03 legacy 9000h cycleHours keeps pace compatibility');
 as.equal(U.ubBoardRows({subs:[{id:'s1',provider:'Claude',plan:'P',emails:'',status:'keep'}],quotas:[{id:'q1',subId:'s1',model:'M',window:'custom',cycleHours:'99999999999999',used:'10',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'manual'}}],milestones:[]},NOW)[0].pace,null,'D07 out-of-range huge cycleHours produces no pace');
 as.equal(U.ubBoardRows({subs:[{id:'s1',provider:'Claude',plan:'P',emails:'',status:'keep'}],quotas:[{id:'q1',subId:'s1',model:'M',window:'custom',cycleHours:'0.001',used:'10',nextReset:'2026-12-17 16:00',usageReading:{recordedAt:iso,source:'manual'}}],milestones:[]},NOW)[0].pace,null,'D07 out-of-range tiny cycleHours produces no pace');
 as.ok(!html.includes('min-height:42px'),'M6 base .btn minimum height >= 44px');
 as.ok(html.includes('Quotas, row ')&&!html.includes('String(badCycle.model)'),'R8 badCycle alert reports row index without raw model echo');
 as.ok(html.indexOf('</main>')<html.indexOf('<footer class="footnote"'),'M7 footer outside main landmark');
 as.ok(!html.includes('#8b9afa'),'M7 no low-contrast focus ring');
 as.ok(html.includes('word-spacing:.10em'),'M6 Bangla word-spacing >= 0.10em');
 const fbLive=JSON.parse(read('firebase.ocr-live.json'));
 as.deepEqual(fbLive,{hosting:{...fb.hosting,public:'dist-ocr'}},'M3/M8 firebase.ocr-live.json matches firebase.json');
 as.ok(fb.hosting.headers.some(r=>r.source==='**'&&r.headers.some(h=>h.key==='Content-Security-Policy'&&h.value.includes("frame-ancestors 'none'"))),'M3 Firebase CSP header');
 // v3.8.0 Quick links & resources static invariants (I3, I5, I10, M3, M6).
 as.ok(html.includes('data-quick-links-box')&&html.includes('function quickLinksCard()')&&html.includes('let publicResetsOpen=false,quickLinksOpen=false;'),'v3.8.0 quickLinksCard & memory-only quickLinksOpen present');
 as.ok(html.includes("connect-src 'self';"),'v3.8.0 base CSP connect-src remains self only');
 as.ok(html.includes('rel="noopener noreferrer" referrerpolicy="no-referrer"'),'v3.8.0 static links enforce noopener noreferrer and no-referrer');
 as.ok(html.indexOf('${quickLinksCard()}')>html.indexOf('data-public-resets-box')&&html.indexOf('${quickLinksCard()}')<html.indexOf('<h2>More dates</h2>'),'v3.8.0 quickLinksCard placed between Public reset announcements and More dates heading (I5)');
 console.log('PASS: use-before board order (22 pools, 6 resets, 3 credit pools + Duet), pace math, states, reset/credit validation, paste merge — synthetic only');
}
require('./use_before_oracle.cjs');
