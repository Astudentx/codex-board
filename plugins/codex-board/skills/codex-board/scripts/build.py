"""Build one local HTML file. The data never goes into plugin sources."""
import argparse, json, os, pathlib, tempfile, re
ASSETS = pathlib.Path(__file__).resolve().parent.parent / 'assets'
def make(data):
    lanes = {g['id'] for g in data['lanes']}
    if len(lanes) != len(data['lanes']) or not data['rows'] or not all(re.fullmatch('[A-Za-z0-9:_-]+',g) for g in lanes):
        raise ValueError('Invalid lane or chat list')
    seen = set()
    for t in data['rows']:
        if t['lane'] not in lanes or t['id'] in seen or not re.fullmatch('[0-9a-f-]{36}',t['id'],re.I):
            raise ValueError('Invalid thread or lane')
        seen.add(t['id'])
    def read(name):
        return (ASSETS / name).read_text(encoding='utf8')
    raw = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    return read('board.html').replace('/*__CSS__*/',read('style.css')).replace('/*__JS__*/',read('board.js')).replace('__SNAPSHOT__',raw)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('snapshot',type=pathlib.Path)
    p.add_argument('output',type=pathlib.Path)
    args=p.parse_args()
    if args.output.name!='任务看板.html': raise ValueError('Choose a board directory and 任务看板.html')
    data=json.loads(args.snapshot.read_text(encoding='utf8'))
    html=make(data)
    if args.output.exists():
        current=args.output.read_text(encoding='utf8')
        if 'id="seed" type="application/json"' not in current: raise ValueError('Refusing to replace an unrelated file')
        old=json.loads(current.split('id="seed" type="application/json">',1)[1].split('</script>',1)[0])
        if any(host not in data['hosts'] for host in old['hosts']): raise ValueError('Missing host. Kept the last complete board.')
    with tempfile.NamedTemporaryFile(dir=args.output.parent,mode='w',encoding='utf8',delete=False) as out:
        out.write(html)
    os.replace(out.name,args.output)
    if (args.snapshot.parent.resolve() == args.output.parent.resolve() and
        args.snapshot.name == '.snapshot-'+str(data['time'])+'.private.json'):
        args.snapshot.unlink()
    print('Board ready:',len(data['rows']),'chats,',len(data['lanes']),'groups')
