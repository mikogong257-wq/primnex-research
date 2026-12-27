from pathlib import Path
from hashlib import sha256
folder=Path(__file__).resolve().parent
n=0
for item in (folder/'SHA256SUMS').read_text('utf8').splitlines():
    digest,file=item.split('  ',1)
    if file!=Path(file).name or sha256((folder/file).read_bytes()).hexdigest()!=digest:
        raise SystemExit("Check failed: "+file)
    n+=1
print(n,'files match the manifest')
