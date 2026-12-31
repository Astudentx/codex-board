"""One-time desktop calibration. Keep only discrepancies and the two host scopes."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from live import (Connection,NAMES,Sidebar,digest,read_file,settings,write_file,now,PRIVATE,ID)
def calibrate(desktop):
    bind={'accounts':{},'exceptions':{},'additional':[]}
    caches={}
    names=[h for h in NAMES if h in desktop]
    if not names or names[0]!='本机':raise ValueError('Missing desktop data')
    for h in names:
        peer=Connection(h)
        try:
            account,rows=peer.fetch()
            bind['accounts'][h]=digest(account)
            if h=='本机':
                side=Sidebar(settings(account))
                if desktop['sections']!=[g['id'] for g in side.lanes[:-2]]:raise ValueError('Sidebar changed, refresh the calibration input')
            expected=set(desktop[h])
            if not expected or not all(ID.fullmatch(t) for t in expected):raise ValueError('bad baseline')
            ids={t['id'] for t in rows}
            if h=='big15' and expected-ids:
                bind['additional']=sorted(expected-ids)
                account,rows=peer.fetch(bind)
                ids={t['id'] for t in rows}
            if ids!=expected:raise ValueError((h,'list changed; repeat comparison',len(expected-ids),len(ids-expected)))
            for t in rows:
                pid=side.project(h,t)
                native=desktop[h][t['id']]
                if native!=pid:
                    if native and (h,native) not in side.projects:raise ValueError('project')
                    bind['exceptions'][t['id']]={'native':native,'fingerprint':side.fingerprint(h,t)}
            print(h,'matched',len(ids),'project corrections',sum(t['id'] in bind['exceptions'] for t in rows),flush=True)
            caches[h]=dict(time=now(),rows=rows,account=digest(account))
        finally:peer.close()
    if len(bind['exceptions'])>max(5,len(expected)//5):raise ValueError('too many project discrepancies')
    names=[h for h in NAMES if h in desktop]
    if not names or names[0]!='本机':raise ValueError('Missing desktop data')
    for h in names:write_file(h+'.json',caches[h])
    write_file('sources.json',bind)
    print('additional desktop-visible remote IDs:',len(bind['additional']))
if __name__=='__main__':
    calibrate(read_file('desktop.private.json'))
    (PRIVATE/'desktop.private.json').unlink()
