"""Use native OS pipes and synthetic SQLite settings. No user data or network."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import install
import app
import live
import runtime as rt

FAKE=r"""
import sys,json,time
host=sys.argv[1]
tid='00000000-0000-0000-0000-00000000000'+host
target='00000000-0000-0000-0000-00000000001'+host
assignment=None
def emit(msg):
    sys.stdout.buffer.write((json.dumps(msg,ensure_ascii=False)+'\n').encode())
    sys.stdout.buffer.flush()
for line in sys.stdin.buffer:
    req=json.loads(line)
    if 'id' not in req:continue
    name=req['method']
    a=req['params']
    if name=='initialize':
        emit(dict(method='notice'))
        result={}
    elif name=='accountSession/list':
        result=dict(sessions=[dict(isActive=True,selectedWorkspaceAccountId='test'+host)])
    elif name=='thread/list':
        if not a['currentAccountOnly'] or a['archived']:sys.exit(2)
        result=dict(data=[dict(id=tid,name='合成测试对话',updatedAt=10,status=dict(type='idle'),
                    cwd='C:/WORK/资料' if host=='1' else '/home/Test',projectId=None,
                    section=dict(id=assignment) if assignment else None)])
    elif name=='threadSection/list':
        result=dict(data=[dict(id=target,name='Done')])
    elif name=='thread/section/move':
        assert a['threadId']==tid and a['sectionId'] in (None,target)
        assignment=a['sectionId']
        result={}
    elif name=='hang':
        time.sleep(4)
        result={}
    else:sys.exit(3)
    emit(dict(id=req['id'],result=result))
"""


def fake_command(host):
    return [sys.executable,'-I','-B','-c',FAKE,'1' if host=='本机' else '2']


class PortableTests(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(rt.path_key('本机',r'\\?\C:\Work\资料'),rt.path_key('本机','c:/WORK/资料/'))
        self.assertEqual(rt.path_key('本机',r'\\?\UNC\Server\Share\Root'),
                         rt.path_key('本机',r'\\server\share\root'))
        self.assertEqual(rt.basename('本机',r'C:\M projects\中文'),'中文')
        self.assertNotEqual(rt.path_key('big15','/A'),rt.path_key('big15','/a'))
        self.assertEqual(rt.basename('big15','/work/子目录'),'子目录')

    def test_windows_npm_binary_and_uri(self):
        with tempfile.TemporaryDirectory() as d,patch.object(rt,'WINDOWS',True):
            target=Path(d)/'node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe'
            target.parent.mkdir(parents=True)
            target.touch()
            (Path(d)/'codex.cmd').touch()
            with patch.dict(os.environ,{'PATH':d,'CODEX_BOARD_CLI':''}):
                self.assertEqual(rt.command('本机')[0],str(target))
            with patch.object(os,'startfile',create=True) as opened:
                rt.launch_thread('codex://threads/example?hostId=remote-ssh-discovered%3Abig15')
                opened.assert_called_once_with('codex://threads/example?hostId=remote-ssh-discovered%3Abig15')

    def test_macos_launcher(self):
        with patch.object(rt,'WINDOWS',False),patch.object(sys,'platform','darwin'),patch.object(rt.subprocess,'run') as launched:
            rt.launch_thread('codex://threads/example')
            self.assertEqual(launched.call_args.args[0],['/usr/bin/open','codex://threads/example'])

    def test_timeout_isolated_per_process(self):
        with patch.object(live,'command',side_effect=fake_command):
            c=live.Connection('本机')
            try:
                c.start()
                c.deadline=time.monotonic()+.15
                with self.assertRaises(TimeoutError):c.ask('hang',{})
                c.close()
                c.start()
                self.assertEqual(c.account(),'test1')
            finally:c.close()

    def test_both_hosts_using_real_pipes(self):
        with tempfile.TemporaryDirectory(prefix='Board 测试 ') as root:
            private=Path(root)/'cache'
            state=Path(root)/'desktop.sqlite'
            done='10000000-0000-0000-0000-000000000000'
            doing='20000000-0000-0000-0000-000000000000'
            targets={h:'00000000-0000-0000-0000-00000000001'+str(i)
                     for i,h in enumerate(('local',live.HOST),1)}
            config={'sidebar-custom-sections-v3':{'test1':{
                'appServerMigratedHostIds':['local',live.HOST],
                'sections':[dict(id=doing,name='Doing',itemKeys=['codex:project:p','codex:project:r']),
                            dict(id=done,name='Done',hostSectionIds=targets,itemKeys=[])]}},
                    'local-projects':{'p':dict(id='p',rootPaths=[r'c:\work\资料'])},
                    'remote-projects':[dict(id='r',remotePath='/home/Test',hostId=live.HOST)]}
            db=sqlite3.connect(state)
            db.execute('CREATE TABLE settings(scope TEXT,key TEXT,value TEXT)')
            db.executemany("INSERT INTO settings VALUES('global',?,?)",
                           [(k,json.dumps(v)) for k,v in config.items()])
            db.commit()
            db.close()
            before=state.read_bytes()
            with patch.object(live,'STATE',state),patch.object(rt,'STATE',state),patch.object(live,'PRIVATE',private),\
                    patch.object(install,'previous',return_value=None),patch.object(live,'command',side_effect=fake_command):
                binding=install.configure(require_remote=True)
                live.write_file('sources.json',binding)
                engine=live.Live()
                try:
                    data=engine.get()
                    engine.running['big15'].join(4)
                    data=engine.get()
                    self.assertEqual(len(data['rows']),2)
                    for row in data['rows']:
                        self.assertEqual(row['lane'],doing)
                        self.assertEqual(row['title'],'合成测试对话')
                        self.assertIn(row['project'],('资料','Test'))
                        h=row['host']
                        def moved(destination,token):
                            response=app.move_thread(dict(host=h,id=row['id'],destination=destination,token=token))
                            return response['structuredContent']['row']
                        with patch.object(app,'engine',engine):
                            changed=moved(done,row['moveToken'])
                            self.assertTrue(changed['sidebarPending'])
                            self.assertEqual(changed['lane'],done)
                            reset=moved(doing,changed['moveToken'])
                            self.assertEqual(reset['lane'],doing)
                            self.assertFalse(reset['sidebarPending'])
                finally:engine.close()
                self.assertEqual(state.read_bytes(),before)
                local=install.configure(local_only=True)
                live.write_file('sources.json',local)
                engine=live.Live()
                try:
                    data=engine.get()
                    self.assertEqual(len(data['rows']),1)
                    self.assertEqual(data['sync']['big15']['status'],'unbound')
                    self.assertNotIn('big15',engine.running)
                finally:engine.close()
                self.assertEqual(live.read_file('sources.json'),local)
                if os.name!='nt':self.assertEqual(private.stat().st_mode & 0o077,0)


if __name__=='__main__':
    unittest.main()
