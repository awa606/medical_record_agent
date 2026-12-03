from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parent
def verify():
    rows=json.loads((root/'SHA256.json').read_text('utf-8'))
    for name,expected in rows.items():
        p=(root/name).resolve()
        if not p.is_relative_to(root) or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:
            raise ValueError('Digest mismatch: '+name)
    print('Verified',len(rows),'listed files. This verifies bytes only.')
if __name__=='__main__':verify()
