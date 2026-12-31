"""All checks use synthetic threads. No live queries or modifications to user data."""
import sys,unittest,copy
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins'/'codex-board'))
import live
import app

tid='10000000-0000-0000-0000-000000000001'
gid='20000000-0000-0000-0000-000000000002'
row=dict(id=tid,title='demo',at=1,state='unknown',unread=False,cwd='/a',pid=None,section=None)
def config():
    return {'sidebar':{'sections':[{'id':gid,'name':'Doing','itemKeys':['codex:project:a']}],
        'sectionOrder':['custom:'+gid]},'local-projects':{},
        'remote-projects':[dict(id='a',hostId=live.HOST,remotePath='/a',label='A')],
        'thread-project-assignments':{}}
class SyncTest(unittest.TestCase):
    def test_only_open_visible_threads_on_registered_host(self):
        with patch.object(app,'engine') as board,patch.object(app,'launch_thread') as run:
            board.get.return_value={'rows':[dict(host='big15',id=tid),dict(host='本机',id=gid)]}
            for args in ({},{'host':'big15','id':'https://bad.test'},{'host':'本机','id':tid},
                         {'host':'other','id':gid},{'host':'big15','id':tid,'url':'abc'}):
                self.assertTrue(app.open_thread(args)['isError'])
            run.assert_not_called()
            for host,k,query in [('big15',tid,'?hostId=remote-ssh-discovered%3Abig15'),('本机',gid,'')]:
                r=app.dispatch({'method':'tools/call','params':{'name':'open_board_thread','arguments':{'host':host,'id':k}}})
                self.assertFalse(r['isError'])
                run.assert_called_with('codex://threads/'+k+query)
            self.assertEqual(app.OPEN_TOOL['_meta']['ui']['visibility'],['app'])
    def test_group_and_correction(self):
        cfg=config()
        side=live.Sidebar(cfg)
        self.assertEqual(side.row('big15',row,{})['lane'],gid)
        correction={tid:dict(native=None,fingerprint=side.fingerprint('big15',row))}
        self.assertEqual(side.row('big15',row,correction)['lane'],'inbox')
        cfg['thread-project-assignments'][tid]={'projectId':'a','hostId':live.HOST}
        self.assertEqual(live.Sidebar(cfg).row('big15',row,correction)['lane'],gid)
        cfg['sidebar']['sections'][0]['name']='Renamed'
        self.assertEqual(live.Sidebar(cfg).lanes[0]['name'],'Renamed')
        cfg['sidebar']['sections']=[]
        self.assertEqual(live.Sidebar(cfg).row('big15',row,{})['lane'],'inbox')
    def test_primary_root_and_expiring_corrections(self):
        cfg=config()
        cfg['local-projects']={'parent':dict(id='parent',rootPaths=['/p','/a']),
                               'own':dict(id='own',rootPaths=['/a'])}
        side=live.Sidebar(cfg)
        self.assertEqual(side.project('本机',row),'own')
        prior={tid:dict(native=None,fingerprint=side.fingerprint('本机',row))}
        cfg['local-projects']['parent']['rootPaths']=['/p']
        updated=live.Sidebar(cfg)
        self.assertNotEqual(side.fingerprint('本机',row),updated.fingerprint('本机',row))
        self.assertEqual(updated.row('本机',row,prior)['project'],'a')
        cfg['local-projects']['second']=dict(id='second',rootPaths=['/a'])
        self.assertIsNone(live.Sidebar(cfg).project('本机',row))
    def test_network_failure(self):
        binding={'accounts':{h:'A' for h in live.NAMES},'exceptions':{}}
        original={'account':'A','time':20,'rows':[row]}
        def read(name):
            if name=='sources.json':return binding
            return copy.deepcopy(original)
        with patch.object(live,'read_file',side_effect=read),patch.object(live,'write_file') as write:
            engine=live.Live()
            h='big15'
            with patch.object(engine.clients[h],'fetch',side_effect=TimeoutError):
                engine.fetch(h)
            self.assertEqual(engine.states[h],'offline')
            self.assertEqual(engine.caches[h],original)
            write.assert_not_called()
            with patch.object(engine.clients[h],'fetch',return_value=('test',[])):
                engine.fetch(h)
            self.assertEqual(engine.caches[h]['rows'],[])
            self.assertEqual(engine.states[h],'live')
            with patch.object(engine.clients[h],'fetch',side_effect=live.AccountChanged):
                engine.fetch(h)
            self.assertNotIn(h,engine.caches)
            self.assertEqual(engine.states[h],'changed')
            engine.close()
if __name__=='__main__':unittest.main()
