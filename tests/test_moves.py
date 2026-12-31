"""Simulate both hosts without starting Codex, SSH, or real conversations."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins'/'codex-board'))
import app,live

def uid(i):return '10000000-0000-0000-0000-%012d'%i
doing,done=uid(3),uid(4)

class MoveTests(unittest.TestCase):
    def setUp(self):
        self.config={'sidebar':{'appServerMigratedHostIds':['local',live.HOST],'sectionOrder':[],
          'sections':[{'name':'Doing','id':doing,'itemKeys':['codex:project:P'],
                       'hostSectionIds':{'local':uid(11),live.HOST:uid(12)}},
                      {'name':'Done','id':done,'itemKeys':[],
                       'hostSectionIds':{'local':uid(21),live.HOST:uid(22)}}]},
          'local-projects':{},'remote-projects':[],'thread-project-assignments':{}}
        self.accounts={h:live.digest(h) for h in live.NAMES}
        self.raw={h:dict(id=uid(i),pid='P',section=None,cwd='/p',title='example',state='idle',unread=False,at=1)
                   for i,h in enumerate(live.NAMES,1)}
        def read(name):
            if name=='sources.json':return dict(accounts=self.accounts,exceptions={})
            h=name[:-5]
            return dict(account=self.accounts[h],time=123,rows=[copy.deepcopy(self.raw[h])])
        with patch.object(live,'read_file',side_effect=read):
            self.engine=live.Live()
        self.addCleanup(self.engine.close)
        self.writes=[]
        self.timeout=False
        self.renamed=False
        self.record=True
        for h in live.NAMES:
            c=self.engine.clients[h]
            self.engine.states[h]='live'
            c.start=lambda **kw:None
            c.account=lambda h=h:h
            c.ask=lambda name,args,h=h:self.rpc(h,name,args)
        for m in (patch.object(live,'settings',side_effect=lambda a:copy.deepcopy(self.config)),
                  patch.object(live,'write_file'),patch.object(app,'engine',self.engine)):
            m.start()
            self.addCleanup(m.stop)
    def rpc(self,h,name,args):
        rec=self.raw[h]
        if name=='threadSection/list':
            return dict(data=[dict(id=uid(21 if h=='本机' else 22),name='removed' if self.renamed else 'Done'),
                              dict(id=live.PIN,name='Pinned')])
        if name=='thread/list':
            self.assertEqual(args['includedThreadIds'],[rec['id']])
            self.assertTrue(args['currentAccountOnly'])
            self.assertFalse(args['archived'])
            return dict(data=[dict(id=rec['id'],projectId=rec['pid'],cwd=rec['cwd'],
                              section=dict(id=rec['section']) if rec['section'] else None)] if self.record else [])
        if name=='thread/section/move':
            self.writes.append((h,args))
            self.assertEqual(args['threadId'],rec['id'])
            if self.timeout:raise TimeoutError()
            rec['section']=args['sectionId']
            return {}
        raise AssertionError(name)
    def row(self,h):
        return live.Sidebar(self.config).row(h,self.engine.caches[h]['rows'][0],{})
    def move(self,h,dest,**opts):
        args={'host':h,'id':self.raw[h]['id'],'destination':dest,'token':self.row(h)['moveToken'],**opts}
        return app.dispatch({'method':'tools/call','params':{'name':'move_board_thread','arguments':args}})
    def test_both_hosts_move_and_clear(self):
        self.assertEqual(app.MOVE_TOOL['_meta']['ui']['visibility'],['app'])
        for i,h in enumerate(live.NAMES,1):
            self.writes.clear()
            before=copy.deepcopy(self.raw)
            old=self.row(h)
            result=self.move(h,done)
            self.assertEqual(self.writes,[(h,dict(threadId=uid(i),sectionId=uid(20+i)))])
            self.assertIn('侧栏待刷新',result['structuredContent']['message'])
            moved=result['structuredContent']['row']
            self.assertTrue(moved['sidebarPending'])
            self.assertEqual((moved['lane'],moved['desktopLane'],moved['baseLane']),(done,doing,doing))
            self.assertTrue(self.move(h,doing,token=old['moveToken'])['isError'])
            self.assertEqual(len(self.writes),1)
            # Desktop catches up, then the card is returned to its inherited group.
            keys=self.config['sidebar']['sections'][1]['itemKeys']
            keys.append('codex:thread:local:'+uid(i))
            self.assertFalse(self.row(h)['sidebarPending'])
            restored=self.move(h,doing)['structuredContent']['row']
            self.assertEqual(self.writes[-1],(h,dict(threadId=uid(i),sectionId=None)))
            self.assertEqual(restored['lane'],doing)
            self.assertFalse(restored['explicit'])
            self.assertTrue(restored['sidebarPending'])
            keys.clear()
            self.assertFalse(self.row(h)['sidebarPending'])
            self.assertEqual(before,self.raw)
    def test_conflicts_rejected_without_write(self):
        h='big15'
        for dest in ['inbox',uid(999),'bad']:
            self.assertTrue(self.move(h,dest)['isError'])
        for kw in [dict(id=uid(1)),dict(token='0'*24),dict(token=''),dict(extra='bad')]:
            self.assertTrue(self.move(h,done,**kw)['isError'])
        self.raw[h]['section']=live.PIN
        self.assertTrue(self.move(h,done)['isError'])
        self.raw[h]['section']=None
        self.raw[h]['pid']='other'
        self.assertTrue(self.move(h,done)['isError'])
        self.raw[h]['pid']='P'
        self.renamed=True
        self.assertTrue(self.move(h,done)['isError'])
        self.renamed=False
        self.record=False
        self.assertTrue(self.move(h,done)['isError'])
        self.record=True
        self.engine.states[h]='offline'
        self.assertTrue(self.move(h,done)['isError'])
        self.engine.states[h]='live'
        self.engine.clients[h].account=lambda:'changed'
        self.assertTrue(self.move(h,done)['isError'])
        self.assertFalse(self.writes)
    def test_timeout_never_replays(self):
        self.timeout=True
        self.assertIn('不会重复提交',self.move('本机',done)['structuredContent']['message'])
        self.assertEqual(len(self.writes),1)
        self.assertEqual(self.row('本机')['lane'],doing)
    def test_native_change_and_pin(self):
        h='big15'
        self.assertEqual(self.move(h,'pinned')['structuredContent']['row']['lane'],'pinned')
        self.engine.caches[h]['rows'][0]['section']=uid(22)
        self.assertEqual(self.row(h)['lane'],done)
        self.engine.caches[h]['rows'][0]['section']=None
        self.assertEqual(self.row(h)['lane'],doing)
        self.assertEqual(len(self.writes),1)
if __name__=='__main__':unittest.main()
