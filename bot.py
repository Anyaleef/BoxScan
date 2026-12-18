"""Single-user Telegram client. Local drafts, explicit review and atomic approval."""
import threading
import json, time, os, secrets, shutil, uuid, io, re
from pathlib import Path
from urllib import request, error
from PIL import Image
from scan import scan
import cloud

ROOT=Path(__file__).resolve().parent/"Inventory"
TOKEN=""
STOP=threading.Event()
HELP="""BoxScan | One product at a time

Send all photos of one box in a single album. For full quality, send them as files.

Scan and review
/scan - Analyze the photos
/show - Review the draft

Edit a field
Send one or more /set commands, one per line.
/set color White - Set the color to white
To clear the SKU, send the following line alone.
/set sku -

Finish
/save - Save locally and sync if Google is connected
/sync - Sync all approved items to Drive and Sheets
/cloud - Check Google setup
/cancel - Discard the current draft
/excel - Export saved products to Excel
/stop - Shut down the bot on your PC"""
KEYS=('product_name','brand','manufacturer','model_number','part_number','sku','serial_number','color','made_in','manufacture_year','manufacture_date','warranty_text','specifications','contents')
def api(method,_wait=60,**kw):
    r=request.Request("https://api.telegram.org/bot"+TOKEN+"/"+method,json.dumps(kw).encode(),{"Content-Type":"application/json"})
    with request.urlopen(r,timeout=_wait) as f:
        reply=json.load(f)
    if not reply.get("ok"): raise RuntimeError("Telegram request failed")
    return reply["result"]
def tell(user,text):
    args=dict(chat_id=user,text=text[:3800],link_preview_options={'is_disabled':True})
    try:
        return api('sendMessage',**args)
    except error.HTTPError as exc:
        if exc.code!=429:raise
        delay=int(json.load(exc).get('parameters',{}).get('retry_after',2))
        if not 0<delay<=30:raise
        time.sleep(delay)
        return api('sendMessage',**args)
def write(path,obj):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    os.replace(temp,path)
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))
def summary(d):
    def display(v):
        value = " | ".join(map(str,v)) if isinstance(v,list) else str(v)
        return "\u2068"+value+"\u2069" if re.search(r"[\u0590-\u08ff]",value) else value
    rows=[("SKU" if k=="sku" else k.replace("_"," ").capitalize())+": "+display(d[k]) for k in KEYS if d.get(k)]
    for x in d.get("decoded_codes",[]):
        rows.append(str(x.get('role',x['format']))+": "+display(str(x['value'])[:180]))
    for x in d.get('printed_code_candidates',[]): rows.append("OCR only: "+display(x["value"]))
    if d.get('unclassified_codes'): rows.append("Check IDs: "+display(d["unclassified_codes"]))
    pending=[w for w in d.get('review',[]) if not any(
        w.startswith(('Check '+k+':','Verify '+k+':','Unverified '+k+':')) for k in d.get('manual_edits',{}))]
    if pending:
        rows.append("\nPlease check")
        rows.extend("- "+display(v) for v in pending)
    return ("Review your draft\n\n"+"\n".join(rows)+
            "\n\nEdit a field with /set color White\n/save - Approve and save\n/cancel - Discard this draft\n\nEditable fields\n"+", ".join(KEYS))
def photos(folder):
    return sorted(folder.glob('photo_*.*'))
def download(meta,folder,mid):
    if meta.get('file_size',0)>20000000: raise ValueError("20 MB")
    info=api('getFile',file_id=meta['file_id'])
    with request.urlopen("https://api.telegram.org/file/bot"+TOKEN+"/"+info["file_path"],timeout=60) as f:
        raw=f.read(20000001)
    if len(raw)>20000000: raise ValueError("20 MB")
    with Image.open(io.BytesIO(raw)) as image:
        ext={'JPEG':'jpg','PNG':'png','WEBP':'webp'}.get(image.format)
        if not ext or image.width*image.height>50000000: raise ValueError("Unsupported image")
        image.verify()
    out=folder/f'photo_{mid:012d}.{ext}'
    temp=folder/'download.tmp'
    temp.write_bytes(raw)
    os.replace(temp,out)
def watch_keyboard():
    import msvcrt
    while not STOP.wait(.15):
        if msvcrt.kbhit():
            key=msvcrt.getwch()
            if key in ('\x00','\xe0'):
                msvcrt.getwch()
            elif key.lower() in ('q','\x1b'):
                print("Stopping after the current operation...",flush=True)
                STOP.set()

