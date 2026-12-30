'use strict';
// Builds dist-ocr/ for Firebase Preview or Production. It never touches the manual dist/ bundle.
// Pinned engine packages must be installed first:
//   npm install --no-save tesseract.js@6.0.1 tesseract.js-core@6.0.0 @tesseract.js-data/eng@1.0.0
// (or point OCR_MODULES_DIR at a node_modules folder that has them).
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),out=path.join(root,'dist-ocr');
const production=process.argv.includes('--production');
const mods=process.env.OCR_MODULES_DIR?path.resolve(process.env.OCR_MODULES_DIR):path.join(root,'node_modules');
const pins={'tesseract.js':'6.0.1','tesseract.js-core':'6.0.0','@tesseract.js-data/eng':'1.0.0'};
for(const [name,ver] of Object.entries(pins)){
 const p=path.join(mods,name,'package.json');
 if(!fs.existsSync(p))throw new Error(`Missing ${name}@${ver}. Run the npm install --no-save line in this file's header.`);
 const got=JSON.parse(fs.readFileSync(p,'utf8')).version;
 if(got!==ver)throw new Error(`${name} is ${got}, expected exactly ${ver}`);
}
const shell=['sw.js','manifest.webmanifest','icon-192.png','icon-512.png'];
const engine=[
 ['tesseract.js/dist/tesseract.min.js','ocr/tesseract.min.js'],
 ['tesseract.js/dist/worker.min.js','ocr/worker.min.js'],
 ['tesseract.js-core/tesseract-core-simd-lstm.wasm.js','ocr/core/tesseract-core-simd-lstm.wasm.js'],
 ['tesseract.js-core/tesseract-core-lstm.wasm.js','ocr/core/tesseract-core-lstm.wasm.js'],
 ['@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz','ocr/lang/eng.traineddata.gz'],
 ['tesseract.js/LICENSE.md','ocr/LICENSES/tesseract.js-LICENSE.md','optional'],
 ['tesseract.js-core/LICENSE','ocr/LICENSES/tesseract.js-core-LICENSE','optional'],
 ['@tesseract.js-data/eng/README.md','ocr/LICENSES/tesseract.js-data-eng-README.md','optional']
];
fs.mkdirSync(out,{recursive:true});
const put=(dst,buf)=>{const f=path.join(out,dst);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,buf)};
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const manifest=[],expected=new Set();
// Preserve the tested Hosting bytes even when CI checks out source with LF line endings.
const previewText=name=>fs.readFileSync(path.join(root,name),'utf8').replace(/\r?\n/g,'\r\n');
const ocrText=name=>fs.readFileSync(path.join(root,'ocr-preview',name),'utf8').replace(/\r\n/g,'\n');
let html=previewText('index.html');
const once=(a,b)=>{if(html.split(a).length!==2)throw new Error('Expected exactly one: '+a.slice(0,40));html=html.replace(a,()=>b)};
const revision=execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim();
if(!/^[0-9a-f]{40}$/.test(revision))throw Error('Invalid Git build revision');
once("const BUILD_REVISION='source';",`const BUILD_REVISION='${revision}';`);
const csp="default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' data: blob: https://si-resets.com/api/v1/trackers; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'";
const baseCsp='<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\' \'unsafe-inline\'; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data: blob:; connect-src \'self\'; object-src \'none\'; base-uri \'none\'; form-action \'none\'"/>';
once('const requestPublicResets=null;',`const requestPublicResets=()=>fetch('https://si-resets.com/api/v1/trackers',{
 cache:'no-store',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(10000)
});`);
once(baseCsp,'<meta http-equiv="Content-Security-Policy" content="'+csp+'"/>');
once('<title>AI Quota Control · Mobile PWA v3.7.1</title>','<title>AI Quota Control · v3.7.1'+(production?'':' · OCR Candidate')+'</title><link rel="stylesheet" href="ocr/ocr-review.css"/>');
once('<div id="usagePanel">${usagePanelHTML()}</div>','<div data-ocr-entry></div><div id="usagePanel">${usagePanelHTML()}</div>');
once('render();setInterval(refreshLive,30000);',ocrText('ocr-bridge.js')+'\nrender();setInterval(refreshLive,30000);');
once("if('serviceWorker' in navigator && location.protocol==='https:')","if('serviceWorker' in navigator && (location.protocol==='https:' || (location.protocol==='http:'&&location.hostname==='127.0.0.1')))");
once('</body>','<script src="ocr/ocr-evidence.js"></script><script src="ocr/ocr-ui.js"></script></body>');
const asset=(name,bytes)=>{put(name,bytes);expected.add(name)};
asset('index.html',Buffer.from(html));
for(const n of shell.filter(name=>name!=='sw.js'))asset(n,n==='manifest.webmanifest'?Buffer.from(previewText(n)):fs.readFileSync(path.join(root,n)));
const app=['ocr-ui.js','ocr-evidence.js','ocr-review.css'];
for(const name of app)asset('ocr/'+name,Buffer.from(ocrText(name)));
const cached=['./',...shell.filter(name=>name!=='sw.js').map(name=>'./'+name),...app.map(name=>'./ocr/'+name),
 ...engine.filter(([,dst,opt])=>!opt).map(([,dst])=>'./'+dst)];
for(const [src,dst,opt] of engine){
 const f=path.join(mods,src);
 if(!fs.existsSync(f)){if(opt)continue;throw new Error('Missing engine file '+src)}
 asset(dst,fs.readFileSync(f));
}
const swTemplate=ocrText('ocr-sw.js')
 .replace('__OCR_CACHE_CHANNEL__',production?'live':'candidate')
 .replace('/* CACHED_ASSETS */[]',JSON.stringify(cached));
const cacheInputs=cached.map(name=>name==='./'?'index.html':name.slice(2))
 .map(name=>[name,sha(fs.readFileSync(path.join(out,name)))]);
const cacheRevision=sha(Buffer.from(JSON.stringify([swTemplate,cacheInputs]))).slice(0,24);
asset('sw.js',Buffer.from(swTemplate.replace('__OCR_CACHE_REVISION__',cacheRevision)));
const files=[];(function walk(d){for(const e of fs.readdirSync(d,{withFileTypes:true})){const p=path.join(d,e.name);if(e.isDirectory())walk(p);else if(p!==path.join(out,'OCR-MANIFEST.json'))files.push(p)}})(out);
if(files.length!==expected.size||files.some(f=>!expected.has(path.relative(out,f).split(path.sep).join('/'))))throw Error('Unexpected candidate asset; use a clean isolated build output.');
for(const f of files.sort()){const b=fs.readFileSync(f);manifest.push({file:path.relative(out,f).split(path.sep).join('/'),bytes:b.length,sha256:sha(b)})}
const purpose=production?'OCR Production Hosting build':'OCR Preview test build; not production';
fs.writeFileSync(path.join(out,'OCR-MANIFEST.json'),JSON.stringify({purpose,engine:pins,files:manifest},null,1));
const bad=files.filter(f=>/private|backup|\.json$/i.test(path.basename(f))&&!/manifest\.webmanifest$/.test(f)&&!/OCR-MANIFEST\.json$/.test(f));
if(bad.length)throw new Error('Unexpected data-like file: '+bad.join(','));
console.log(manifest.map(m=>`${m.file}: ${m.bytes} bytes sha256 ${m.sha256.slice(0,12)}…`).join('\n'));
console.log(`PASS: dist-ocr built (${manifest.length+1} files, ${(manifest.reduce((a,m)=>a+m.bytes,0)/1048576).toFixed(1)} MB). Production dist/ untouched.`);
