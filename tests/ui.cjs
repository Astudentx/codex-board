// Simulate host messages and page visibility without viewing real conversations.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict')
const path=require('node:path').join(__dirname,'../plugins/codex-board/skills/codex-board/assets/')
const read=n=>fs.readFileSync(path+n,'utf8')
const js=read('bridge.js').replace('/*__APP__*/',()=>read('board.js'))
let inc=0,timers=new Map,events={},sent=[],nodes={},local={}
function node(id){
  if(!nodes[id]) nodes[id]={id,style:{},value:'',dataset:{},textContent:'',innerHTML:'',scrollLeft:0,classList:{toggle(){},remove(){},add(){}},
  removeAttribute(){},replaceChildren(){this.innerHTML=''},addEventListener(k,f){events[id+k]=f},showModal(){this.open=true},close(){this.open=false;this.onclose?.()}}
  return nodes[id]
}
const document={visibilityState:'visible',querySelector:s=>s[0]==='#'?node(s.slice(1)):null,
 querySelectorAll:()=>[],getElementById:node,documentElement:{scrollHeight:700},addEventListener(k,f){events['doc'+k]=f}}
const window={parent:{postMessage:m=>sent.push(m)},addEventListener(k,f){events[k]=f},scrollTo(){},scrollY:5}
const ctx=vm.createContext({setTimeout(f,m){timers.set(++inc,{f,m});return inc},clearTimeout(k){timers.delete(k)},document,window,localStorage:{getItem:k=>local[k],setItem:(k,v)=>local[k]=v},console,matchMedia:()=>({matches:false,addEventListener(){}}),queueMicrotask:f=>f()})
vm.runInContext(js,ctx)
const send=o=>events.message({source:window.parent,data:{jsonrpc:'2.0',...o}})
const timer=()=>{let [id,t]=[...timers].sort((a,b)=>a[1].m-b[1].m)[0];timers.delete(id);t.f()}
const res=(id,d)=>send({id,result:{_meta:{boardData:JSON.parse(JSON.stringify(d))}}})
const view=()=>node('view').innerHTML
const click=(action,id)=>events.docclick({target:{closest:s=>s==='button'?{dataset:{do:action}}:s==='[data-id]'&&id?{dataset:{id}}:null}})
const poll=()=>{timer();assert.equal(sent.at(-1).method,'tools/call');return sent.at(-1).id}
const base={hosts:['本机','big15'],time:Date.now(),revision:'A',nextMs:800,sync:{本机:{status:'live',time:Date.now()},big15:{status:'live',time:Date.now()}},
lanes:[{name:'Doing',id:'a',tone:'doing'},{name:'Done',id:'b',tone:'done'}],rows:[{id:'t',title:'test',project:'P',lane:'a',at:20,state:'unknown',host:'本机'}]}
send({id:101,result:{}})
res(poll(),base)
assert.match(node('snapshot').innerHTML,/自动同步/);assert.match(view(),/>test</)
click('favorite','t')
node('q').value='te';node('q').oninput({target:node('q')})
const b=JSON.parse(JSON.stringify(base));b.revision='B';b.rows[0].lane='b';b.rows[0].title='test2'
b.rows.push({...b.rows[0],id:'u',host:'big15',title:'test3',lane:'a'})
res(poll(),b);assert.match(view(),/test3/);assert.match(view(),/test2/);assert.match(view(),/取消收藏/);assert.equal(node('q').value,'te')
assert.doesNotMatch(view(),/复制标题/)
const verifyOpen=(id,host)=>{
 const last=sent.at(-1)
 assert.equal(last.params.name,'open_board_thread')
 assert.equal(last.params.arguments.id,id)
 assert.equal(last.params.arguments.host,host)
 send({id:last.id,result:{structuredContent:{opened:true}}})
}
events.docclick({target:{closest:k=>k==='[data-id]'?{dataset:{id:'u'}}:null}})
verifyOpen('u','big15')
click('launch','t')
verifyOpen('t','本机')
const n=sent.length
click('open','u')
assert.equal(sent.length,n);assert.match(node('sheet').innerHTML,/打开big15原对话/)
click('launch','u')
verifyOpen('u','big15')
events.dockeydown({key:'Enter',target:{matches:k=>k==='article',dataset:{id:'t'}},preventDefault(){}})
verifyOpen('t','本机')
let c=JSON.parse(JSON.stringify(b));c.revision='C';c.rows.splice(1);c.rows[0].title='test4'
events.viewdragstart({target:{closest:()=>({dataset:{id:'t'},classList:{add(){}}})},dataTransfer:{setData(){}}})
res(poll(),c);assert.match(view(),/test3/);events.docdragend();assert.doesNotMatch(view(),/test3/);assert.match(view(),/test4/)
let {revision,nextMs,sync,time}=c;sync.big15.status='offline'
res(poll(),{revision,nextMs,sync,time});assert.match(node('snapshot').innerHTML,/big15 离线/);assert.match(view(),/test4/)
document.visibilityState='hidden';events.docvisibilitychange();assert.equal([...timers.values()].some(t=>t.m===800),false)
document.visibilityState='visible';events.docvisibilitychange();assert.equal(sent.at(-1).method,'tools/call')
res(sent.at(-1).id,base);assert.match(node('snapshot').innerHTML,/自动同步/)
send({id:320,method:'ui/resource-teardown'});assert.equal([...timers.values()].some(t=>t.m===800),false)
console.log('passed: mount, auto refresh, new/rename/move/remove, search, drag, favorites, partial offline, visibility, close')


