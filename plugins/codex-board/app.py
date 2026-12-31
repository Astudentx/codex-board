"""Codex sidebar app. User-initiated grouping and navigation. No listener or model calls."""
import json, sys, base64
from urllib.parse import urlencode
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from live import Live, AccountChanged, ID, HOST, NAMES, MoveError
from runtime import VERSION, launch_thread, utf8_stdio
engine=None

ASSETS = Path(__file__).resolve().parent/'skills'/'codex-board'/'assets'
URI = 'ui://codex-board/tasks-v5.html'
ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect width="48" height="48" rx="13" fill="#385ad0"/><path d="M13 14v20m11-20v12m11-12v16" fill="none" stroke="white" stroke-width="6" stroke-linecap="round"/></svg>'
ICONS = [{'src':'data:image/svg+xml;base64,'+base64.b64encode(ICON.encode()).decode(),'mimeType':'image/svg+xml'}]
RESOURCE = {'uri':URI,'name':'任务看板','mimeType':'text/html;profile=mcp-app'}
TOOL = {
    'name':'task_board','title':'任务看板','icons':ICONS,
    'description':'在用户要求打开 Codex 任务看板时，自动同步本机和 big15 的会话列表和分组，浏览时只读，用户跨组拖动时可更新单条会话分组。',
    'inputSchema':{'type':'object','properties':{},'additionalProperties':False},
    'annotations':{'readOnlyHint':True,'openWorldHint':False,'destructiveHint':False,'idempotentHint':True},
    '_meta':{'ui':{'resourceUri':URI,'visibility':['app','model']},
             'openai/outputTemplate':URI,'openai/widgetAccessible':True,
             'openai/ui':{'entrypoints':[{'type':'global'},{'type':'thread'}]}}
}
DATA_TOOL = {**TOOL,'name':'read_board_snapshot','title':'同步看板',
    'inputSchema':{'type':'object','properties':{'revision':{'type':'string','maxLength':32},'force':{'type':'boolean'}},'additionalProperties':False},
    'description':'仅供打开的看板按需读取更新。','_meta':{'ui':{'visibility':['app']}}}
OPEN_TOOL = {'name':'open_board_thread','title':'打开原对话',
    'description':'仅在用户点击看板中的会话时，用 Codex 打开对应主机的原对话。',
    'inputSchema':{'type':'object','required':['id','host'],'additionalProperties':False,
                   'properties':{'id':{'type':'string','format':'uuid'},'host':{'type':'string','enum':list(NAMES)}}},
    'annotations':{'readOnlyHint':True,'destructiveHint':False,'openWorldHint':False,'idempotentHint':True},
    '_meta':{'ui':{'visibility':['app']}}}

MOVE_TOOL = {'name':'move_board_thread','title':'移动会话分组',
    'description':'仅在用户主动跨组拖动或选择分组时，将一条会话移入对应主机分组。不会改变项目归属、发送消息或调用模型。',
    'inputSchema':{'type':'object','required':['id','host','destination','token'],'additionalProperties':False,
                   'properties':{'id':{'type':'string','format':'uuid'},'host':{'type':'string','enum':list(NAMES)},
                   'destination':{'type':'string','maxLength':36},'token':{'type':'string','pattern':'^[a-f0-9]{24}$'}}},
    'annotations':{'readOnlyHint':False,'destructiveHint':False,'openWorldHint':False,'idempotentHint':True},
    '_meta':{'ui':{'visibility':['app']}}}

def move_thread(args):
    global engine
    def error(msg):
        return {'isError':True,'content':[{'type':'text','text':msg}],'structuredContent':{'moved':False,'message':msg}}
    if not isinstance(args,dict) or set(args)!={'id','host','destination','token'} or not all(isinstance(v,str) for v in args.values()):
        return error('无效的移动请求')
    h,tid,dest,token=(args[key] for key in ('host','id','destination','token'))
    if h not in NAMES or not ID.fullmatch(tid) or len(token)!=24 or any(c not in "abcdef0123456789" for c in token) or not (dest in ('inbox','pinned') or ID.fullmatch(dest)):
        return error('无效的会话或分组')
    try:
        if engine is None:engine=Live()
        data=engine.move(h,tid,dest,token)
        row=next(r for r in data['rows'] if r['id']==tid and r['host']==h)
        msg='主机已保存 · 侧栏待刷新' if row['sidebarPending'] else '分组已更新'
        return {'content':[{'type':'text','text':msg}],'structuredContent':{'moved':True,'message':msg,'row':row},'_meta':{'boardData':data}}
    except MoveError as exc:return error(str(exc))
    except Exception:return error('暂时无法确认分组更新，请刷新后核对。')

