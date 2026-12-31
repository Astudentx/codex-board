"""Read-only polling with a separate, user-initiated section move."""
import collections, contextlib, hashlib, json, re, queue
import sqlite3, subprocess, threading, time
from runtime import (STATE, PRIVATE, WINDOWS, VERSION, command, atomic_write, path_key, basename)
from pathlib import Path

HOST='remote-ssh-discovered:big15'
NAMES=('本机','big15')
PIN='01984de2-8f74-7c91-a3b2-5c5e937cf318'
ID=re.compile(r'[\da-fA-F]{8}-(?:[\da-fA-F]{4}-){3}[\da-fA-F]{12}')
def now():return int(time.time()*1000)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def clean(s,n=90):
    s=' '.join(re.sub(r'[\0-\x1f\x7f\u202a-\u202e\u2066-\u2069]',' ',str(s or '')).split())
    s=re.sub(r'(?:sk-[\w-]{15,}|gh[pousr]_[\w]{16,}|Bearer\s+\S+|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,})','[已隐藏]',s,flags=re.I)
    return s[:n-1]+'…' if len(s)>n else s
def read_file(name):
    path=PRIVATE/name
    if path.is_symlink() or path.stat().st_size>16000000:raise ValueError('unsafe cache')
    return json.loads(path.read_text(encoding='utf8'))
def write_file(name,value):
    atomic_write(PRIVATE/name,json.dumps(value,ensure_ascii=False,separators=(',',':')))


def read_messages(stream, inbox):
    # Windows select() does not accept anonymous pipes. One reader per connection
    # lets the caller time out without leaving a read on a future connection.
    try:
        while True:
            line=stream.readline(24000001)
            if not line or len(line)>24000000 or not line.endswith(b'\n'):return
            response=json.loads(line)
            if isinstance(response,dict) and 'id' in response and 'method' not in response:
                inbox.put(response)
    except (ValueError,OSError):
        pass
    finally:
        inbox.put(None)

