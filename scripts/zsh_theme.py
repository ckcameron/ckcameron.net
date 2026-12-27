"""Pinned upstream theme components for the networkless guest."""
import hashlib, json, tarfile, pathlib, stat
ROOT=pathlib.Path(__file__).resolve().parents[1]
CONFIG=ROOT/'scripts/zsh'
THEMES=json.loads((CONFIG/'themes.json').read_text())
def add_themes(fs, inputs):
    for name, info in THEMES.items():
        source=pathlib.Path(inputs[name])
        if hashlib.sha256(source.read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError('Theme hash mismatch '+name)
        base='opt/oh-my-zsh' if name=='ohmyzsh.tar.gz' else 'opt/oh-my-zsh/custom/themes/powerlevel10k'
        with tarfile.open(source,'r:gz') as tar:
            for item in tar:
                parts=pathlib.PurePosixPath(item.name).parts
                if len(parts)<2: continue
                rel='/'.join(parts[1:])
                if '..' in parts or parts[0]=='/':raise ValueError('Unsafe source path')
                # Keep actual runtime libraries, completions and theme. Do not
                # bundle unused third-party plugins or updater/install scripts.
                if name=='ohmyzsh.tar.gz':
                    keep=rel in ('oh-my-zsh.sh','LICENSE.txt','tools/check_for_upgrade.sh','tools/compaudit.zsh') or rel.startswith(('lib/','functions/','completions/'))
                else:
                    keep=rel in ('LICENSE','powerlevel10k.zsh-theme','powerlevel9k.zsh-theme') or rel.startswith(('internal/','config/'))
                if not keep:continue
                path=base+'/'+rel
                if item.isdir():fs.directory(path)
                elif item.isfile():fs.file(path,tar.extractfile(item).read(),item.mode&0o777)
                else:raise ValueError('Unexpected theme entry '+item.name)
    fs.directory('home/guest/.cache',uid=1000,gid=1000)
def existing_ramdisk(fs, data):
    """Read own exact verified newc image. Do not extract onto host."""
    import gzip
    b=gzip.decompress(data);i=0
    while i<len(b):
        header=b[i:i+110]
        if header[:6]!=b'070701':raise ValueError('bad guest cpio')
        f=[int(header[6+j*8:14+j*8],16) for j in range(13)];i+=110
        name=b[i:i+f[11]-1].decode();i=(i+f[11]+3)&~3
        if name=='TRAILER!!!':break
        fs.add(name,f[1],b[i:i+f[6]],uid=f[2],gid=f[3],major=f[9],minor=f[10])
        i=(i+f[6]+3)&~3
    return fs