def run_scan(uid,paths,path):
    total=len(paths)
    def bar(i):
        filled=round(10*i/total)
        return '▰'*filled+'▱'*(10-filled)+f'  {i}/{total}'
    try:
        msg=tell(uid,bar(0)+'\nScanning photo 1…')
    except Exception as exc:
        print('Progress message unavailable:',type(exc).__name__)
        msg=None
    mid=msg.get('message_id') if isinstance(msg,dict) else None
    def edit(text):
        if mid is None:return
        try:
            api('editMessageText',chat_id=uid,message_id=mid,text=text,_wait=6)
        except Exception as exc:
            print('Progress update skipped:',type(exc).__name__)
    def progress(i,n,status):
        label=f'Photo {i} scanned' if status=='done' else f'Photo {i}: {status}'
        next_step=f' · Scanning {i+1}…' if i<n else ' · Scan complete.'
        edit(bar(i)+'\n'+label+next_step)
        if STOP.is_set() and i<n: raise InterruptedError
    try:
        result=scan(paths,progress=progress)
        write(path,result)
    except InterruptedError:
        edit('Scan stopped. Photos kept. Restart and send /scan.')
        return False
    except Exception:
        edit('Scan failed. Photos kept. Retry with /scan.')
        raise
    return True

def handle(m,base):
    uid=m['chat']['id']
    folder=base/'draft'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'record.json'
    def say(text): tell(uid,text)
    text=m.get('text','').strip()
    cmd=text.split()[0].lower() if text else ''
    if cmd=='/stop':
        STOP.set()
        return say('Shutting down. Restart with Start-BoxScan.cmd on your PC.')
    if cmd=='/cloud':
        return say("Google configured. Use /sync to verify." if cloud.STATE.exists() else "Google is offline. Run Start-BoxScan.cmd --google on your PC.")
    if cmd=='/sync':
        return say(cloud.report(base))
    if cmd=='/excel':
        import catalog
        result=catalog.export(base)
        return say("Excel file saved on your PC.\nInventory/"+base.name+"/"+result.name if result else "No saved products yet. Use /save to approve a draft first.")
    if cmd=='/cancel':
        shutil.rmtree(folder)
        return say("Draft discarded. Your saved products are unchanged.")
    if m.get('photo') or 'document' in m:
        if path.exists(): return say("You already have a draft. Use /save or /cancel before sending more photos.")
        group=str(m.get('media_group_id','single'))
        marker=folder/'group.txt'
        if marker.exists() and marker.read_text()!=group:
            return say("This photo belongs to another album and was skipped. Use /scan or /cancel for the current album, then resend the new one.")
        try: download(m['photo'][-1] if m.get('photo') else m['document'],folder,m['message_id'])
        except Exception: return say("Could not add this photo. Send a JPG, PNG or WebP file up to 20 MB. If a photo is missing, use /cancel and resend the full album.")
        marker.write_text(group)
        if len(photos(folder))==1: say("Photo received. Once all photos are in, tap /scan.")
        return
    if cmd=='/scan' and not path.exists():
        paths=photos(folder)
        if not paths:return say("Send photos of one product first, then tap /scan.")
        if not run_scan(uid,paths,path):return
    if cmd in ('/show','/scan','/set','/save'):
        if not path.exists(): return say("No draft yet. Use /scan to create one.")
        d=read(path)
        if cmd=='/set':
            edits={}
            for line in text.splitlines():
                if not line.strip():continue
                parts=line.split(maxsplit=2)
                if len(parts)!=3 or parts[0].lower()!='/set' or parts[1] not in KEYS or parts[1] in edits:
                    return say("No changes. Use one /set per line with different fields. Example: /set color White")
                k,v=parts[1:]
                if k in ('specifications','contents','warranty_text'):
                    v=[] if v=='-' else [p.strip() for p in v.split('|') if p.strip()]
                elif v=='-':v=None
                edits[k]=v
            d.update(edits)
            d.setdefault("manual_edits",{}).update(edits)
            write(path,d)
            if len(edits)>1:return say(f"{len(edits)} fields updated. Use /show to review.")
            label="SKU" if k=="sku" else k.replace("_"," ").capitalize()
            if not v:return say(label+" cleared.")
            preview=" ".join((" | ".join(v) if isinstance(v,list) else str(v)).split())
            return say(label+(" updated." if len(preview)>65 else " updated to "+preview))
        if cmd=='/save':
            if not d.get('product_name'):return say("Enter a product name before saving. Example: /set product_name HyperX SoloCast")
            ident=time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
            d.update(status='approved',id=ident)
            write(path,d)
            folder.rename(base/ident)
            return say(f"Saved the product and photos on your PC.\nFolder: Inventory/{base.name}/{ident}\n"+cloud.report(base,ident))
        body=summary(d)
        while len(body)>3800:
            cut=body.rfind('\n',0,3800)
            if cut<500:cut=3800
            say(body[:cut])
            body=body[cut:].lstrip('\n')
        return say(body)
    say(HELP)
def private(m,owner):
    return m.get('chat',{}).get('type')=='private' and m['chat']['id']==owner and m.get('from',{}).get('id')==owner
# Windows DPAPI, current-user scope. No plaintext credential file or command-line token.
SECRET=ROOT.parent/'.private'/'telegram.dpapi'

