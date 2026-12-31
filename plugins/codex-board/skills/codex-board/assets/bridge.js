(function mount(){
'use strict'
const view=document.getElementById('view')
let mounted=false,ready=false,stopped=false,serial=101,active=0,timer,watch,revision='',applyUpdate,failBoard,pending=false
const send=msg=>window.parent.postMessage({jsonrpc:'2.0',...msg},'*')
const status=message=>{view.textContent=message;view.style.display='block';view.style.padding='20px 0'}
const visible=()=>!stopped&&document.visibilityState!=='hidden'
let opening=0,openTimer,onOpenFailure
function openById(t,fail){
 if(!ready||!visible()){fail('正在连接 Codex，请稍后重试');return}
 if(opening)return
 onOpenFailure=fail
 opening=++serial
 openTimer=setTimeout(()=>{opening=0;fail('打开超时，请检查主机连接后重试')},11000)
 send({id:opening,method:'tools/call',params:{name:'open_board_thread',arguments:{id:t.id,host:t.host}}})
}
let moving=0,moveTimer,onMove
function moveById(t,destination,respond){
 if(!ready||!visible()||moving){respond(null,'请等待看板连接后再移动');return}
 // Ignore any old read in flight. Only new reads may reconcile this write.
 clearTimeout(timer);clearTimeout(watch);active=0;pending=false
 moving=++serial
 onMove=respond
 moveTimer=setTimeout(()=>finishMove(null,'移动结果未确认，将重新读取，不会重复提交。'),23000)
 send({id:moving,method:'tools/call',params:{name:'move_board_thread',
  arguments:{id:t.id,host:t.host,destination,token:t.moveToken}}})
}
function finishMove(result,fallback){
 clearTimeout(moveTimer);moving=0
 const value=result?.structuredContent,ok=!result?.isError&&value?.moved===true&&value.row
 const done=onMove;onMove=null
 if(ok&&result?._meta?.boardData)accept(result._meta)
 done(ok||null,value?.message||result?.content?.[0]?.text||fallback)
 // No automatic write retry, including after a timeout or a hidden page.
 revision='';schedule(650)
}
status('正在连接任务看板…')
function schedule(ms){
 clearTimeout(timer)
 if(visible()&&ready&&!active&&!moving)timer=setTimeout(()=>request(false),ms)
}
function fail(msg,changed=false){
 if(mounted)failBoard(msg,changed)
 else status(msg)
 if(changed)revision=''
 schedule(5000)
}
function request(force){
 if(!ready||!visible()||moving)return
 if(active){pending=pending||force;return}
 clearTimeout(timer)
 active=++serial
 watch=setTimeout(()=>{active=0;fail('同步超时，正在重试')},14000)
 send({id:active,method:'tools/call',params:{name:'read_board_snapshot',arguments:{revision,force}}})
}
function accept(meta,initial=false){
 if(stopped||initial&&mounted)return
 if(meta?.boardError){fail(meta.boardError,!!meta.changed);return}
 const data=meta?.boardData
 if(!data?.sync||!data.revision){if(!initial)fail('同步暂不可用，正在重试');return}
 if(!mounted){
  if(!Array.isArray(data.rows)||!Array.isArray(data.lanes)){revision='';schedule(700);return}
  document.getElementById('seed').textContent=JSON.stringify(data)
  view.removeAttribute('style')
  view.replaceChildren()
  try{
   /*__APP__*/
  }catch(_){status('看板无法显示，请重新打开任务看板。');return}
  mounted=true
  if(ready)send({method:'ui/notifications/size-changed',params:{height:Math.min(850,document.documentElement.scrollHeight)}})
 }else if(data.revision===revision||data.rows)applyUpdate(data)
 else{revision='';schedule(600);return}
 revision=data.revision
 if(pending){pending=false;request(true)}
 else schedule(Math.max(500,Math.min(3200,Number(data.nextMs)||3000)))
}
window.addEventListener('message',event=>{
 if(event.source!==window.parent||stopped)return
 const m=event.data
 if(!m||m.jsonrpc!=='2.0')return
 if(m.id===101&&m.result&&!ready){
  ready=true
  send({method:'ui/notifications/initialized',params:{}})
  schedule(550)
 }
 if(m.method==='ui/notifications/tool-result')accept(m.params?._meta,true)
 if(moving&&m.id===moving){
  finishMove(m.result,'未确认移动，正在重新读取。')
  return
 }
 if(opening&&m.id===opening){
  clearTimeout(openTimer);opening=0
  if(m.error||m.result?.isError||m.result?.structuredContent?.opened===false){
   onOpenFailure(m.result?.content?.[0]?.text||'无法打开，请重新加载任务看板后重试。')
  }
  return
 }
 if(active&&m.id===active){
  clearTimeout(watch);active=0
  if(m.error||m.result?.isError)fail('同步暂不可用，正在重试')
  else accept(m.result?._meta||m.result?.structuredContent)
 }
 if(m.method==='ui/resource-teardown'){
  stopped=true;if(moving)finishMove(null,"已暂停，重新打开时核对分组");clearTimeout(timer);clearTimeout(watch);clearTimeout(openTimer);opening=0
  if(m.id!=null)send({id:m.id,result:{}})
 }
})
document.addEventListener('visibilitychange',()=>{if(visible())request(false);else clearTimeout(timer)})
window.addEventListener('pagehide',()=>{stopped=true;if(moving)finishMove(null,"已暂停，重新打开时核对分组");clearTimeout(timer);clearTimeout(watch);clearTimeout(openTimer);active=opening=0})
window.addEventListener('pageshow',()=>{if(stopped){stopped=false;request(false)}})
window.addEventListener('openai:set_globals',e=>accept(e.detail?.globals?.toolResponseMetadata,true))
accept(window.openai?.toolResponseMetadata,true)
send({id:101,method:'ui/initialize',params:{protocolVersion:'2026-01-26',appInfo:{name:'codex-board',version:'0.5.0'},appCapabilities:{}}})
setTimeout(()=>{if(!stopped&&!mounted&&!ready)status('等待 Codex 连接。请关闭看板后重新打开。')},12000)
})();
