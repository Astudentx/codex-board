"""Install this local marketplace, preserving an existing account binding on upgrades."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
PLUGIN=ROOT/'plugins'/'codex-board'
sys.path.insert(0,str(PLUGIN))
import live
import runtime as rt

MARKET='codex-board-local'
PLUGIN_ID='codex-board@'+MARKET
FILES=('.codex-plugin/plugin.json','.mcp.json','app.py','runtime.py','bind.py','live.py',
       'skills/codex-board/SKILL.md','skills/codex-board/assets/board.html',
       'skills/codex-board/assets/board.js','skills/codex-board/assets/bridge.js',
       'skills/codex-board/assets/style.css','skills/codex-board/scripts/build.py',
       'skills/codex-board/scripts/collect.js')


def cli(*args):
    proc=subprocess.run([rt.native_executable('codex'),'plugin',*args,'--json'],
                        capture_output=True,encoding='utf-8',timeout=60)
    if proc.returncode:
        raise RuntimeError('Codex 插件命令未成功。请检查 CLI 版本及插件权限。 '+proc.stderr.strip()[-300:])
    return json.loads(proc.stdout)


def stage_marketplace(destination):
    """Only stage executable resources. Never include chats, tests or configuration backups."""
    rt.ensure_private(destination)
    manifest=Path('.agents/plugins/marketplace.json')
    rt.atomic_write(destination/manifest,(ROOT/manifest).read_text(encoding='utf8'))
    target=destination/'plugins'/'codex-board'
    rt.ensure_private(target)
    rt.ensure_private(target/'skills'/'codex-board')
    for name in FILES:
        text=(PLUGIN/name).read_text(encoding='utf8')
        if name=='.mcp.json':
            config=json.loads(text)
            server=config['mcpServers']['codex-board']
            server['command']=str(Path(sys.executable).absolute())
            server['env']={'CODEX_BOARD_CLI':rt.native_executable('codex')}
            if os.environ.get('CODEX_BOARD_SSH'):
                server['env']['CODEX_BOARD_SSH']=rt.native_executable('ssh')
            text=json.dumps(config,ensure_ascii=False,indent=2)+'\n'
        rt.atomic_write(target/name,text)
    return target


def install_plugin():
    sources=cli('marketplace','list')['marketplaces']
    existing=next((s for s in sources if s['name']==MARKET),None)
    staged=rt.DATA/'marketplace'
    source=Path(existing['root']).resolve() if existing else None
    if source==ROOT and not rt.WINDOWS:
        # Keep the original Mac development checkout linked to its marketplace.
        folder=ROOT
    elif source is None or source==staged.resolve():
        stage_marketplace(staged)
        folder=staged
    else:
        raise RuntimeError('同名插件来源指向其他目录，已保留原设置。请在原目录更新。')
    if not existing:
        cli('marketplace','add',str(folder))
    result=cli('add',PLUGIN_ID)
    if result.get('version')!=rt.VERSION:
        raise RuntimeError('安装版本不匹配，请核对本地插件来源。')
    installed=cli('list','--marketplace',MARKET)['installed']
    if not any(p.get('pluginId')==PLUGIN_ID and p.get('version')==rt.VERSION
               and p.get('enabled') for p in installed):
        raise RuntimeError('请在插件页检查「Codex 任务看板」是否已启用。')
    return Path(result['installedPath'])


def has_alias():
    try:
        lines=(Path.home()/'.ssh/config').read_text(encoding='utf-8-sig',errors='replace').splitlines()
    except OSError:
        return False
    for line in lines:
        words=line.split('#',1)[0].replace('=',' ').split()
        if words and words[0].lower()=='host' and 'big15' in words[1:]:
            return True
    return False


def previous():
    new=rt.PRIVATE/'sources.json'
    if new.exists():
        return live.read_file('sources.json')
    # Accept legacy calibration only for the existing development checkout, never from a downloaded ZIP.
    legacy=ROOT/'.live/sources.json'
    if (not rt.WINDOWS and ROOT==Path.home()/'Desktop/Codex/Codex任务看板'
            and rt.CODEX_HOME==(Path.home()/'.codex').resolve() and legacy.is_file()
            and not legacy.is_symlink() and not legacy.parent.is_symlink()
            and legacy.stat().st_mode & 0o077==0):
        return json.loads(legacy.read_text(encoding='utf8'))
    return None


def configure(require_remote=False,local_only=False):
    original=previous()
    binding=original or {'accounts':{},'exceptions':{},'additional':[]}
    known=binding['accounts']
    if not rt.STATE.is_file():
        raise RuntimeError('未找到 Codex 桌面端的侧栏数据库，请在这台电脑打开 Codex 并登录后重试。')
    remote=not local_only and (require_remote or 'big15' in known or has_alias())
    for h in (live.NAMES if remote else ('本机',)):
        client=live.Connection(h)
        try:
            client.start()
            account=client.account()
            current=live.digest(account)
            if h in known and current!=known[h]:
                raise live.AccountChanged()
            if h=='本机':
                sidebar=live.Sidebar(live.settings(account))
                if not sidebar.migrated:
                    print('尚未发现可写的侧栏分组。可先在 Codex 新建分组并手动移入一条对话。')
            known[h]=current
            print(h,' · 已核对账号')
        except live.AccountChanged:
            raise RuntimeError(h+' 的账号与原绑定不一致或尚未登录。没有更改绑定。') from None
        except (OSError,ValueError,EOFError) as exc:
            if h=='本机' or require_remote and h not in known:
                raise RuntimeError(h+' 连接失败 ('+type(exc).__name__+')，请检查 Codex CLI、登录状态或 SSH。') from None
            print('big15 暂不可用。'+('保留原绑定，打开看板后自动重连。' if h in known else '先启用本机，可稍后使用 --big15 重试。'))
        finally:
            client.close()
    if local_only:
        if 'big15' in known:
            raise RuntimeError('已有 big15 绑定，已保留。升级时无需使用 --local-only。')
    return binding


def main():
    rt.utf8_stdio()
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--local-only',action='store_true',help='新安装时仅绑定本机')
    mode.add_argument('--big15',action='store_true',help='明确使用 SSH 别名 big15，支持 Include 中定义的主机')
    parser.add_argument('--check',action='store_true',help='检查环境、账号和侧栏，不安装')
    args=parser.parse_args()
    if sys.version_info<(3,9):
        raise RuntimeError('需要 Python 3.9 或更新版本。')
    if sys.platform not in ('win32','darwin'):
        raise RuntimeError('本安装程序适用于原生 Windows 或 macOS。')
    print('Codex 任务看板 v'+rt.VERSION,'·',sys.platform)
    rt.native_executable('codex')
    binding=configure(args.big15,args.local_only)
    if args.check:
        print('检查完成，未安装。')
        return
    rt.ensure_private(rt.DATA)
    install_plugin()
    if not (rt.PRIVATE/'sources.json').exists() or live.read_file('sources.json')!=binding:
        live.write_file('sources.json',binding)
    print('已安装并启用 v'+rt.VERSION)
    print('可在 Codex 打开「任务看板」。旧窗口如未更新，请在空闲时重新打开桌面端。')


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,live.sqlite3.Error) as exc:
        print('安装检查未通过。',exc,file=sys.stderr)
        sys.exit(1)
