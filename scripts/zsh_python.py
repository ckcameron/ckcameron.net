"""Assemble pinned The Fuck and pure-Python dependencies without host installation."""
import hashlib,json,tarfile
from pathlib import Path,PurePosixPath
CONFIG=Path(__file__).resolve().parent/'zsh'
APPS=json.loads((CONFIG/'python-apps.json').read_text())
def add_python_apps(fs,files):
    base='usr/lib/python3.12/site-packages'
    for name,package in [('thefuck.tar.gz','thefuck'),('pyte-0.8.2.tar.gz','pyte'),('wcwidth-0.2.13.tar.gz','wcwidth')]:
        p=Path(files[name])
        if hashlib.sha256(p.read_bytes()).hexdigest()!=APPS[name]['sha256']:raise ValueError('Python app hash mismatch '+name)
        with tarfile.open(p,'r:gz') as source:
            for item in source:
                parts=PurePosixPath(item.name).parts
                if len(parts)<2:continue
                if '..' in parts or parts[0]=='/':raise ValueError('Invalid source path')
                path='/'.join(parts[1:])
                if path in {'LICENSE','LICENSE.md'} and item.isfile():
                    fs.file('usr/share/licenses/'+package+'/LICENSE',source.extractfile(item).read());continue
                if not path.startswith(package+'/'):continue
                if item.isdir():fs.directory(base+'/'+path)
                elif item.isfile():
                    content=source.extractfile(item).read()
                    if path=='thefuck/system/unix.py':
                        old=b'from distutils.spawn import find_executable'
                        if old not in content:raise ValueError('Unexpected The Fuck compatibility input')
                        content=content.replace(old,b'from shutil import which as find_executable')
                    fs.file(base+'/'+path,content,item.mode)
                else:raise ValueError('Unexpected Python source entry')
    fs.file(base+'/thefuck-3.32.dist-info/METADATA','Metadata-Version: 2.1\nName: thefuck\nVersion: 3.32\nLicense: MIT\n')
    fs.file('usr/bin/thefuck','#!/usr/bin/python3\nfrom thefuck.entrypoints.main import main\nmain()\n',0o755)
