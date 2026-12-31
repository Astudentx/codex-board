"""OS-specific operations for the desktop board. No shell command strings from cards."""
import hashlib
import ntpath
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile

WINDOWS = os.name == 'nt'
VERSION = '0.5.0'
CODEX_HOME = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex').expanduser().resolve()
STATE = CODEX_HOME / '.codex-global-state.sqlite'


def data_directory():
    if WINDOWS:
        # LocalAppData is private to this Windows profile and doesn't roam between PCs.
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData'/'Local')
        key = hashlib.sha256(os.path.normcase(str(CODEX_HOME)).encode()).hexdigest()[:16]
        return base/'CodexBoard'/key
    return CODEX_HOME/'codex-board'


DATA = data_directory()
PRIVATE = DATA/'state'


def ensure_private(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if directory.is_symlink() or not directory.is_dir() or getattr(info,'st_file_attributes',0) & 0x400:
        raise PermissionError('Unsafe board directory')
    if not WINDOWS and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise PermissionError('Board directory must belong to the current user and have mode 700')


def atomic_write(path, text):
    ensure_private(path.parent)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                     dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
        try:
            temp.write(text)
        except Exception:
            temp.close()
            name.unlink(missing_ok=True)
            raise
    try:
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def native_executable(name):
    """Resolve a binary without using a shell or interpolating config into commands."""
    forced = os.environ.get('CODEX_BOARD_'+('CLI' if name=='codex' else 'SSH'))
    if forced:
        path = Path(forced)
        if not path.is_absolute() or not path.is_file() or (WINDOWS and path.suffix.lower()!='.exe'):
            raise FileNotFoundError('Invalid executable for '+name)
        return str(path)
    candidates = []
    if WINDOWS:
        # Exclude the working directory from executable lookup, including on Python 3.9.
        if name=='ssh':
            candidates.append(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'OpenSSH'/'ssh.exe')
        paths=[Path(s.strip('"')) for s in os.get_exec_path() if s and Path(s.strip('"')).is_absolute()]
        if name=='codex':
            paths.append(Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData'/'Local'))/'Microsoft'/'WindowsApps')
        for d in paths:
            candidates.append(d/(name+'.exe'))
            if name=='codex' and (d/'codex.cmd').is_file():
                # npm shim: use the bundled binary directly, avoiding cmd.exe quoting.
                npm=d/'node_modules'/'@openai'/'codex'
                for arch,triple in [('arm64','aarch64'),('x64','x86_64')]:
                    for root in (npm/'node_modules'/'@openai'/('codex-win32-'+arch),
                                 npm.parent/('codex-win32-'+arch),npm):
                        for subdir in ('bin','codex'):
                            candidates.append(root/'vendor'/(triple+'-pc-windows-msvc')/subdir/'codex.exe')
        if name=='codex':
            candidates.append(CODEX_HOME/'bin'/'codex.exe')
    else:
        candidates.extend(Path(d)/name for d in ('/usr/local/bin','/opt/homebrew/bin','/usr/bin'))
        if name=='codex':
            for app in ('ChatGPT','Codex'):
                base=Path('/Applications')/(app+'.app')/'Contents'/'Resources'
                candidates.extend([base/'codex-cli/CodexCLI.app/Contents/MacOS/codex',base/'codex'])
        via_path=shutil.which(name)
        if via_path and Path(via_path).is_absolute():
            candidates.append(Path(via_path))
    for path in candidates:
        if path.is_file() and (WINDOWS or os.access(path,os.X_OK)):
            return str(path)
    raise FileNotFoundError(name+' not found')


def command(host):
    if host=='本机':
        return [native_executable('codex'),'app-server','--listen','stdio://']
    if host!='big15':
        raise ValueError('Unknown host')
    return [native_executable('ssh'),'-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
            '-o','ConnectTimeout=5','-o','ClearAllForwardings=yes','-o','ForwardAgent=no',
            '-o','ServerAliveInterval=6','-o','ServerAliveCountMax=1','-o','Compression=yes',
            'big15','exec "$HOME/.local/bin/codex" app-server --listen stdio://']


def path_key(host, value):
    # Only local paths use Windows case folding. SSH project paths stay case sensitive.
    if host=='本机' and (WINDOWS or re.match(r'^(?:[A-Za-z]:[\\/]|\\\\)',value)):
        name=ntpath.normcase(ntpath.normpath(value))
        if name.startswith('\\\\?\\unc\\'):
            return '\\\\'+name[8:]
        return name.removeprefix('\\\\?\\')
    return value


def basename(host, value):
    kind=PureWindowsPath if host=='本机' and (WINDOWS or '\\' in value) else PurePosixPath
    return kind(value).name


def launch_thread(url):
    if WINDOWS:
        os.startfile(url)
    elif sys.platform=='darwin':
        subprocess.run(['/usr/bin/open',url],check=True,timeout=5,stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    else:
        raise OSError('Unsupported desktop')


def utf8_stdio():
    for stream in (sys.stdin,sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):
            stream.reconfigure(encoding='utf-8',errors='strict',newline='\n')