def open_thread(args):
    """Navigation only. Never accept an arbitrary URL, host, command or title."""
    global engine
    def reply(ok,msg):
        return {'isError':not ok,'content':[{'type':'text','text':msg}],'structuredContent':{'opened':ok}}
    if not isinstance(args,dict) or set(args)!={'id','host'}:return reply(False,'无效的对话参数')
    tid,h=args['id'],args['host']
    if not isinstance(tid,str) or not ID.fullmatch(tid) or h not in NAMES:
        return reply(False,'无效的对话或主机')
    try:
        if engine is None:engine=Live()
        data=engine.get()
        if not any(t['host']==h and t['id']==tid for t in data['rows']):
            return reply(False,'此会话已不在看板中，请刷新后重试。')
        url='codex://threads/'+tid
        if h=='big15':url+='?'+urlencode({'hostId':HOST})
        launch_thread(url)
        return reply(True,'已请求 Codex 打开原对话')
    except AccountChanged:
        return reply(False,'看板账号已变化，请重新打开看板。')
    except Exception:
        return reply(False,'无法打开对话，请检查 Codex 和主机连接后重试。')

def read_live(args):
    global engine
    try:
        if engine is None:engine=Live()
        data=engine.get(force=args.get('force') is True)
        count=len(data['rows'])
        summary={'count':count,'sources':{h:v['status'] for h,v in data['sync'].items()}}
        if args.get('revision')==data['revision']:
            data={k:v for k,v in data.items() if k in ('nextMs','sync','time','revision')}
        return {'content':[{'type':'text','text':f'任务看板 · {count} 条会话'}],
                'structuredContent':summary,'_meta':{'boardData':data}}
    except Exception as err:
        if isinstance(err,FileNotFoundError):
            message='尚未完成本机配置。请运行安装包中的安装脚本，再打开看板。'
            return {'content':[{'type':'text','text':message}], '_meta':{'boardError':message,'changed':True}}
        changed=isinstance(err,AccountChanged)
        message='账号与看板绑定不一致，已暂停展示。请在原账号打开。' if changed else '暂时无法读取看板，稍后自动重试。'
        return {'content':[{'type':'text','text':message}], '_meta':{'boardError':message,'changed':changed}}

def widget():
    text=lambda name:(ASSETS/name).read_text(encoding='utf8')
    markup=text('board.html').replace('__SNAPSHOT__','{}').replace('/*__CSS__*/',text('style.css'))
    script=text('bridge.js').replace('/*__APP__*/',text('board.js'))
    return markup.replace('/*__JS__*/',script)

def dispatch(req):
    method=req['method']
    p=req.get('params') or {}
    if method=='initialize':
        return dict(protocolVersion=p.get('protocolVersion','2025-06-18'),capabilities={'tools':{},'resources':{}},
                    serverInfo=dict(name='codex-board',title='任务看板',version=VERSION,icons=ICONS))
    if method=='ping':return {}
    if method=='tools/list':return {'tools':[TOOL,DATA_TOOL,OPEN_TOOL,MOVE_TOOL]}
    if method=='resources/list':return {'resources':[RESOURCE]}
    if method=='resources/templates/list':return {'resourceTemplates':[]}
    if method=='resources/read' and p.get('uri') in (URI,'ui://codex-board/tasks-v4.html','ui://codex-board/tasks-v3-1.html','ui://codex-board/tasks-v3.html','ui://codex-board/tasks-v2.html'):
        return {'contents':[{**RESOURCE,'uri':p['uri'],'text':widget(),'_meta':{'ui':{'prefersBorder':False,'csp':{'connectDomains':[],'resourceDomains':[]}}}}]}
    if method=='tools/call' and p.get('name')=='move_board_thread':return move_thread(p.get('arguments'))
    if method=='tools/call' and p.get('name')=='open_board_thread':return open_thread(p.get('arguments'))
    if method=='tools/call' and p.get('name') in ('task_board','read_board_snapshot'):
        args=p.get('arguments') or {}
        if not isinstance(args,dict) or set(args)-{'force','revision'}:raise KeyError('invalid')
        return read_live(args)
    raise KeyError(method)

def main():
    for line in sys.stdin:
        try:
            req=json.loads(line)
            if not isinstance(req,dict) or 'id' not in req:continue
            out={'jsonrpc':'2.0','id':req['id']}
            try:out['result']=dispatch(req)
            except (KeyError,TypeError):out['error']={'code':-32601,'message':'Unsupported method or arguments'}
            print(json.dumps(out,ensure_ascii=False,separators=(',',':')),flush=True)
        except (ValueError,OSError):continue
if __name__=='__main__':
    utf8_stdio()
    try:main()
    finally:
        if engine is not None:engine.close()
