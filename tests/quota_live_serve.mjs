// Synthetic local server for tests/quota_live_smoke.py: the real Worker with mocked providers. No real keys.
import http from 'node:http'; import fs from 'node:fs';
const src = fs.readFileSync(new URL('../quota-live/worker.js', import.meta.url),'utf8');
const worker = (await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))).default;
const env = { APP_TOKEN:'synthetic-app-token-0000000000', OPENROUTER_API_KEY:'x', TOKENHARBOR_API_KEY:'y' };
let mode = 'ok';
const real = {
 'https://openrouter.ai/api/v1/key': {data:{limit:null,limit_remaining:null,usage_daily:0.00000123,usage_weekly:1,usage_monthly:2,is_free_tier:true,free_model_daily_requests:{used:12,limit:50,remaining:38}}},
 'https://openrouter.ai/api/v1/models': {data:[{id:'made-up/'+'a'.repeat(100)+':free'},{id:'made-up/beta:free'}]},
 'https://tokenharbor.ai/api/cli/free-tier': {plan_name:'Agent',on_plan:true,plan_used_pct:41,used_pct:8,models:['made-up/gamma:free'],activated:true,reset_at:'2099-01-08T00:00:00Z'},
};
global.fetch = async url => new Response(mode==='fail'?'no':JSON.stringify(real[url]),{status:mode==='fail'?500:200});
http.createServer(async (rq,rs)=>{
  if (rq.url.startsWith('/__mode/')) { mode = rq.url.slice(8); return rs.end('ok'); }
  const r = await worker.fetch(new Request('http://127.0.0.1:8799'+rq.url,{method:rq.method,headers:rq.headers}), env);
  rs.writeHead(r.status, Object.fromEntries(r.headers)); rs.end(await r.text());
}).listen(8799,'127.0.0.1');