def protect(data,decrypt=False):
    import ctypes as c
    class Blob(c.Structure):
        _fields_=[('size',c.c_uint32),('ptr',c.c_void_p)]
    if os.name!='nt':
        raise OSError('Windows DPAPI is unavailable')
    lib=c.WinDLL("crypt32.dll",use_last_error=True,winmode=0x800)
    free=c.WinDLL("kernel32.dll",winmode=0x800).LocalFree
    free.argtypes=[c.c_void_p]
    free.restype=c.c_void_p
    fn=lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,c.c_uint32,c.POINTER(Blob)]
    fn.restype=c.c_int
    buf=c.create_string_buffer(data)
    src=Blob(len(data),c.addressof(buf))
    out=Blob()
    try:
        if not fn(c.byref(src),None,None,None,None,1,c.byref(out)):
            raise c.WinError(c.get_last_error())
        return c.string_at(out.ptr,out.size)
    finally:
        c.memset(src.ptr,0,src.size)
        if out.ptr:
            c.memset(out.ptr,0,out.size)
            free(out.ptr)

def remember(token):
    import tempfile
    encrypted=protect(token.encode('ascii'))
    if protect(encrypted,True)!=token.encode('ascii'):
        raise OSError("Token check failed")
    SECRET.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=SECRET.parent,delete=False) as tmp:
        tmp.write(encrypted)
    os.replace(tmp.name,SECRET)

def clipboard_token():
    import subprocess
    try:
        return subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command','Get-Clipboard -Raw'],
            timeout=15,stderr=subprocess.DEVNULL).decode('ascii').strip()
    except (OSError,UnicodeError,subprocess.SubprocessError):
        return ''

def login(reset=False):
    global TOKEN
    saved=SECRET.is_file() and not reset
    if saved:
        try:
            TOKEN=protect(SECRET.read_bytes(),True).decode('ascii')
        except (OSError,ValueError):
            print("Saved sign-in unavailable. Copy your token again to replace it.")
            saved=False
    while True:
        if not saved:
            print("Copy your bot token from BotFather. Do not paste it here.")
            choice=input("Press Enter to read the clipboard and remember the token for this Windows user, or type ONCE for this session: ").strip().lower()
            if choice not in ('','once'):
                print("Only press Enter or type ONCE.")
                continue
            TOKEN=clipboard_token()
        if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+',TOKEN):
            print("Invalid token format. Copy only the bot token.")
            saved=False
            continue
        try:
            bot=api('getMe')
            if api('getWebhookInfo').get('url'):
                print("This bot already uses a webhook. Use a dedicated bot.")
                return
        except error.HTTPError as exc:
            if exc.code in (401,404):
                print("Telegram rejected the token.")
                saved=False
                continue
            print("Telegram unavailable. Sign-in settings unchanged.")
            return
        except Exception:
            print("Could not reach Telegram. Check the connection and restart.")
            return
        if not saved and choice=='':
            try:
                remember(TOKEN)
                print("Token saved with Windows encryption. You can copy something else now.")
            except Exception:
                print("Could not save an encrypted token. Continuing for this session only.")
        return bot

def main():
    import sys
    from update_boxscan import retire
    retire(ROOT.parent)
    if '--forget-token' in sys.argv:
        SECRET.unlink(missing_ok=True)
        print("Local Telegram sign-in removed. Pairing and inventory kept.")
        return
    bot=login('--reset-token' in sys.argv)
    if not bot:raise SystemExit(1)
    base=ROOT/str(bot['id'])
    base.mkdir(parents=True,exist_ok=True)
    cfg=base/'owner.json'
    code=secrets.token_hex(8)
    state=read(cfg) if cfg.exists() else {'owner':None,'offset':0}
    print("Bot: @"+bot['username'])
    if not state['owner']:print("In your private chat send: /start "+code)
    else:print("Paired. Ready for one product at a time.")
    print("Press Q or Esc here to quit, or send /stop in Telegram.",flush=True)
    if os.name=='nt':
        threading.Thread(target=watch_keyboard,daemon=True).start()
    import signal
    signal.signal(signal.SIGINT,lambda *_:STOP.set())
    while not STOP.is_set():
        try:
            for u in api('getUpdates',offset=state['offset'],timeout=4,allowed_updates=['message'],_wait=12):
                if STOP.is_set():break
                m=u.get('message',{})
                if not state['owner'] and m.get('text')=='/start '+code and private(m,m.get('from',{}).get('id')):
                    state['owner']=m['from']['id']
                if state['owner'] and private(m,state['owner']):
                    try: handle(m,base)
                    except Exception as exc:
                        print("Processing failed:",type(exc).__name__)
                        try:tell(state['owner'],"Processing stopped. Check the terminal on your PC, then try /show or /scan.")
                        except Exception:pass
                state['offset']=u['update_id']+1
                write(cfg,state)
        except error.HTTPError as exc:
            if exc.code in (401,409):raise SystemExit("Invalid token or another bot process running.")
            STOP.wait(5)
        except (OSError,ValueError,RuntimeError):STOP.wait(5)
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