// v4 two-way grouping, app-only RPCs with delayed desktop acknowledgement.
timers.clear();events={};sent=[];nodes={}
local['codex-board.preferences.v1']=JSON.stringify({move:{u:'b'},favorite:{t:true}})
vm.runInContext(js,ctx)
const live=JSON.parse(JSON.stringify(base))
live.targets={'本机':['a','b'],big15:['a','b']}
Object.assign(live.rows[0],{baseLane:'a',desktopLane:'a',moveToken:'token1'})
live.rows.push({...live.rows[0],host:'big15',id:'u',title:'remote',moveToken:'token2'})
send({id:101,result:{}})
res(poll(),live)
const laneOf=id=>view().split('data-group="').find((s,i)=>i&&s.includes('data-id="'+id+'"'))?.split('"')[0]
const drop=(id,group)=>{
 events.viewdragstart({target:{closest:()=>({dataset:{id},classList:{add(){}}})},dataTransfer:{setData(){}},preventDefault(){}})
 events.viewdrop({target:{closest:s=>s==='.lane'?{dataset:{group}}:null},preventDefault(){}})
 events.docdragend()
}
const moveCount=()=>sent.filter(m=>m.params?.name==='move_board_thread').length
assert.match(node('snapshot').innerHTML,/双向分组/)
assert.match(view(),/取消收藏/)
assert.equal(laneOf('u'),'a')
drop('u','a')
assert.equal(moveCount(),0)
const obsolete=poll()
drop('u','b')
const first=sent.at(-1)
assert.equal(first.params.name,'move_board_thread')
assert.equal(JSON.stringify(first.params.arguments),JSON.stringify({id:'u',host:'big15',destination:'b',token:'token2'}))
assert.match(view(),/正在保存/)
assert.equal(laneOf('u'),'a')
drop('t','b')
assert.equal(moveCount(),1)
res(obsolete,{...live,revision:'R',rows:[]})
assert.equal(laneOf('u'),'a')
let remote=live.rows[1]
Object.assign(remote,{lane:'b',explicit:true,sidebarPending:true,moveToken:'new-token'})
live.revision='D'
send({id:first.id,result:{structuredContent:{moved:true,row:remote},_meta:{boardData:structuredClone(live)}}})
assert.equal(laneOf('u'),'b')
assert.match(view(),/侧栏待刷新/)
assert.match(node('snapshot').innerHTML,/1 条侧栏待刷新/)
click('open','u')
assert.match(node('sheet').innerHTML,/恢复跟随项目/)
assert.match(node('sheet').innerHTML,/<option value="a">Doing<\/option>/)
click('close')
live.revision='E'
Object.assign(remote,{desktopLane:'b',sidebarPending:false})
res(poll(),live)
assert.doesNotMatch(view(),/侧栏待刷新/)
assert.match(node('snapshot').innerHTML,/双向分组/)
click('open','u')
click('follow','u')
assert.equal(sent.at(-1).params.arguments.destination,'a')
assert.equal(sent.at(-1).params.arguments.token,'new-token')
send({id:sent.at(-1).id,result:{isError:true,structuredContent:{moved:false,message:'分组已变化'}}})
assert.equal(laneOf('u'),'b')
assert.equal(node('toast').textContent,'分组已变化')
live.sync.big15.status='offline'
res(poll(),live)
drop('u','a')
assert.equal(moveCount(),2)
assert.equal(laneOf('u'),'b')
drop('t','b')
assert.equal(sent.at(-1).params.arguments.host,'本机')
assert.equal(laneOf('t'),'a')
const localMove=sent.at(-1)
while([...timers.values()].some(t=>t.m===23000))timer()
assert.match(node('toast').textContent,/不会重复提交/)
assert.equal(moveCount(),3)
res(poll(),live)
assert.equal(laneOf('t'),'a')
send({id:localMove.id,result:{structuredContent:{moved:true,row:{...live.rows[0],lane:'b'}}}})
assert.equal(laneOf('t'),'a')
live.revision='F'
Object.assign(live.rows[0],{lane:'b',desktopLane:'b',explicit:true})
res(poll(),live)
assert.equal(laneOf('t'),'b')
assert.equal(moveCount(),3)
assert.equal(sent.some(m=>/message|turn|prompt/.test(m.method||'')),false)
console.log('passed: scoped drags, stale reads, no optimistic write, host confirmation, pending/clear, follow, offline, timeouts, no replay, no model calls')
