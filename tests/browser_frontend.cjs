/* Run against a headless browser CDP endpoint. Artifacts stay in tmp. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const [debugPort,out,servicePort='8770']=process.argv.slice(2);if(!debugPort||!out)throw Error('Usage: node browser_frontend.cjs DEBUG_PORT OUTPUT_DIR [SERVER_PORT]');
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const pages=await(await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
 const target=pages.find(p=>p.type==='page'&&p.url.includes(':'+servicePort));
 assert(target,'Frontend page not found');
 const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((ok,fail)=>{ws.addEventListener('open',ok,{once:true});ws.addEventListener('error',fail,{once:true});});
 let serial=0;const pending=new Map();
 ws.addEventListener('message',event=>{const data=JSON.parse(event.data);if(pending.has(data.id)){const p=pending.get(data.id);pending.delete(data.id);data.error?p.reject(Error(JSON.stringify(data.error))):p.resolve(data.result);}});
 const call=(method,params={})=>new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
 const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;};
 const wait=async expression=>{for(let i=0;i<300;i++){if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,25));}throw Error('Timeout: '+expression);};
 const screenshot=async name=>{const {data}=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(data,'base64'));};
 const assertions=[];const check=(name,passed)=>{assert(passed,name);assertions.push(name);};
 try{
  await call('Runtime.enable');await call('Page.enable');
  await wait(`typeof state!=='undefined' && state && map?.shelves?.length===9 && !busy`);
  check('9 grouped shelves and 126 named access points',await evaluate('map.shelves.length===9&&map.access_points.length===126&&map.access_points.every(a=>a.id.startsWith(a.shelf_id))'));
  check('defaults to English and toggles cleanly between EN and ZH',await evaluate(`(()=>{const initial=lang==='en'&&document.documentElement.lang==='en'&&$('create').textContent==='Apply / Reset';$('lang-toggle').click();const zh=lang==='zh'&&document.documentElement.lang==='zh-CN'&&$('create').textContent==='应用配置 / 重置';$('lang-toggle').click();const back=lang==='en'&&document.documentElement.lang==='en'&&$('create').textContent==='Apply / Reset';return initial&&zh&&back;})()`));
  const old=await evaluate('identity');
  await evaluate(`$('vehicles').value=1;$('tasks').value=1;$('service_ticks').value=2;$('batch').value=7;$('create').click()`);
  await wait(`identity!==${JSON.stringify(old)}&&!busy`);
  let previous=await evaluate('state.tick');await evaluate(`$('step').click()`);await wait(`state.tick===${previous+1}&&!busy`);
  check('single step stays one tick even when playback batch is seven',true);
  await evaluate(`document.querySelector('#fleet-list tr[data-id="0"]').click()`);
  check('vehicle ID zero selectable from fleet table',await evaluate(`selection.kind==='vehicle'&&selection.id===0&&document.querySelector('#fleet-list tr[data-id="0"]').classList.contains('selected')`));
  const seen=new Set();let recordedLoaded=false;
  for(let i=0;i<350;i++){
   const v=await evaluate('state.vehicles[0]');seen.add(v.cargo_state);
   if(v.is_loaded&&v.plan.length&&!recordedLoaded){
    await evaluate(`(()=>{const c=cellIndex.get(state.vehicles[0].cell_id),b=$('map').getBoundingClientRect();$('map').dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:b.left+(layout.ox+(c.x+.5)*layout.s)/layout.w*b.width,clientY:b.top+(layout.oy+(c.y+.5)*layout.s)/layout.h*b.height}));})()`);
    check('canvas click selects loaded vehicle and exposes actual remaining route',await evaluate(`selection.kind==='vehicle'&&selection.id===0&&chosenVehicle().is_loaded&&chosenVehicle().plan.length>0&&$('vehicle-info').textContent.includes('Loaded')`));
    await screenshot('loaded-vehicle-route');
    await evaluate(`document.querySelector('#task-list tr[data-id="0"]').click()`);
    check('task ID zero links assigned vehicle and pickup/dropoff',await evaluate(`selection.kind==='task'&&selection.id===0&&chosenVehicle().id===0&&chosenTask().pickup!==chosenTask().dropoff&&$('vehicle-title').textContent.includes('T0')`));
    await screenshot('selected-task');
    await evaluate(`document.querySelector('#task-list button[data-kind="access"]').click()`);
    check('task access button selects named access point rather than parent task row',await evaluate(`selection.kind==='access'&&$('vehicle-title').textContent.includes(selection.id)`));
    await screenshot('selected-access');
    await evaluate(`(()=>{const a=map.shelves[0],b=$('map').getBoundingClientRect();$('map').dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:b.left+(layout.ox+(a.x+a.width/2)*layout.s)/layout.w*b.width,clientY:b.top+(layout.oy+(a.y+a.height/2)*layout.s)/layout.h*b.height}));})()`);
    check('canvas click selects entire shelf with ID',await evaluate(`selection.kind==='shelf'&&selection.id===map.shelves[0].id`));
    await evaluate(`document.querySelector('#fleet-list tr[data-id="0"]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))`);
    check('keyboard selection restores vehicle path',await evaluate(`selection.kind==='vehicle'&&selection.id===0`));recordedLoaded=true;
   }
   if(await evaluate('state.finished'))break;
   previous=await evaluate('state.tick');await evaluate(`$('step').click()`);await wait(`state.tick>${previous}&&!busy`);
  }
  check('empty/loading/loaded/unloading lifecycle observed', ['empty','loading','loaded','unloading'].every(s=>seen.has(s)));
  check('completed delivery clears cargo while retaining task history',await evaluate(`state.finished&&!state.vehicles[0].is_loaded&&state.tasks[0].cargo_state==='delivered'`));
  const prior=await evaluate('identity');await evaluate(`$('vehicles').value=8;$('tasks').value=24;$('batch').value=5;$('create').click()`);await wait(`identity!==${JSON.stringify(prior)}&&!busy`);
  await evaluate(`$('play').click()`);await wait('state.tick>=15');await evaluate(`$('play').click()`);await wait('!busy&&!running');
  check('play/pause controls drive server and stop loop',await evaluate('state.tick>=15&&!running'));
  for(let i=0;i<150;i++){
   if(await evaluate('state.vehicles.some(v=>v.is_loaded&&v.plan.length)'))break;
   previous=await evaluate('state.tick');await evaluate(`$('step').click()`);await wait(`state.tick>${previous}&&!busy`);
  }
  await evaluate(`(()=>{const v=state.vehicles.find(v=>v.is_loaded&&v.plan.length);document.querySelector('#fleet-list tr[data-id="'+v.id+'"]').click();$('all-routes').checked=true;$('all-routes').dispatchEvent(new Event('change'));})()`);
  await screenshot('fleet-overview');
  check('fleet overview includes loaded and empty vehicles, actual route and selection',await evaluate(`chosenVehicle().is_loaded&&state.vehicles.some(v=>!v.is_loaded)&&$('show-routes').checked&&$('all-routes').checked`));
  const snapshot=await evaluate('({tick:state.tick,vehicles:state.vehicles,selection,metrics:state.metrics})');
  const beforeInvalidJsonTick=await evaluate('state.tick');
  await evaluate(`$('play').click();$('config-json').value='{invalid';$('apply-json').click();`);
  await wait(`state.tick>${beforeInvalidJsonTick}`);
  await evaluate(`$('play').click()`);await wait('!busy&&!running');
  check('JSON syntax error lives in config feedback, survives steps, and re-translates on language toggle',await evaluate(`(()=>{const en=!$('config-error').hidden&&$('config-error').textContent==='Invalid JSON syntax'&&!$('message').classList.contains('error');$('lang-toggle').click();const zh=!$('config-error').hidden&&$('config-error').textContent==='JSON 语法无效'&&!$('message').classList.contains('error');$('lang-toggle').click();const back=!$('config-error').hidden&&$('config-error').textContent==='Invalid JSON syntax'&&!$('message').classList.contains('error');return en&&zh&&back;})()`));
  await evaluate(`$('config-json').value='[]';$('apply-json').click();`);
  check('localized config type error re-translates on language toggle without masking status',await evaluate(`(()=>{const en=!$('config-error').hidden&&$('config-error').textContent==='Configuration must be a JSON object'&&!$('message').classList.contains('error');$('lang-toggle').click();const zh=!$('config-error').hidden&&$('config-error').textContent==='配置必须是 JSON 对象'&&!$('message').classList.contains('error');$('lang-toggle').click();const back=!$('config-error').hidden&&$('config-error').textContent==='Configuration must be a JSON object'&&!$('message').classList.contains('error');return en&&zh&&back;})()`));
  check('step error and recovery in status bar do not clear config error',await evaluate(`(async()=>{const realFetch=window.fetch;window.fetch=async(url,options)=>String(url).endsWith('/step')?{ok:false,status:500,statusText:'Boom',json:async()=>({error:'step boom'})}:realFetch(url,options);try{await advance(1);}finally{window.fetch=realFetch;}const during=$('message').classList.contains('error')&&$('message').textContent==='step boom'&&!$('config-error').hidden&&$('config-error').textContent==='Configuration must be a JSON object';await advance(1);const after=!$('message').classList.contains('error')&&!$('config-error').hidden&&$('config-error').textContent==='Configuration must be a JSON object';return during&&after;})()`));
  check('failed create during playback pauses status bar and reports config error',await evaluate(`(async()=>{const realFetch=window.fetch;let markStep,releaseStep,sawStep=false,sawCreate=false;const stepEntered=new Promise(resolve=>{markStep=resolve;});const stepGate=new Promise(resolve=>{releaseStep=resolve;});window.fetch=async(url,options)=>{if(!sawStep&&String(url).endsWith('/step')){sawStep=true;markStep();await stepGate;return realFetch(url,options);}if(String(url).endsWith('/api/worlds')&&options?.method==='POST'){sawCreate=true;return {ok:false,status:400,statusText:'Bad Request',json:async()=>({error:'bad config'})};}return realFetch(url,options);};try{$('play').click();await stepEntered;const pendingCreate=create(configuration());const waitedForStep=resetting&&pendingStep!==null;releaseStep();await pendingCreate;return sawStep&&waitedForStep&&sawCreate&&!running&&$('play').textContent==='Start'&&!$('config-error').hidden&&$('config-error').textContent==='bad config'&&!$('message').classList.contains('error')&&$('message').textContent.startsWith('Paused');}finally{releaseStep();window.fetch=realFetch;}})()`));
  check('table headers and road labels remain readable and localized in EN and ZH',await evaluate(`(()=>{const details=document.querySelector('details.data-panel');const wasOpen=details.open;details.open=true;try{const ok=()=>Array.from(document.querySelectorAll('.table-wrap table')).every(table=>{const headers=Array.from(table.querySelectorAll('thead th')).filter(th=>th.getBoundingClientRect().width>0);return headers.length>0&&headers.every((th,i)=>{const box=th.getBoundingClientRect();const next=headers[i+1]?.getBoundingClientRect();return th.scrollWidth<=th.clientWidth+1&&(!next||box.right<=next.left+1);});});const en=ok()&&$('road-list').textContent.includes('Road 0');$('lang-toggle').click();const zh=ok()&&$('road-list').textContent.includes('道路 0');$('lang-toggle').click();return en&&zh;}finally{details.open=wasOpen;}})()`));
  const beforeValidJson=await evaluate('identity');
  await evaluate(`$('config-json').value=JSON.stringify(configuration(),null,2);$('apply-json').click();`);
  await wait(`identity!==${JSON.stringify(beforeValidJson)}&&!busy`);
  check('applying valid JSON clears config error',await evaluate(`configError===null&&$('config-error').hidden&&!$('message').classList.contains('error')`));
  const beforeFinishTest=await evaluate('identity');
  await evaluate(`$('vehicles').value=1;$('tasks').value=1;$('service_ticks').value=0;$('batch').value=10;$('create').click()`);
  await wait(`identity!==${JSON.stringify(beforeFinishTest)}&&!busy`);
  await evaluate(`$('play').click();$('config-json').value='{invalid';$('apply-json').click();`);
  await wait('state.finished&&!busy');
  check('completion notice and config error appear simultaneously when playback finishes',await evaluate(`state.finished&&!running&&timer===null&&!$('config-error').hidden&&$('config-error').textContent==='Invalid JSON syntax'&&!$('message').classList.contains('error')&&$('message').textContent.includes('All tasks completed')`));
  fs.writeFileSync(path.join(out,'browser-result.json'),JSON.stringify({passed:true,assertions,snapshot},null,2));
  console.log(JSON.stringify({passed:true,assertions,tick:snapshot.tick}));
 }finally{ws.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
