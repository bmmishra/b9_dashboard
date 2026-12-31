const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const S=process.env.S, M=S+'/b9m', P=S+'/pyo/package';
const XLSX=fs.readFileSync('/home/user/b9_dashboard/tests/private/sheet_30dec.xlsx').toString('base64');
const mime=f=>f.endsWith('.js')?'text/javascript':f.endsWith('.html')?'text/html':f.endsWith('.wasm')?'application/wasm':f.endsWith('.json')?'application/json':'application/octet-stream';
(async()=>{
const b=await chromium.launch();
for(const vp of [{width:1280,height:900},{width:390,height:844}]){
const ctx=await b.newContext({viewport:vp});const pg=await ctx.newPage();const errs=[];
pg.on('pageerror',e=>errs.push(e.message));pg.on('console',m=>{if(m.type()==='error')errs.push('console: '+m.text())});
await ctx.route('**/*',r=>{const u=new URL(r.request().url());
  if(u.host==='cdn.jsdelivr.net')return r.abort();
  if(u.host==='b9.test'){const f=M+(u.pathname==='/'?'/index.html':u.pathname);return fs.existsSync(f)?r.fulfill({body:fs.readFileSync(f),contentType:mime(f),headers:f.endsWith('.html')?{'content-security-policy':"default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.jsdelivr.net/pyodide/; connect-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; frame-src 'self'"}:{}}):r.fulfill({status:404})}
  return r.fulfill({status:200,body:''})});
await ctx.exposeFunction('__xlsx',()=>XLSX);
await ctx.addInitScript(()=>{const calls=[];window.__calls=calls;const docs=window.__seed||{};window.__docs=docs;const subs={};
 const cell={'CIVIL ':{}};
 const mcp={callTool:async(s,n,i)=>{calls.push([s,n,JSON.stringify(i).slice(0,200)]);
  if(n==='download_file_content')return{content:[{type:'resource',resource:{blob:await window.__xlsx()}}]};
  if(n==='search_files')return{payload:{files:[]}};
  if(n==='create_file')return{payload:{id:'F'+calls.length,viewUrl:'https://drive.google.com/file/d/F'+calls.length+'/view'}};
  if(n==='get_values'){if(/A1:AZ15/.test(i.range))return{payload:{values:[['S.NO','Floors','Description','START DATE (19th Aug 26)','Target FINISH DATE (19th Aug 26)','R1- 26.08.2026','Status','REMARKS']]}};
    if(/A4:AZ4/.test(i.range))return{payload:{values:[['3','Basement','Sand Filling, PCC, RCC','26-Sep','06-Oct','','WIP','']]}};
    return{payload:{values:[[window.__written||'']]}}}
  if(n==='update_values'){window.__written=String(i.values[0][0]).replace(/^'/,'');return{payload:{status:'success'}}}
  if(n==='append_values')return{payload:{status:'success'}};return{}}};
 const sample={json:async p=>{if(/You route/.test(p)){const m=p.match(/Latest message: (.*)/)[1];
   if(/manpower on 30/i.test(m))return{intent:'manpower',floor:'',ws:'',date:'2026-12-30',date_to:''};if(/manpower this week/i.test(m))return{intent:'manpower',floor:'',ws:'',date:'2026-12-24',date_to:'2026-12-30'};if(/second floor manpower/i.test(m))return{intent:'manpower',floor:'Second floor',ws:'',date:'2026-12-30',date_to:''};if(/manpower on 5 jan/i.test(m))return{intent:'manpower',floor:'',ws:'',date:'2027-01-05',date_to:''};if(/mark/i.test(m))return{intent:'update',floor:'',ws:'',update:{tab:'CIVIL',row:4,find:'',column:'Status',value:'Completed'}};
   if(/second floor/i.test(m))return{intent:'delays',floor:'Second floor',ws:''};return{intent:'question'}}
   return{answer:'Third floor has 20 late tasks.',table:null}}};
 const doc=p=>(window.__seed&&!window.__seeded&&(Object.assign(docs,window.__seed),window.__seeded=1),{get:async()=>({exists:!!docs[p],data:()=>docs[p],metadata:{fromCache:false}}),set:async v=>{docs[p]=JSON.parse(JSON.stringify(v));(subs[p]||[]).forEach(f=>f({exists:true,data:()=>docs[p]}))},onSnapshot:(f)=>{(subs[p]=subs[p]||[]).push(f);setTimeout(()=>f({exists:!!docs[p],data:()=>docs[p],metadata:{fromCache:false}}),50);return()=>{}}});
 window.claude={use:async n=>({mcp,sample,db:{doc},user:{id:async()=>'u1',me:async()=>({name:'Tester'})}})[n]||null};});
await pg.goto('https://b9.test/');await pg.waitForTimeout(800);
await pg.click('#refresh');
await pg.waitForFunction(()=>/Dashboard refreshed|did not work/.test(document.getElementById('log').innerText),null,{timeout:120000});
await pg.waitForTimeout(1500);
const r1=await pg.evaluate(()=>({card:[...document.querySelectorAll('.card h3')].pop()?.innerText,xlRows:document.querySelectorAll('#shot-xl tr').length,xlHref:document.getElementById('pv-xl').href,htHref:document.getElementById('pv-ht').href,frameText:document.querySelector('#shot-ht iframe')?.contentDocument?.title,meta:[...document.querySelectorAll('.meta')].pop()?.innerText,sw:document.documentElement.scrollWidth}));
console.log(vp.width,JSON.stringify(r1));
await pg.screenshot({path:`${S}/b9m_${vp.width}.png`,fullPage:false});
if(vp.width===1280){
 const seed=await pg.evaluate(()=>window.__docs);
 const pg2=await ctx.newPage();const e2=[];pg2.on('pageerror',e=>e2.push(e.stack.slice(0,300)));
 await pg2.addInitScript(d=>{window.__seed=d},seed);
 await pg2.goto('https://b9.test/#dashboard');await pg2.waitForTimeout(4000);
 const r=await pg2.evaluate(()=>({body:document.body.innerText.slice(0,80),frame:!!document.getElementById('full'),inner:document.getElementById('full')?.contentDocument?.title,innerText:document.getElementById('full')?.contentDocument?.body?.innerText?.slice(0,120)}));
 console.log('dashboard tab:',JSON.stringify(r),'errors',e2);
 await pg2.screenshot({path:`${S}/b9m_full.png`});
 const pg3=await ctx.newPage();await pg3.goto('https://b9.test/#dashboard');await pg3.waitForTimeout(3000);
 console.log('empty tab:',await pg3.evaluate(()=>document.body.innerText.slice(0,120)));
}
if(vp.width===1280){
 await pg.fill('#q','Show delays');await pg.press('#q','Enter');await pg.waitForFunction(()=>/late/.test([...document.querySelectorAll('.card h3')].pop()?.innerText||''));
 console.log('delays:',await pg.evaluate(()=>[...document.querySelectorAll('.card h3')].pop().innerText));
 await pg.fill('#q','show delays on second floor');await pg.press('#q','Enter');await pg.waitForTimeout(1500);
 console.log('sf:',await pg.evaluate(()=>[...document.querySelectorAll('.card h3')].pop().innerText));
 for(const q of ['give me manpower on 30 december 2026','manpower this week','second floor manpower','manpower on 5 jan']){await pg.fill('#q',q);await pg.press('#q','Enter');await pg.waitForTimeout(2500);console.log('MP',q,'=>',(await pg.evaluate(()=>[...document.querySelectorAll('.card')].pop().innerText)).replace(/\n/g,' | ').slice(0,420))}
 await pg.fill('#q','mark civil row 4 completed');await pg.press('#q','Enter');await pg.waitForFunction(()=>/Update|not|did/.test([...document.querySelectorAll('.card h3')].pop()?.innerText||''));
 console.log('upd:',await pg.evaluate(()=>[...document.querySelectorAll('.card')].pop().innerText.slice(0,300)));
 await pg.click('button[data-chip="Yes, update"]');await pg.waitForFunction(()=>/Done|read-back|did not/.test([...document.querySelectorAll('.card h3')].pop()?.innerText||''));
 console.log('done:',await pg.evaluate(()=>[...document.querySelectorAll('.card')].pop().innerText.slice(0,300)));
 console.log('calls',JSON.stringify(await pg.evaluate(()=>window.__calls.map(c=>c[1]+':'+c[2].slice(0,90)))));
 await pg.screenshot({path:`${S}/b9m_chat.png`});
}
console.log('errors',errs);await ctx.close()}
await b.close()})();
