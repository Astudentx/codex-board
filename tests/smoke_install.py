"""Install from scratch with the official CLI and an empty disposable profile. No login."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def ask(process, req_id, method, params):
    line=json.dumps(dict(jsonrpc='2.0',id=req_id,method=method,params=params))+'\n'
    process.stdin.write(line.encode())
    process.stdin.flush()
    while True:
        line=process.stdout.readline()
        if not line:
            raise EOFError(method)
        result=json.loads(line)
        if result.get('id')==req_id:
            if 'error' in result:
                raise ValueError(str(result['error'])[:200])
            return result['result']


def smoke():
    with tempfile.TemporaryDirectory(prefix='codex-board test ') as folder:
        home=Path(folder)/'示例 空间'
        home.mkdir()
        os.environ['CODEX_HOME']=str(home)
        if os.name=='nt':
            os.environ['LOCALAPPDATA']=str(home/'apps')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        import install
        rt=install.rt
        assert home.resolve() in rt.DATA.resolve().parents
        print('CLI',subprocess.check_output([rt.native_executable('codex'),'--version'],text=True).strip())
        target=install.install_plugin()
        assert target.is_dir()
        assert home.resolve() in target.resolve().parents
        assert install.install_plugin()==target
        server=json.loads((target/'.mcp.json').read_text(encoding='utf8'))['mcpServers']['codex-board']
        with subprocess.Popen([server['command'],*server['args']],cwd=target,
                              env={**os.environ,**server['env']},stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            try:
                info=ask(p,1,'initialize',{})
                assert info['serverInfo']['version']==rt.VERSION
                tools=ask(p,2,'tools/list',{})['tools']
                assert len(tools)==4
                assert tools[-1]['_meta']['ui']['visibility']==['app']
                uri=tools[0]['_meta']['ui']['resourceUri']
                assert uri.endswith('tasks-v5.html')
                ui=ask(p,3,'resources/read',dict(uri=uri))['contents'][0]
                assert '侧栏待刷新' in ui['text'] and 'ui/message' not in ui['text']
                result=ask(p,4,'tools/call',{'name':'task_board','arguments':{}})
                assert '安装脚本' in result['_meta']['boardError']
                print('MCP startup, unconfigured profile and UI OK',uri)
            finally:
                p.stdin.close()
                p.wait(timeout=6)
        assert not (rt.PRIVATE/'sources.json').exists()
        print('Isolated install and reinstall passed',sys.platform,rt.VERSION)


if __name__=='__main__':
    smoke()
