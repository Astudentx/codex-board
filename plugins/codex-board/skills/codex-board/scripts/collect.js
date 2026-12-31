// Run with the Codex desktop tools bridge. No shell, SSH or direct database access.
async function collect(tools, source) {
  async function read(name, args) {
    const res = await tools['mcp__codex_app__'+name](args)
    if (res.isError) throw Error(name+' failed')
    return JSON.parse(res.content[0].text)
  }
  const projects = (source ? source.projects : (await read('list_projects',{})).projects)
    .filter(p=>p.projectKind==='local'||(p.projectKind==='remote'&&p.hostDisplayName==='big15'))
  const hosts = [...new Set(['local', ...projects.map(p=>p.hostId)])]
  const projectsById = new Map(projects.map(p=>[p.projectId,p]))
  const history = []
  for (const hostId of hosts) {
    if(source){history.push(...source[hostId]);continue}
    let cursor
    const seen = new Set()
    do{
      const data=await read('list_threads',{mode:'history',hostId,limit:50,archived:false,...(cursor?{cursor}:{})})
      if(!Array.isArray(data.threads)) throw Error('Missing threads')
      history.push(...data.threads)
      cursor=data.nextCursor
      if(cursor && seen.has(cursor)) throw Error('Repeated history page')
      seen.add(cursor)
    }while(cursor)
  }
  const recent=source?source.recent:await read('list_threads',{mode:'recent',limit:50})
  if ((recent.unavailableHosts||[]).some(x=>hosts.includes(x.hostId||x))) throw Error('Host not reachable, keep the last board')
  const updated=new Map(recent.threads.filter(t=>t.kind==='codex').map(t=>[t.hostId+'/'+t.id,t]))
  const sections = new Map(), direct = new Map()
  const groups=recent.sections.filter(s=>!['threads','chats','pinned'].includes(s.sectionId))
  const lanes=groups.map((s,i)=>({id:s.sectionId,name:String(s.name).slice(0,70),tone:({Doing:'doing',ToDo:'inbox',Done:'done',LongTerm:'long'})[s.name]||['doing','long','done','inbox'][i%4]}))
  lanes.push({id:'pinned',name:'已置顶',tone:'doing'},{id:'inbox',name:'待整理',tone:'inbox'})
  for(const s of [...recent.sections.filter(s=>s.sectionId==='pinned'),...groups])
    for(const key of s.itemKeys) {
      if(key.startsWith('codex:project:')) sections.set(key.slice('codex:project:'.length),s.sectionId)
      const chat=key.match(/^codex:(?:conversation|thread):.*?([0-9a-f-]{36})$/i)
      if(chat)direct.set(chat[1],s.sectionId)
    }
  const unique=new Map()
  for(const row of history){
    if(row.kind!=='codex'||!hosts.includes(row.hostId)||!/^[\da-f]{8}(-[\da-f]{4}){3}-[\da-f]{12}$/i.test(row.id)) continue
    const key=row.hostId+'/'+row.id, rt=updated.get(key)
    const t=rt&&rt.updatedAt>=row.updatedAt?rt:row
    const local=t.hostId==='local'
    const pid=t.projectId===undefined?row.projectId:t.projectId
    const project=projectsById.get(pid)
    const sec=sections.get(pid)
    const basename=String(t.cwd||row.cwd||'').split(/[\\/]/).filter(Boolean).pop()
    const active=t.status==='active'
    const waiting=active && /waiting|approval|input|permission/i.test(JSON.stringify(t.activeFlags||[]))
    const state=waiting?'wait':active?'active':t.status==='idle'?'idle':/error|failed/i.test(t.status)?'error':'unknown'
    const lane=direct.get(t.id)||sec||'inbox'
    const clean=s=>String(s||'').replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g,' ').replace(/\s+/g,' ').trim()
      .replace(/(?:sk-[\w-]{15,}|gh[pousr]_[\w]{16,}|Bearer\s+\S+|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,})/gi,'[已隐藏]')
    let title=clean(t.title)||'未命名对话'
    if(title.length>88)title=title.slice(0,87)+'…'
    unique.set(key,{id:t.id,host:local?'本机':'big15',project:clean(project?.label)||(pid?(clean(basename).slice(0,55)||'其他项目'):'未分项目'),
      title,lane,state,unread:!!t.isUnread,at:Number(t.updatedAt)||0})
  }
  const rows=[...unique.values()].sort((a,b)=>b.at-a.at||a.id.localeCompare(b.id))
  if(!rows.length)throw Error('No visible chats, retain the previous board')
  return {time:Date.now(),lanes,hosts:hosts.map(x=>x==='local'?'本机':'big15'),rows}
}
