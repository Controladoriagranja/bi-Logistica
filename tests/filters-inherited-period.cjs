// DOM local; nenhuma conexão com a API ou sessão real.
const {chromium}=require('C:/Users/vchaves/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 try{
  const page=await browser.newPage();await page.setContent('<div id="host"></div>');
  await page.addScriptTag({content:fs.readFileSync(path.join(__dirname,'../assets/js/filters.js'),'utf8')});
  for(const field of ['mes','ano','semana','transportador'])for(const all of [true,false]){
   const result=await page.evaluate(({field,all})=>{
    document.getElementById('host').replaceChildren();
    const picker=new SuprimentosFilters(document.getElementById('host'),{relatorio:'frete',campos:[{codigo:'cliente',nome:'Cliente'},{codigo:'unidade',nome:'Unidade'},{codigo:'transportador',nome:'Transportador'}],periodo:{inicio:'2026-01-01',fim:'2026-12-09'}},new URLSearchParams('inicio=2026-12-01&fim=2026-12-09'),()=>{});
    const before=picker.read();picker.rows={[field]:[{codigo:field==='ano'?'2026':'11',nome:'Teste'}]};picker.draw(field);
    const input=picker.host.querySelector(`[data-filter="${field}"] ${all?'[data-all]':'.com-options input'}`);
    input.checked=true;input.dispatchEvent(new Event('change'));clearTimeout(picker.applyTimer);
    return {before,after:picker.read()};
   },{field,all});
   assert.equal(result.before.inicio,'2026-12-01');assert.equal(result.before.fim,'2026-12-09');
   const calendar=field!=='transportador';assert.equal(result.after.inicio,calendar?'':'2026-12-01');assert.equal(result.after.fim,calendar?'':'2026-12-09');
   assert.deepEqual(result.after[field],all?[]:[field==='ano'?'2026':'11']);
  }
  console.log('PASS: inherited dates preserved on entry/non-calendar filters; cleared on all/individual month, year and week selections.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