class AccountChanged(Exception):pass
class MoveError(Exception):pass
class Connection:
    """One stdio connection per host. No model generation or user turns."""
    def __init__(self,host):
        self.host=host
        self.lock=threading.Lock()
        self.p=None
        self.serial=0
        self.last=0
    def close(self):
        p,self.p=self.p,None
        if p is None:return
        with contextlib.suppress(OSError):p.stdin.close()
        try:p.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(OSError):p.terminate()
            try:p.wait(timeout=.5)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(OSError):p.kill()
                p.wait()
        self.reader.join(timeout=1)
        if not self.reader.is_alive():p.stdout.close()
    def send(self,msg):
        self.p.stdin.write((json.dumps(msg,separators=(',',':'))+'\n').encode())
        self.p.stdin.flush()
    def ask(self,method,params):
        if self.deadline<=time.monotonic():raise TimeoutError()
        self.serial+=1
        self.send(dict(id=self.serial,method=method,params=params))
        while True:
            left=self.deadline-time.monotonic()
            if left<=0:raise TimeoutError()
            try:resp=self.inbox.get(timeout=left)
            except queue.Empty:raise TimeoutError() from None
            if resp is None:raise EOFError()
            if resp.get('id')!=self.serial:continue
            if 'error' in resp:raise ValueError(method)
            return resp['result']
    def start(self,deadline=None):
        self.deadline=deadline if deadline is not None else time.monotonic()+(18 if self.host=='big15' else 5)
        if self.p and self.p.poll() is None:return
        self.close()
        self.inbox=queue.SimpleQueue()
        self.p=subprocess.Popen(command(self.host),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,cwd=str(Path.home()),
                    creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
        self.reader=threading.Thread(target=read_messages,args=(self.p.stdout,self.inbox),daemon=True)
        self.reader.start()
        self.ask('initialize',{'clientInfo':{'name':'codex_board_reader','version':VERSION},
                               'capabilities':{'experimentalApi':True}})
        self.send({'method':'initialized','params':{}})
    def account(self):
        sessions=self.ask('accountSession/list',{})['sessions']
        active=next((s.get('selectedWorkspaceAccountId') for s in sessions if s['isActive']),None)
        if not active:raise AccountChanged()
        return active
    def history(self,extra=()):
        rows={}
        def collect(args):
            seen=set()
            while True:
                page=self.ask('thread/list',args)
                states=page.get('readStates') or {}
                for a in page['data']:
                    k=a['id']
                    if not ID.fullmatch(k) or a.get('ephemeral'):continue
                    if 'includedThreadIds' in args and k not in args['includedThreadIds']:raise ValueError('scope')
                    status=a.get('status') or {}
                    state={'active':'active','idle':'idle','systemError':'error','error':'error'}.get(status.get('type'),'unknown')
                    if state=='active' and re.search(r'waiting|approval|input|permission',str(status.get('activeFlags')),re.I):state='wait'
                    rows[k]=dict(id=k,title=clean(a.get('name') or a.get('preview'),88) or '未命名对话',
                        at=int(a['updatedAt']),state=state,unread=bool((states.get(k) or {}).get('firstUnread')),
                        cwd=a.get('cwd') or '',pid=a.get('projectId'),section=(a.get('section') or {}).get('id'))
                cur=page.get('nextCursor')
                if not cur:break
                if cur in seen or len(seen)>100:raise ValueError('pagination')
                seen.add(cur)
                args['cursor']=cur
        collect(dict(archived=False,sortKey='updated_at',limit=100,useStateDbOnly=True,currentAccountOnly=True))
        missing=[k for k in extra if ID.fullmatch(k) and k not in rows]
        for i in range(0,len(missing),100):
            collect(dict(archived=False,limit=100,useStateDbOnly=True,includedThreadIds=missing[i:i+100]))
        return list(rows.values())
    def fetch(self,binding=None):
        with self.lock:
            try:
                self.start()
                account=self.account()
                if binding and digest(account)!=binding['accounts'][self.host]:raise AccountChanged()
                rows=self.history(binding.get('additional',[]) if binding and self.host=='big15' else ())
                self.last=time.monotonic()
                return account,rows
            except Exception:
                self.close()
                raise

def settings(account):
    keys=('thread-project-assignments','local-projects','remote-projects','pinned-project-ids',
          'projectless-thread-ids','pinned-thread-ids','thread-project-membership-host-ids')
    with contextlib.closing(sqlite3.connect(STATE.as_uri()+'?mode=ro',uri=True,timeout=.35)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        glob={k:json.loads(v) for k,v in db.execute("SELECT key,value FROM settings WHERE scope='global' AND key in (%s)"%','.join('?'*len(keys)),keys)}
        matches=[(scope,entry[account]) for scope,value in db.execute("SELECT scope,value FROM settings WHERE key='sidebar-custom-sections-v3'") for entry in [json.loads(value)] if account in entry]
        if not matches:
            # A new profile can have no custom groups. Never fall back to another account's groups.
            glob['sidebar']={'sectionOrder':[],'sections':[]}
            return glob
        if len(matches)!=1:raise AccountChanged()
        scope,sidebar=matches[0]
        glob['sidebar']=sidebar
        glob['orderedPins']=[]
        for (v,) in db.execute("SELECT value FROM settings WHERE scope=? AND key='unified-sidebar-pinned-order-v1'",(scope,)):
            glob['orderedPins']=json.loads(v)
        return glob

class Sidebar:
    def __init__(self,config):
        self.config=config
        side=config['sidebar']
        order={k:i for i,k in enumerate(side.get('sectionOrder',[]))}
        groups=sorted(side.get('sections',[]),key=lambda g:order.get('custom:'+g['id'],99999))
        self.lanes=[]
        self.byProject={pid:'pinned' for pid in config.get('pinned-project-ids',[])}
        self.direct={tid:'pinned' for tid in config.get('pinned-thread-ids',[]) if isinstance(tid,str)}
        self.section={PIN:'pinned'}
        self.targets={h:{'pinned':PIN} for h in NAMES}
        self.migrated=set(side.get('appServerMigratedHostIds',[]))
        def put(item,lane):
            if item.startswith('codex:project:'):self.byProject[item[14:]]=lane
            elif item.startswith(('codex:thread:','codex:conversation:')) and ID.fullmatch(item[-36:]):self.direct[item[-36:]]=lane
        for item in config.get('orderedPins',[]):
            if not item.startswith('codex:project:'):put(item,'pinned')
        for i,g in enumerate(groups):
            gid=g['id']
            if not ID.fullmatch(gid):raise ValueError('section id')
            name=clean(g['name'],70)
            tone={'Doing':'doing','ToDo':'inbox','Done':'done','LongTerm':'long'}.get(name,['doing','long','done','inbox'][i%4])
            self.lanes.append(dict(id=gid,name=name,tone=tone))
            for h,host in [('本机','local'),('big15',HOST)]:
                key=(g.get('hostSectionIds') or {}).get(host)
                if key and ID.fullmatch(key):
                    self.section[key]=gid
                    self.targets[h][gid]=key
            self.section[gid]=gid
            for k in g.get('itemKeys',[]):put(k,gid)
        self.lanes.extend([dict(id='pinned',name='已置顶',tone='doing'),dict(id='inbox',name='待整理',tone='inbox')])
        self.projects={}
        self.roots=collections.defaultdict(set)
        self.primary=collections.defaultdict(set)
        for p in config.get('local-projects',{}).values():
            self.add('本机',p['id'],p.get('name'),p['rootPaths'])
        for p in config.get('remote-projects',[]):
            if p['hostId']==HOST:self.add('big15',p['id'],p.get('label'),[p['remotePath']])
        self.unassigned=set(config.get('projectless-thread-ids',[]))
    def add(self,h,pid,label,roots):
        self.projects[h,pid]=clean(label or (basename(h,roots[0]) if roots else ''),100) or '其他项目'
        if roots:self.primary[h,path_key(h,roots[0])].add(pid)
        for path in roots:self.roots[h,path_key(h,path)].add(pid)
    def project(self,h,t):
        k=t['id']
        ref=self.config.get('thread-project-assignments',{}).get(k) or {}
        if t['pid']:return t['pid']
        if k in self.unassigned:return None
        if (h=='本机' and ref.get('projectKind')=='local') or (h=='big15' and ref.get('hostId')==HOST):
            return ref.get('projectId')
        root=(h,path_key(h,t['cwd']))
        primary=self.primary.get(root,())
        if len(primary)==1:return next(iter(primary))
        candidates=self.roots.get(root,())
        return next(iter(candidates)) if len(candidates)==1 else None
    def row(self,h,t,exceptions):
        k=t['id']
        if not ID.fullmatch(k):raise ValueError('thread ID')
        pid=self.project(h,t)
        conflict=exceptions.get(k)
        if conflict and conflict['fingerprint']==self.fingerprint(h,t):
            native=conflict['native']
            if native is None or (h,native) in self.projects:pid=native
        base=self.byProject.get(pid,'inbox')
        desktop=self.direct.get(k) or base
        migrated=('local' if h=='本机' else HOST) in self.migrated
        server=self.section.get(t['section'])
        lane=server or (base if migrated and not t['section'] else desktop)
        token=digest(json.dumps([h,k,t['section'],pid,base,t['cwd']],ensure_ascii=False))[:24]
        label=self.projects.get((h,pid)) or (clean(basename(h,t['cwd']),65) if pid else '未分项目')
        return dict(id=k,host=h,title=clean(t['title'],88),at=int(t['at']),state=t['state'],unread=bool(t['unread']),
                    project=label,lane=lane,baseLane=base,explicit=bool(server),desktopLane=desktop,
                    sidebarPending=desktop!=lane,moveToken=token if migrated and (not t['section'] or server) else '')
    def fingerprint(self,h,t):
        k=t['id']
        raw=[h,t['cwd'],t['pid'],self.project(h,t),self.config.get('thread-project-assignments',{}).get(k),
             self.config.get('thread-project-membership-host-ids',{}).get(k),k in self.unassigned]
        # Discard a cached correction when its project roots or desktop mapping change.
        root=(h,path_key(h,t['cwd']))
        raw.extend([sorted(self.roots.get(root,())),sorted(self.primary.get(root,()))])
        return digest(json.dumps(raw,sort_keys=True))


def make_board(side,binding,caches,states):
    rows=[]
    status={}
    for h in NAMES:
        src=caches.get(h,{})
        status[h]=dict(status=states[h],time=src.get('time',0))
        rows.extend(side.row(h,t,binding['exceptions']) for t in src.get('rows',[]))
    rows.sort(key=lambda t:(-t['at'],t['id']))
    targets={h:sorted(side.targets[h]) for h in NAMES}
    revision=digest(json.dumps([rows,side.lanes,side.targets],ensure_ascii=False,sort_keys=True))[:20]
    return dict(time=now(),hosts=list(NAMES),lanes=side.lanes,rows=rows,sync=status,revision=revision,targets=targets)

class Live:
    def __init__(self):
        self.clients={h:Connection(h) for h in NAMES}
        self.binding=read_file('sources.json')
        self.caches={}
        self.states={h:'connecting' if h in self.binding['accounts'] else 'unbound' for h in NAMES}
        self.next={h:0 for h in NAMES}
        self.period={'本机':3,'big15':10}
        self.lock=threading.RLock()
        self.localAccount=None
        self.side=None
        self.opened=0
        self.running={}
        self.closed=False
        self.reaper=None
        for h in NAMES:
            try:
                cache=read_file(h+'.json')
                if h in self.binding['accounts'] and cache['account']==self.binding['accounts'][h]:self.caches[h]=cache
            except (ValueError,OSError,KeyError):pass
    def fetch(self,h):
        try:
            account,rows=self.clients[h].fetch(self.binding)
            if h=='本机':
                sidebar=Sidebar(settings(account))
            cache=dict(time=now(),rows=rows,account=digest(account))
            with self.lock:
                if self.closed:return
                if h=='本机':
                    self.localAccount=account
                    self.side=sidebar
                self.caches[h]=cache
                self.states[h]='live'
                self.next[h]=max(self.next[h],time.monotonic()+.3)
                with contextlib.suppress(OSError):write_file(h+'.json',cache)
        except AccountChanged:
            with self.lock:
                self.caches.pop(h,None)
                self.states[h]='changed'
                if h=='本机':self.localAccount=None
        except Exception:
            with self.lock:self.states[h]='offline'
    def start(self,h,force=False):
        if h not in self.binding['accounts']:return None
        t=time.monotonic()
        worker=self.running.get(h)
        if worker and worker.is_alive():return worker
        if not force and self.next[h]>t:return None
        self.next[h]=t+self.period[h]
        worker=threading.Thread(target=self.fetch,args=(h,),daemon=True)
        self.running[h]=worker
        worker.start()
        return worker
    def _idle(self):
        while True:
            time.sleep(3)
            with self.lock:
                if self.closed:return
                if time.monotonic()-self.opened<17:continue
                if any(t.is_alive() for t in self.running.values()):continue
                for c in self.clients.values():c.close()
                self.reaper=None
                return
    def get(self,force=False):
        with self.lock:
            cold=self.side is None
            self.opened=time.monotonic()
            if not self.reaper:
                self.reaper=threading.Thread(target=self._idle,daemon=True)
                self.reaper.start()
            local=self.start('本机',force)
        if local:local.join(5.4 if cold else .7)
        with self.lock:
            if self.localAccount is None or self.side is None:
                raise AccountChanged() if self.states['本机']=='changed' else RuntimeError('desktop unavailable')
            remote=self.start('big15',force)
        if remote and cold:remote.join(.2)
        with self.lock:
            if not self.localAccount:raise AccountChanged()
            board=make_board(self.side,self.binding,self.caches,self.states)
            until=min(self.next[h] for h in NAMES if h in self.binding['accounts'])-time.monotonic()
            if any(t.is_alive() for t in self.running.values()):until=min(until,1.)
            board['nextMs']=max(600,min(3000,int(until*1000)+25))
            return board
    def close(self):
        with self.lock:self.closed=True
        for c in self.clients.values():
            if c.lock.acquire(timeout=.15):
                try:c.close()
                finally:c.lock.release()
            else:
                p=c.p
                if p and p.poll() is None:
                    with contextlib.suppress(OSError):p.terminate()


    def move(self,h,tid,dest,token):
        """Write only one section assignment, scoped to a single board row."""
        if h not in NAMES or not ID.fullmatch(tid):raise MoveError('无效的会话')
        with self.lock:
            self.opened=time.monotonic()
            workers=list(self.running.values())
        end=time.monotonic()+3.5
        for worker in workers:
            if worker.is_alive():worker.join(max(0,end-time.monotonic()))
            if worker.is_alive():raise MoveError('同步尚未完成，请稍后再拖动。')
        with self.lock:
            cached=self.caches.get(h,{}).get('rows',[])
            old=next((x for x in cached if x['id']==tid),None)
            if not old or self.states[h]!='live' or self.states['本机']=='changed':
                raise MoveError('当前主机不可用或会话已移除，没有提交移动。')
        peer=self.clients[h]
        sent=False
        deadline=time.monotonic()+10
        try:
            with contextlib.ExitStack() as stack:
                for host in dict.fromkeys(['本机',h]):
                    c=self.clients[host]
                    stack.enter_context(c.lock)
                    c.start(deadline=deadline)
                    acct=c.account()
                    if digest(acct)!=self.binding['accounts'][host]:raise AccountChanged()
                    if host=='本机':localAccount=acct
                side=Sidebar(settings(localAccount))
                chosen=side.row(h,old,self.binding['exceptions'])
                if not chosen['moveToken'] or chosen['moveToken']!=token:
                    raise MoveError('分组已变化，请刷新后重新拖动。')
                reset=dest==chosen['baseLane']
                if dest=='inbox' and not reset:
                    raise MoveError('待整理由项目归属决定。为保留原项目，请选择其他分组。')
                if not reset and dest not in side.targets[h]:
                    raise MoveError('该分组尚未关联这台主机。请先在 Codex 左栏为它分配一条该主机的对话。')
                target=None if reset else side.targets[h][dest]
                if target:
                    options={}
                    page={'limit':100}
                    for _ in range(20):
                        result=peer.ask('threadSection/list',page)
                        options.update({item['id']:item['name'] for item in result['data']})
                        if not result.get('nextCursor'):break
                        page['cursor']=result['nextCursor']
                    if target not in options or (target!=PIN and clean(options[target],70)!=next(g['name'] for g in side.lanes if g['id']==dest)):
                        raise MoveError('主机分组已变化，未移动。请刷新后重试。')
                def check():
                    extra=h=='big15' and tid in self.binding.get('additional',[])
                    res=peer.ask('thread/list',dict(archived=False,currentAccountOnly=not extra,
                        includedThreadIds=[tid],useStateDbOnly=True,limit=1))
                    if len(res['data'])!=1 or res['data'][0]['id']!=tid:
                        raise MoveError('当前账号下未找到这条未归档会话。')
                    rec=res['data'][0]
                    if (rec.get('cwd') or '')!=old['cwd'] or rec.get('projectId')!=old['pid']:
                        raise MoveError('项目已变化，请刷新后重新操作。')
                    return (rec.get('section') or {}).get('id')
                current=check()
                if current!=old.get('section'):
                    raise MoveError('这条对话已在其他地方移动，请刷新后重试。')
                # Re-read project and desktop mappings after potentially slow remote I/O.
                latest=Sidebar(settings(localAccount))
                if (latest.row(h,old,self.binding['exceptions'])['moveToken']!=token or
                        not reset and latest.targets[h].get(dest)!=target):
                    raise MoveError('分组已变化，请刷新后重新拖动。')
                if current!=target:
                    sent=True
                    peer.ask('thread/section/move',dict(threadId=tid,sectionId=target))
                    if check()!=target:raise MoveError('主机暂未确认移动，正在重新读取。')
                side=Sidebar(settings(localAccount))
                peer.last=time.monotonic()
                with self.lock:
                    self.side=side
                    self.localAccount=localAccount
                    old['section']=target
                    self.next[h]=0
                    self.states[h]='live'
                    with contextlib.suppress(OSError):write_file(h+'.json',self.caches[h])
                    data=make_board(side,self.binding,self.caches,self.states)
                    data['nextMs']=600
                    return data
        except AccountChanged:
            with self.lock:self.next={name:0 for name in NAMES}
            if sent:raise MoveError('账号状态已变化，请核对已提交的移动。')
            raise MoveError('账号已变更，已停止操作。')
        except MoveError:
            with self.lock:self.next[h]=0
            raise
        except Exception:
            with self.lock:self.next[h]=0
            with peer.lock:peer.close()
            if sent:raise MoveError('移动结果暂未确认，将重新读取，不会重复提交。')
            raise MoveError('主机连接或分组检查失败，没有提交移动。')
