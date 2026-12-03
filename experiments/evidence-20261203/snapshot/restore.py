"""Restore the reviewed source subset into a NEW directory. Does not start a service."""
import argparse, hashlib, json, os, subprocess, tempfile
from pathlib import Path, PureWindowsPath
def restore(repo,dest):
    here=Path(__file__).resolve().parent
    spec=json.loads((here/'sources.json').read_text(encoding='utf8'))
    patch=(here/'candidate.patch').read_bytes()
    if hashlib.sha256(patch).hexdigest()!=spec['patch_sha256']:
        raise ValueError('Patch digest mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'index'))
        def git(*args, data=None):
            return subprocess.run(['git','-C',str(repo),'-c','core.sparseCheckout=false','-c','index.sparse=false',*args],env=env,input=data,stdout=subprocess.PIPE,check=True).stdout
        git('read-tree',spec['base'])
        git('apply','--cached','--whitespace=nowarn','-',data=patch)
        content={}
        for name,expected in spec['files'].items():
            path=PureWindowsPath(name)
            if path.anchor or '..' in path.parts or ':' in name or '\\' in name:
                raise ValueError(name)
            b=git('show',':'+name.removeprefix('candidate_src/'))
            cr=spec['crlf'].get(name,[])
            if cr=='all': b=b.replace(b'\n',b'\r\n')
            elif cr:
                lines=b.split(b'\n')
                for i in cr: lines[i]+=b'\r'
                b=b'\n'.join(lines)
            if hashlib.sha256(b).hexdigest()!=expected:
                raise ValueError('Source mismatch '+name)
            content[name]=b
        dest.mkdir(parents=True,exist_ok=False)
        for name,b in content.items():
            f=dest/name
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('xb') as fp: fp.write(b)
            if hashlib.sha256(f.read_bytes()).hexdigest()!=spec['files'][name]:
                raise ValueError(name)
        print('Source files restored and verified:',len(content))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository',type=Path)
    parser.add_argument('new_directory',type=Path)
    args=parser.parse_args()
    restore(args.repository,args.new_directory)
