(function init(){
'use strict'
const $=s=>document.querySelector(s), seed=JSON.parse($('#seed').textContent), {rows,lanes}=seed
const db=new Map(rows.map(t=>[t.id,t])), laneMap=new Map(lanes.map(g=>[g.id,g]))
const symbols={
  search:'<circle cx="10.8" cy="10.8" r="7.5"/><path d="m16.5 16.5 4.3 4.3"/>',
  box:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16m6-16v16"/>',
  list:'<path d="M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1"/>',
  star:'<path d="m12 2 3.2 6.5 7 1-5.1 5 1.2 7-6.3-3.4-6.3 3.4 1.2-7-5.1-5 7-1z"/>',
  folder:'<path d="M3 7V5a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10h18"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  chev:'<path d="m6 9 6 6 6-6"/>',
  up:'<path d="m6 15 6-6 6 6"/>',
  sort:'<path d="M4 6h11M4 11h7M4 16h4M17 10v10m-3-3 3 3 3-3"/>',
  local:'<rect x="4" y="4" width="16" height="13" rx="2"/><path d="M2 20h20"/>',
  cloud:'<rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M7 7h1m-1 10h1"/>',
  pulse:'<path d="M2 12h5l3-8 4 16 3-8h5"/>',
  inbox:'<circle cx="12" cy="12" r="9" stroke-dasharray="3 3.3"/>',
  doing:'<circle cx="12" cy="12" r="9"/><path d="M12 6a6 6 0 0 1 0 12z" stroke="none" fill="currentColor"/>',
  long:'<path d="M5 20V4m0 1c6-5 8 4 15-1v11c-7 5-9-4-15 1"/>',
  done:'<circle cx="12" cy="12" r="9" fill="currentColor" stroke="none"/><path d="m8 12 3 3 5-6" stroke="var(--panel)" stroke-width="2"/>',
  pin:'<path d="m15 3 6 6-4 1-4 5-1 4-7-7 4-1 5-4zM8 16l-5 5"/>',
  eye:'<path d="M2 12C6 3 18 3 22 12 18 21 6 21 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  all:'<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H5a2 2 0 0 0-2 2v9a1 1 0 0 0 1 1h1"/>',
  jump:'<path d="m5 19 14-14M6 5h13v13"/>',
  close:'<path d="M6 6l12 12M6 18 18 6"/>',
  dots:'<path stroke-width="3.4" d="M5 12h.01M12 12h.01M19 12h.01"/>',
  chat:'<path d="M6 4h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H9l-5 3v-4a3 3 0 0 1-1-2V7q0-3 3-3Z"/>',
  refresh:'<path d="M20 10a8 8 0 1 0-.5 6M20 4v6h-6"/>'
}
function icon(k,n=16){return `<svg width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" aria-hidden="true">${symbols[k]||''}</svg>`}
const esc=v=>String(v).replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]))
const eDate=v=>new Date(v).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})
const key="codex-board.preferences.v1"
let prefs={},saved=true
try{prefs=JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{saved=false}
for(const k of ['favorite','later','move','order'])prefs[k]??={}
for(const [id,lane] of Object.entries(prefs.move))if(!laneMap.has(lane))delete prefs.move[id]
const counts={all:'全部',running:'运行中',review:'待我处理',favorite:'收藏'}
const narrow=matchMedia('(max-width:640px)')
let filter='all',host='全部',project='',term='',tab=lanes[0].id,mode=prefs.mode||'board',drag='',expanded={},focused='',toastTime
const twoWay=!!(seed.sync&&seed.targets)
let saving=''
const laneOf=t=>twoWay?t.lane:(prefs.move[t.id]||t.lane)
const canMoveTo=(t,g)=>g===t.baseLane||seed.targets?.[t.host]?.includes(g)
const laneName=id=>esc(laneMap.get(id)?.name||'未知分组')
function save(){
  try{localStorage.setItem(key,JSON.stringify(prefs));saved=true}
  catch{saved=false;notify('仅本次打开有效，浏览器未允许本地保存')}
}
function notify(s){clearTimeout(toastTime);$('#toast').textContent=s;toastTime=setTimeout(()=>$('#toast').textContent='',2500)}
function marked(t){return t.unread||prefs.later[t.id]||['wait','error'].includes(t.state)}
function match(t,f=filter){return f==='all'||(f==='running'&&t.state==='active')||(f==='review'&&marked(t))||(f==='favorite'&&prefs.favorite[t.id])}
function allowed(t){return (host==='全部'||t.host===host)&&(!project||t.project===project)&&term.split(/\s+/).every(s=>(t.title+' '+t.project+' '+t.host).toLowerCase().includes(s))}
function ordered(g){
 let items=rows.filter(t=>laneOf(t)===g)
 if(prefs.recent)return items
 let order=new Map((prefs.order[g]||[]).map((id,i)=>[id,i]))
 return items.sort((a,b)=>(order.get(a.id)??Infinity)-(order.get(b.id)??Infinity))
}
function place(id,g,anchor,after,reset){
 const rank=ordered(g).filter(t=>t.id!==id).map(t=>t.id)
 const i=rank.indexOf(anchor)
 rank.splice(i<0?(after?rank.length:0):i+Number(after),0,id)
 for(const k in prefs.order)prefs.order[k]=prefs.order[k].filter(other=>other!==id)
 if(!reset){prefs.order[g]=rank;prefs.recent=false}
 if(narrow.matches)tab=g
 save();render()
}
function relocate(id,g,anchor,after=false,reset=false){
 const t=db.get(id),old=t&&laneOf(t)
 if(!t||!laneMap.has(g)||anchor===id)return
 if(saving){notify('正在保存分组，请稍等');return}
 if(twoWay&&(old!==g||reset)){
  if(lastFailure||seed.sync[t.host]?.status!=='live'){notify(t.host+' 暂不可用，未移动');return}
  if(!t.moveToken){notify('暂时无法核对分组，请同步后再试');return}
  if(!canMoveTo(t,g)){notify(g==='inbox'?'待整理由项目归属决定，请选择其他分组。':'请先在 Codex 左栏关联这个主机的分组。');return}
  saving=id;render();notify('正在保存到'+t.host+'…')
  moveById(t,g,(confirmed,message)=>{
   saving=''
   const current=db.get(id)
   if(!current||!confirmed||confirmed.id!==id||confirmed.host!==t.host){
    render();notify(message||'未确认移动，正在重新读取。');return
   }
   Object.assign(current,confirmed)
   delete prefs.move[id]
   if(current.lane===g&&laneMap.has(g))place(id,g,anchor,after,reset)
   else render()
   stamp()
   notify(confirmed.sidebarPending?t.host+'已保存 · 侧栏待刷新':message||'分组已更新')
  })
  return
 }
 if(twoWay||g===t.lane||reset)delete prefs.move[id];else prefs.move[id]=g
 place(id,g,anchor,after,reset)
 if(saved)notify(reset?'已恢复跟随 Codex':old===g?'顺序已固定':'已移入 '+laneMap.get(g).name+' · 仅看板')
}
function timeOf(t){
 const time=new Date(t.at*1000),now=new Date(seed.time)
 if(time.toDateString()===now.toDateString())return time.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false})
 return (time.getFullYear()!==now.getFullYear()?time.getFullYear()+'.':'')+(time.getMonth()+1)+'月'+time.getDate()+'日'
}
function projectLabel(t){
 const color=['#6578d7','#40997d','#b475c7','#d68a47','#538ab4','#c16681'][[...t.project].reduce((a,b)=>a+b.charCodeAt(0),0)%6]
 return `<div class="project"><span class="project-icon" style="--pc:${color}">${icon(t.project==='未分项目'?'chat':'folder')}</span><span class="clip" title="${esc(t.project)}">${esc(t.project)}</span></div>`
}
function goToThread(id){
 const t=db.get(id)
 if(!t||drag)return
 if(dlg.open)dlg.close()
 if(!seed.sync){
  window.location.href='codex://threads/'+encodeURIComponent(t.id)+(t.host==='big15'?'?hostId=remote-ssh-discovered%3Abig15':'')
  return
 }
 notify(t.host==='big15'?'正在打开 big15 对话…':'正在打开本机对话…')
 openById(t,notify)
}
function syncBadge(t){
 if(!twoWay)return ''
 if(saving===t.id)return '<span class="move-state saving" role="status">正在保存…</span>'
 if(t.sidebarPending)return '<span class="move-state" title="主机分组为 '+laneName(t.lane)+'，侧栏上次显示 '+laneName(t.desktopLane)+'">侧栏待刷新</span>'
 return ''
}
function card(t){
 const star=!!prefs.favorite[t.id],remote=t.host!=='本机'
 const state={active:'<b class="state running" title="来源返回的运行状态"><i class="dot"></i>运行中</b>',wait:'<b class="state wait">待回复</b>',error:'<b class="state error">异常</b>'}[t.state]||''
 return `<article class="card" data-id="${t.id}" tabindex="0" aria-keyshortcuts="Enter" aria-label="打开${esc(t.title)}，${esc(t.project)}，${t.host}" draggable="${!saving&&!window.PointerEvent}" aria-busy="${saving===t.id}">
 <div class="cardtop">${projectLabel(t)}<div class="cardtools">
 ${!twoWay&&prefs.move[t.id]?`<span class="flag" title="仅看板移动，原分组 ${esc(laneMap.get(t.lane).name)}">${icon('pin')}</span>`:''}
 <button class="favorite ${star?'on':''}" aria-pressed="${star}" title="${star?'取消收藏':'收藏'}" data-do="favorite">${icon('star',15)}</button>
 <button data-do="open" title="查看详情或移动">${icon('dots')}</button></div></div>
 <div class="title-wrap"><h3 title="${esc(t.title)}">${esc(t.title)}</h3>${syncBadge(t)}</div>
 <div class="cardfoot"><div class="stats"><span class="meta">${icon(remote?'cloud':'local')}${t.host}</span>${state}
 ${t.unread?'<span class="dot" title="未读"></span>':''}${prefs.later[t.id]?`<span class="flag" title="已标为待处理">${icon('long')}</span>`:''}</div><time title="${eDate(t.at*1000)}">${timeOf(t)}</time></div>
 <button class="fastopen" data-do="launch" title="打开${t.host}原对话" aria-label="打开${t.host}原对话">打开${icon('jump',13)}</button>
 </article>`
}
function btn(action,id,html,on=false,attr=''){return `<button data-do="${action}" data-key="${esc(id)}" ${attr} class="${on?'on':''}" aria-pressed="${!!on}">${html}</button>`}
const tone=g=>`<span class="tone">${icon(g.id==='pinned'?'pin':g.tone,18)}</span>`
const groupselect=g=>`<option value="${esc(g.id)}">${esc(g.name)}</option>`
const selected=()=>rows.filter(allowed)
function render(){
 if(!lanes.length)return
 const base=selected(),shown=base.filter(t=>match(t))
 $('#filters').innerHTML=Object.entries(counts).map(([k,name],i)=>btn('filter',k,icon(['all','pulse','eye','star'][i])+name+`<span class="count">${base.filter(t=>match(t,k)).length}</span>`,filter===k,k==='review'?'title="未读、等待输入、异常或手动标记"':'')).join('')
 $('#modes').innerHTML=['board','list'].map((m,i)=>btn('mode',m,icon(i?'list':'box')+`<span>${i?'列表':'看板'}</span>`,mode===m,`aria-label="${i?'列表':'看板'}" title="${i?'列表':'看板'}"`)).join('')
 $('#hosts').innerHTML=['全部',...seed.hosts].map((h,i)=>btn('host',h,(i?icon(i===1?'local':'cloud',14):'')+h,h===host)).join('')
 $('#projectbox').classList.toggle('on',!!project)
 $('#projectname').textContent=project||'全部项目'
 $('#project').value=project
 $('#sort').innerHTML=icon('sort')+`<span>${prefs.recent?'最近更新':'手动排序'}</span>`
 $('#sort').title=prefs.recent?'切换为手动排序，恢复拖动顺序':'切换为按最近更新时间排序'
 $('#sort').classList.toggle('on',!!prefs.recent)
 const groups=lanes.map(g=>({...g,items:ordered(g.id).filter(t=>allowed(t)&&match(t))}))
 const activeFilter=term||filter!=='all'||host!=='全部'||project
 const visible=groups.filter(g=>!activeFilter||g.items.length||(twoWay&&!narrow.matches&&mode==="board"&&shown.length))
 if(!visible.some(g=>g.id===tab)) tab=visible[0]?.id||lanes[0].id
 const tabs=$('#laneTabs')
 tabs.innerHTML=visible.map(g=>`<button class="lanebtn ln-${g.tone}${tab===g.id?' on':''}" data-do="tab" data-key="${esc(g.id)}">${tone(g)}${esc(g.name)} <small>${g.items.length}</small></button>`).join('')
 const v=$('#view')
 v.className=mode
 if(!shown.length){
  v.innerHTML=`<div class="empty">${icon(filter==='favorite'?'star':'search',30)}<b>${filter==='favorite'?'还没有匹配的收藏':'没有匹配的对话'}</b><p>${filter==='favorite'?'点卡片右上角的星标收藏对话。':'试试其他关键词或筛选条件。'}</p><button data-do="clear">查看全部</button></div>`;return
 }
 v.innerHTML=visible.filter(g=>!narrow.matches||g.id===tab).map(g=>{
  const cap=mode==='list'?10:narrow.matches?8:3
  const more=g.items.length>cap
  const cards=(expanded[g.id]?g.items:g.items.slice(0,cap)).map(card).join('')
  return `<section class="lane ln-${g.tone}" data-group="${esc(g.id)}">
  <div class="lanehead"><h2>${tone(g)}<span class="clip">${esc(g.name)}</span><span class="count">${g.items.length}</span></h2>
  ${more?`<button data-do="expand" data-key="${esc(g.id)}" title="${expanded[g.id]?'收起':'展开全部'}">${icon(expanded[g.id]?'up':'chev')}</button>`:''}</div>
  <div class="stack">${cards||'<div class="vacant">'+icon('inbox',20)+'可将对话拖到这里</div>'}</div>
  ${more?`<button class="more" data-do="expand" data-key="${esc(g.id)}">${expanded[g.id]?'收起':'再看 '+(g.items.length-cap)+' 条'}${icon(expanded[g.id]?'up':'chev',14)}</button>`:''}</section>`
 }).join('')
}
const dlg=$('#sheet')
const closeButton=`<button class="square" data-do="close" title="关闭">${icon('close',18)}</button>`
function detail(id){
 focused=id
 const t=db.get(id),moved=twoWay?t.explicit:prefs.move[id]
 const options=lanes.filter(g=>!twoWay||g.id===t.lane||canMoveTo(t,g.id))
 const blocked=twoWay&&(saving||lastFailure||!t.moveToken||seed.sync[t.host]?.status!=='live')
 const state={active:'运行中',wait:'等待输入或审批',error:'异常',unknown:'未加载，状态未知',idle:'空闲'}[t.state]
 dlg.innerHTML=`<div class="fl">${projectLabel(t)}${closeButton}</div><h2 id="dtitle">${esc(t.title)}</h2>
 <p>${t.host} · 更新于 ${eDate(t.at*1000)} · ${state}${t.unread?' · 未读':''}</p>
 <div class="line"></div>
 <div class="formrow"><span>${twoWay?'Codex 侧栏':'来自 Codex'}</span><b class="clip">${laneName(twoWay?t.desktopLane:t.lane)}</b></div>
 <div class="formrow"><span>${twoWay?t.host+' 分组':'看板分组'}</span><select id="move" aria-label="移动到分组" ${blocked?'disabled':''}>${options.map(groupselect).join('')}</select></div>
 ${syncBadge(t)}
 <p>${twoWay?(blocked?'暂时无法移动，请检查同步状态。':(moved?'已单独分组。':'跟随项目分组。')+'选择后立即保存到'+t.host+'，只移动这条对话。项目所在列为 '+laneName(t.baseLane)+'。'):(moved?'这张卡片已单独分组。':'跟随 Codex 分组。')+' 手动跨组只影响看板。'}</p>
 <div class="actions"><button data-do="favorite" class="${prefs.favorite[id]?'on':''}">${icon('star')}${prefs.favorite[id]?'已收藏':'收藏'}</button>
 <button data-do="later" class="${prefs.later[id]?'on':''}">${icon('long')}${prefs.later[id]?'移除待处理标记':'标为待处理'}</button>
 ${moved&&!blocked?`<button data-do="follow">${icon('refresh')}${twoWay?"恢复跟随项目":"跟随 Codex"}</button>`:''}</div>
 <div class="line"></div>
 <div class="actions"><button class="primary" data-do="launch">打开${t.host}原对话${icon('jump')}</button></div>`
 $('#move').value=laneOf(t)
 $('#move').onchange=e=>{const group=e.target.value;dlg.close();relocate(id,group)}
 if(!dlg.open)dlg.showModal()
}
let delayed, lastFailure=''
function clockLabel(ms){return ms?new Date(ms).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}):'尚未更新'}
function stamp(){
 const b=$('#snapshot')
 if(!seed.sync){b.innerHTML=icon('clock')+'快照 '+eDate(seed.time)+' '+icon('chev',14);return}
 const failed=seed.hosts.filter(h=>['offline','changed'].includes(seed.sync[h].status))
 const waiting=seed.hosts.filter(h=>seed.sync[h].status==='connecting')
 const latest=Math.max(...seed.hosts.map(h=>seed.sync[h].time||0))
 const pendingCount=twoWay?rows.filter(t=>t.sidebarPending).length:0
 const unbound=seed.sync.big15?.status==='unbound'
 const label=lastFailure?'同步暂停':failed.length?(failed.length===2?'连接中断':failed[0]+(seed.sync[failed[0]].status==='changed'?' 账号变更':' 离线')):waiting.length?'正在同步':pendingCount?pendingCount+' 条侧栏待刷新':unbound?'仅本机':twoWay?'双向分组':'自动同步'
 b.dataset.health=lastFailure||failed.length||pendingCount?'warn':waiting.length?'wait':'live'
 b.innerHTML='<span class="signal"></span>'+esc(label)+'<span class="stamp-time">'+clockLabel(latest)+'</span>'+icon('chev',14)
 b.title=lastFailure||seed.hosts.map(h=>h+' · '+clockLabel(seed.sync[h].time)).join(' / ')+' · 查看同步详情'
}
function liveInfo(){
 const explain=twoWay?
 '<div class="line"></div><b>双向分组</b><p>跨列拖动或在详情里改组，会保存到该对话所在的主机。主机确认后卡片才移动，不调用模型。列内排序、收藏和待处理标记只保存在看板。</p>'+
 '<p>「侧栏待刷新」表示主机和桌面侧栏的分组记录仍有差异。看板会继续核对，记录一致后标记自动消失。「立即同步」只重读数据。</p>'+
 '<p>拖回项目所在列可恢复跟随项目。「待整理」用于未分组的对话，移动不会改动项目或归档对话。</p>':
 '<div class="line"></div><b>跟随 Codex 分组</b><p>直接指定的分组优先于项目分组。拖动、收藏和标记只保存在看板内，可在卡片详情恢复跟随。</p>'
 const names={unbound:'未绑定，请配置 SSH 后重新安装',live:'已同步',offline:'连接中断，保留上次结果',changed:'账号变更，暂停显示',connecting:'连接中'}
 const detail=seed.hosts.map(h=>{
  const v=seed.sync[h],count=rows.filter(t=>t.host===h&&t.sidebarPending).length
  return '<div class="source-line"><b>'+esc(h)+' · '+rows.filter(t=>t.host===h).length+' 条</b><span>'+esc(names[v.status])+(count?' · '+count+' 条侧栏待刷新':'')+'</span><small>'+(v.time?eDate(v.time)+' · '+clockLabel(v.time):'等待连接')+'</small></div>'
 }).join('')
 dlg.innerHTML='<div class="fl"><b>同步状态 · v0.5.0</b>'+closeButton+'</div><h2 id="dtitle">自动同步</h2>'+detail+(lastFailure?'<p>'+esc(lastFailure)+'</p>':'')+
 '<p>打开看板时，本机约每 3 秒、big15 约每 10 秒查询一次。隐藏或关闭后暂停。归档和删除的对话会从看板移除。</p>'+
 explain+
 '<p>仅显示数据源确认的运行和未读状态。未加载的会话状态未知，不能据此判断任务已完成。</p>'+
 '<div class="actions"><button data-do="close">关闭</button><button class="primary" data-do="refresh">'+icon('refresh')+'立即同步</button></div>'
 if(!dlg.open)dlg.showModal()
}
function info(){
 focused=''
 if(seed.sync){liveInfo();return}
 const totals=seed.hosts.map(h=>h+' '+rows.filter(t=>t.host===h).length+' 条').join(' · ')
 dlg.innerHTML=`<div class="fl"><b>看板与 Codex</b>${closeButton}</div><h2 id="dtitle">${totals}</h2><p>${eDate(seed.time)} 的会话快照。运行中、未读和待处理均按采集时的状态显示。待处理包含未读、等待输入、异常及手动标记。</p>
 <div class="line"></div><b>分组如何更新</b>
 <p>在当前 Codex 对话中发送「刷新任务看板」获取新快照。新增、归档、删除和移动的对话会按最新列表更新。分组来自侧栏，单独分组优先于项目分组，其余归入待整理。项目分组不代表运行结果。</p>
 <p>拖动、收藏及标记只保存在当前浏览器，不写回 Codex。手动移组的卡片可在详情中恢复跟随。原分组被删除时，失效的手动位置自动取消。</p>
 <div class="actions"><button data-do="close">关闭</button><button class="primary" data-do="sync">${icon('copy')}复制刷新指令</button></div>`
 dlg.showModal()
}
async function copy(s,b){
 try{await navigator.clipboard.writeText(s)}
 catch{
  const input=document.createElement('textarea');input.value=s;(dlg.open?dlg:document.body).append(input);input.select()
  if(!document.execCommand('copy')){input.remove();window.prompt('请复制',s);return}
  input.remove()
 }
 if(dlg.open&&b){let old=b.innerHTML;b.textContent='已复制';setTimeout(()=>b.innerHTML=old,1300)}else notify('已复制刷新指令')
}
document.addEventListener('click',e=>{
 if(e.target.closest('a'))return
 const b=e.target.closest('button'),row=e.target.closest('[data-id]'),id=row?.dataset.id||focused
 if(!b){if(row&&!window.getSelection?.()?.toString())goToThread(id);return}
 const k=b.dataset.key,action=b.dataset.do
 if(b.id==='snapshot'){info();return}
 if(b.id==='sort'){prefs.recent=!prefs.recent;save();render();return}
 switch(action){
  case 'open':detail(id);return
  case 'close':dlg.close();return
  case 'launch':goToThread(id);return
  case 'refresh':dlg.close();request(true);notify('正在同步已连接的主机');return
  case 'sync':copy('请用本地 codex-board 插件刷新任务看板，重新读取本机与 big15 的分组和未归档对话，在原位置更新并打开，不改原侧栏。',b);return
  case 'favorite':case 'later':
   if(prefs[action][id])delete prefs[action][id];else prefs[action][id]=true
   save();render();if(dlg.open)detail(id);return
  case 'follow':dlg.close();relocate(id,twoWay?db.get(id).baseLane:db.get(id).lane,null,false,true);return
  case 'tab':tab=k;break
  case 'expand':expanded[k]=!expanded[k];break
  case 'mode':prefs.mode=mode=k;save();break
  case 'filter':filter=k;expanded={};break
  case 'host':host=k;expanded={};break
  case 'clear':term=project=$('#q').value='';host='全部';filter='all';break
  default:return
 }
 render()
})
dlg.addEventListener('click',e=>{
 if(e.target!==dlg)return
 const r=dlg.getBoundingClientRect()
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dlg.close()
})
dlg.onclose=()=>{focused=''}
document.addEventListener('keydown',e=>{
 if(dlg.open||e.isComposing)return
 if(e.key==='/'&&document.activeElement!==$('#q')){e.preventDefault();$('#q').focus()}
 if(e.key==='Enter'&&!e.repeat&&e.target.matches('article')){e.preventDefault();goToThread(e.target.dataset.id)}
 if(e.key==='Escape'&&document.activeElement===$('#q')){$('#q').value=term='';render();$('#q').blur()}
})
// Some embedded frames deliver native dragstart but never deliver drop.
// Keep the pointer and the dragged data inside this view. Touch still scrolls.
if(window.PointerEvent){
 const view=$('#view')
 let start=null,ghost=null,skipClick=false,scrollFrame=0
 const hit=(x,y)=>{
  const el=document.elementFromPoint(x,y),lane=el?.closest('.lane,.lanebtn'),a=el?.closest('article')
  return {lane,a,after:a&&y>a.getBoundingClientRect().top+a.offsetHeight/2}
 }
 function paint(){
  const {x,y}=start
  const {lane,a,after}=hit(x,y)
  clearDrag()
  lane?.classList.add('over')
  if(a&&a.dataset.id!==drag)a.classList.add(after?'after':'before')
  ghost.style.left=Math.max(5,Math.min(x+10,innerWidth-ghost.offsetWidth-6))+'px'
  ghost.style.top=Math.max(5,Math.min(y+12,innerHeight-ghost.offsetHeight-6))+'px'
 }
 function scrollEdge(){
  if(!ghost)return
  const y=start.y
  const speed=y<42?-10:y>innerHeight-42?10:0
  if(speed){window.scrollBy(0,speed);paint()}
  scrollFrame=requestAnimationFrame(scrollEdge)
 }
 function finish(e,commit=false){
  if(!start||e?.pointerId!=null&&e.pointerId!==start.pointer)return
  const current=start
  start=null
  if(!ghost)return
  cancelAnimationFrame(scrollFrame)
  ghost.remove();ghost=null
  if(view.hasPointerCapture(current.pointer))view.releasePointerCapture(current.pointer)
  skipClick=true
  setTimeout(()=>{skipClick=false},250)
  const id=drag
  endDrag()
  if(!commit||!id)return
  const {lane,a,after}=hit(e.clientX,e.clientY)
  if(lane)relocate(id,lane.dataset.group||lane.dataset.key,a?.dataset.id,after)
 }
 document.addEventListener('click',e=>{
  if(skipClick&&e.detail){e.preventDefault();e.stopImmediatePropagation();skipClick=false}
 },true)
 document.addEventListener('pointerdown',()=>{skipClick=false},true)
 view.addEventListener('pointerdown',e=>{
  if(saving||!e.isPrimary||e.button!==0||e.pointerType==='touch'||e.target.closest('button,a'))return
  const card=e.target.closest('article')
  if(card)start={card,pointer:e.pointerId,x:e.clientX,y:e.clientY}
 })
 document.addEventListener('pointermove',e=>{
  if(!start||start.pointer!==e.pointerId)return
  if(!(e.buttons&1)){finish(e);return}
  if(!ghost){
   if(Math.hypot(e.clientX-start.x,e.clientY-start.y)<6)return
   if(!start.card.isConnected||!db.has(start.card.dataset.id)){start=null;return}
   view.setPointerCapture(e.pointerId)
   drag=start.card.dataset.id
   start.card.classList.add('moving')
   ghost=document.createElement('div')
   ghost.className='drag-label'
   ghost.textContent=db.get(drag).title
   document.body.append(ghost)
   scrollFrame=requestAnimationFrame(scrollEdge)
  }
  start.x=e.clientX;start.y=e.clientY;paint()
 })
 document.addEventListener('pointerup',e=>finish(e,true))
 document.addEventListener('pointercancel',e=>finish(e))
 view.addEventListener('lostpointercapture',e=>finish(e))
 document.addEventListener('keydown',e=>{if(e.key==='Escape')finish()})
 window.addEventListener('blur',()=>finish())
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')finish()})
}
function clearDrag(){document.querySelectorAll('.over,.before,.after').forEach(el=>el.classList.remove('over','before','after'))}
function endDrag(){clearDrag();document.querySelector('.moving')?.classList.remove('moving');drag='';if(delayed)queueMicrotask(flushUpdate)}
$('#view').addEventListener('dragstart',e=>{
 if(saving){e.preventDefault();return}
 const a=e.target.closest('article');if(!a)return
 drag=a.dataset.id;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',drag);a.classList.add('moving')
})
$('#view').addEventListener('dragover',e=>{
 if(!drag)return
 const lane=e.target.closest('.lane'),a=e.target.closest('article')
 clearDrag();if(!lane)return
 e.preventDefault();e.dataTransfer.dropEffect='move';lane.classList.add('over')
 if(a&&a.dataset.id!==drag)a.classList.add(e.clientY>a.getBoundingClientRect().top+a.offsetHeight/2?'after':'before')
})
$('#view').addEventListener('drop',e=>{
 const lane=e.target.closest('.lane'),a=e.target.closest('article')
 if(!drag||!lane)return
 e.preventDefault()
 const id=drag,after=a?e.clientY>a.getBoundingClientRect().top+a.offsetHeight/2:false
 endDrag();relocate(id,lane.dataset.group,a?.dataset.id,after)
})
document.addEventListener('dragend',endDrag)
$('#q').oninput=e=>{term=e.target.value.toLowerCase().trim();expanded={};render()}
function projects(){
$('#project').innerHTML='<option value="">全部项目</option>'+[...new Set(rows.map(t=>t.project))].sort((a,b)=>a.localeCompare(b,'zh')).map(p=>`<option value="${esc(p)}">${esc(p)}</option>`).join('')
}
projects()
$('#project').onchange=e=>{project=e.target.value;expanded={};render()}
document.querySelectorAll('[data-icon]').forEach(s=>s.innerHTML=icon(s.dataset.icon))
function flushUpdate(){
 if(drag||!delayed)return
 const data=delayed;delayed=null
 if(!data.rows||!data.lanes)return
 if(data.targets)seed.targets=data.targets
 const top=window.scrollY,left=$('#view').scrollLeft
 rows.splice(0,rows.length,...data.rows);lanes.splice(0,lanes.length,...data.lanes)
 db.clear();laneMap.clear()
 for(const t of rows)db.set(t.id,t)
 for(const g of lanes)laneMap.set(g.id,g)
 for(const [id,lane] of Object.entries(prefs.move))if(!laneMap.has(lane))delete prefs.move[id]
 if(project&&!rows.some(t=>t.project===project))project=''
 projects();render();stamp()
 $('#view').scrollLeft=left
 if(top)window.scrollTo(0,top)
 if(dlg.open&&focused){
  if(!db.has(focused)){dlg.close();notify('对话已移出看板')}
  else detail(focused)
 }
}
if(seed.sync){
 applyUpdate=data=>{
  lastFailure=''
  seed.sync=data.sync;seed.time=data.time
  if(data.rows&&data.revision!==seed.revision){
   seed.revision=data.revision;delayed=data;flushUpdate()
  }
  stamp()
  if(dlg.open&&!focused)liveInfo()
 }
 failBoard=(msg,changed)=>{
  lastFailure=msg
  if(changed){for(const h of seed.hosts)seed.sync[h]={status:'changed',time:0}}
  if(changed){drag='';delayed=null;seed.revision='';rows.length=0;db.clear();laneMap.clear();lanes.length=0;project='';projects();if(dlg.open)dlg.close();$('#view').textContent=msg;$('#filters').replaceChildren();$('#laneTabs').replaceChildren();$('#seed').textContent='{}'}
  stamp()
  if(dlg.open&&!focused)liveInfo()
 }
 $('#seed').textContent='{}'
}
stamp()
narrow.addEventListener('change',render)
render()
if(!saved&&!twoWay)notify('当前浏览器不支持保存偏好')
})();
