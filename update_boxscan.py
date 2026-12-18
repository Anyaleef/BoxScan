"""Optional one-way startup updates for an extracted Windows installation."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REPO = "Anyaleef/BoxScan"
# The previous updater requires these files on GitHub. Retire only known copies.
LEGACY={
    'Telegram-Clipboard.cmd': (
        '5f9f60a43f449d427bb9d1a47fc97d1cee9a41bb7eb11f0b20ea95626b9e7be5',
        'cb769ef3752fe868199993b6904a30965e2e4ba38545a549c96582a4da93de9e',
    ),
    'Start.cmd': (
        '2cc373c0154999481680a7b54764b227eb626d84acd605d963a12f84692a6c6c',
        'cb231b6499bd7d6c110a7b9fe04f525e299bee751689ed2778789640809f25cb',
    ),
    'Connect-Google.cmd': (
        '92631e79cffe83500374c25470bcfb88ec5c82e5f99dec121eed16d4280173c3',
        'dcc8c785424477438684cb9d2e656e4304fa61476116c81cb6f8f84577280e06',
    ),
    'Telegram.cmd': (
        '248c588a866c2611ded7d10042a45c435ee935aa4b3cdb3d1962eed6315659b5',
        '432c15161ed997ce0b4d9fa411d29df01a0e3738bf78b86a89b693020137276a',
    ),
}
FILES = set("bot.py catalog.py cloud.py localocr.py normalize.py picker.py reconcile.py scan.py vision.py update_boxscan.py README.md Start-BoxScan.cmd requirements.txt".split())
BASE = {'.gitattributes': 'f80a265ad02e0479291b641abf2ba24d67ea42e3352bd8b23b374327e61e507e', '.gitignore': '0daf043d31dd0d20bcd88e051062533d7e673b8845d001d97e765a8662d989d0', 'Connect-Google.cmd': 'dcc8c785424477438684cb9d2e656e4304fa61476116c81cb6f8f84577280e06', 'README.md': 'f59476f13b4958eacd00df376a21804dc5ae1c024c16e1c1ad45c3d4282811d8', 'Start.cmd': 'cb231b6499bd7d6c110a7b9fe04f525e299bee751689ed2778789640809f25cb', 'Telegram-Clipboard.cmd': 'cb769ef3752fe868199993b6904a30965e2e4ba38545a549c96582a4da93de9e', 'Telegram.cmd': '432c15161ed997ce0b4d9fa411d29df01a0e3738bf78b86a89b693020137276a', 'bot.py': 'e26c1575256b67f93be6be7d0e2010529bdf07160e9e4bb83b39d919e15a1eba', 'catalog.py': '30378f5b410621b292ac1f46f2182b5c5d5fd47cb1cee4fdb193c653f8a7fb68', 'cloud.py': 'df87e063abad3e701bfb12941bcf5a3788cd8f3e4caadd10328ae8798a69523a', 'localocr.py': '610907b50b11928e40c8ab4912de8be212213cb8b428228c99a23ffbc8c9d192', 'normalize.py': 'a084331b64398a653bd099b61f5aeed73440967482f30f74ef19ded86d932419', 'picker.py': '0e4d027976d6a2879d78b623b64ac1ef7c71a9b4cf617c06d3ca4ea64281b8b8', 'reconcile.py': '953dfa17cd67cfbda91e4314ebfa315e7bcc8c65ba861ce6e95035d7a4ad7685', 'requirements.txt': 'd03878d12faf2cba9eeba5ee2b7d94558a1acb6d3f186a14063fd441fcbad8fc', 'scan.py': 'aceb5c49ef4b0a1746a3062a2c6b0d94834c1e73cf8561ca12ae4caec0ffb0f5', 'test_cloud.py': '98cc309834c7953513c1b679b377865a108f6b7e8295d32559d49d902b2f3fb4', 'vision.py': '97e733d71b276bc4fe59a5a7d1ffe9d1b2ebf6d52899e84867d211bfd4d8abe5'}

def digest(data):
    data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()

def fetch(url):
    with urlopen(Request(url, headers={"User-Agent":"BoxScan-Updater"}),timeout=8) as r:
        data = r.read(512001)
        if len(data)>512000: raise ValueError("Unexpected file size")
        return data

def blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data,usedforsecurity=False).hexdigest()

def retire(root):
    if (root/'.git').exists():return
    for name,expected in LEGACY.items():
        src=root/name
        dest=root/'.private'/'legacy-launchers'/(name+'.txt')
        try:
            if src.is_file() and not src.is_symlink() and digest(src.read_bytes()) in expected:
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists():
                    if dest.is_symlink() or digest(dest.read_bytes())!=digest(src.read_bytes()):continue
                    src.unlink()
                else:src.rename(dest)
        except OSError:
            print("Old launcher left in place:",name)

def update(root, get):
    if (root/'.git').exists():
        print("Git checkout detected. Use git pull --ff-only to update.")
        return
    state=root/'.boxscan-version.json'
    old=json.loads(state.read_text())['hashes'] if state.exists() else BASE
    tree=json.loads(get(f'https://api.github.com/repos/{REPO}/git/trees/main'))
    if tree.get('truncated'):raise ValueError("Incomplete tree")
    files={x['path']:x['sha'] for x in tree['tree'] if x['type']=='blob' and x['mode'] in ('100644','100755')}
    if not FILES.issubset(files) or any(n.endswith(('.py','.cmd')) and n not in FILES and n not in LEGACY and not n.startswith('test_') for n in files):
        print("Project layout changed. Install the new release manually.")
        return
    changes={}
    known={}
    for name in sorted(FILES):
        path=root/name
        if path.is_symlink():raise ValueError('Unexpected link')
        local=path.read_bytes() if path.exists() else None
        if local is not None and files[name] in (blob(local),blob(local.replace(b'\r\n',b'\n'))):
            known[name]=digest(local)
            continue
        if local is not None and digest(local)!=old.get(name):
            if name=='README.md':
                # Preserve local docs without trusting their hash as a release file.
                if name in old:known[name]=old[name]
                print("Local README preserved. Checking application files.")
                continue
            print("Local edit preserved. Update skipped:",name)
            return
        data=get(f'https://raw.githubusercontent.com/{REPO}/main/{name}')
        if blob(data)!=files[name]:raise ValueError('Version changed during download')
        if name.endswith('.py'):compile(data,name,'exec')
        if name=='requirements.txt':
            print('Dependencies changed. Install the new release manually.')
            return
        known[name]=digest(data)
        if name.endswith('.cmd'):data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        changes[path]=data
    if not changes and state.exists() and old==known:
        print("BoxScan is up to date.")
        return
    changes[state]=json.dumps({'hashes':known}).encode()
    with tempfile.TemporaryDirectory(dir=root) as temp:
        temp=Path(temp)
        previous={}
        for path,data in changes.items():
            (temp/path.name).write_bytes(data)
            previous[path]=path.read_bytes() if path.exists() else None
        done=[]
        try:
            for path in changes:
                os.replace(temp/path.name,path)
                done.append(path)
        except OSError:
            for path in reversed(done):
                try:
                    if previous[path] is None:path.unlink()
                    else:path.write_bytes(previous[path])
                except OSError:raise SystemExit("Incomplete update. Restore from GitHub before restarting.")
            raise
    print("BoxScan updated." if len(changes)>1 else "BoxScan is up to date.")

if __name__=='__main__':
    retire(ROOT)
    try:update(ROOT,fetch)
    except Exception as exc:print("Update skipped. Using local files.",type(exc).__name__)
