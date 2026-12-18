"""Single-user Telegram client. Local drafts, explicit review and atomic approval."""
import json, time, os, secrets, shutil, uuid, io, re
from pathlib import Path
from urllib import request, error
from PIL import Image
from scan import scan
import cloud

ROOT=Path(__file__).resolve().parent/"Inventory"
TOKEN=""
HELP="""BoxScan | One product at a time

Send all photos of one box in a single album. For full quality, send them as files.

Scan and review
/scan - Analyze the photos
/show - Review the draft

Edit a field
/set color White - Set the color to white
To clear the SKU, send the following line alone.
/set sku -

Finish
/save - Save locally and sync if Google is connected
/sync - Sync all approved items to Drive and Sheets
/cloud - Check Google setup
/cancel - Discard the current draft
/excel - Export saved products to Excel"""
KEYS=('product_name','brand','manufacturer','model_number','part_number','sku','serial_number','color','made_in','manufacture_year','manufacture_date','warranty_text','specifications','contents')
def api(method,**kw):
    r=request.Request("https://api.telegram.org/bot"+TOKEN+"/"+method,json.dumps(kw).encode(),{"Content-Type":"application/json"})
    with request.urlopen(r,timeout=60) as f:
        reply=json.load(f)
    if not reply.get("ok"): raise RuntimeError("Telegram request failed")
    return reply["result"]
def tell(user,text):
    api('sendMessage',chat_id=user,text=text[:3800],link_preview_options={'is_disabled':True})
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
    if d.get("review"):
        rows.append("\nPlease check")
        rows.extend("- "+display(v) for v in d["review"])
    return ("Review your draft\n\n"+"\n".join(rows)[:3050]+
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
def handle(m,base):
    uid=m['chat']['id']
    folder=base/'draft'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'record.json'
    def say(text): tell(uid,text)
    text=m.get('text','').strip()
    cmd=text.split()[0].lower() if text else ''
    if cmd=='/cloud':
        return say("Google configured. Use /sync to verify." if cloud.STATE.exists() else "Google is offline. Run Connect-Google.cmd on your PC.")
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
        say(f"Processing {len(paths)} photo{'s' if len(paths)!=1 else ''} on your PC...")
        result=scan(paths)
        write(path,result)
    if cmd in ('/show','/scan','/set','/save'):
        if not path.exists(): return say("No draft yet. Use /scan to create one.")
        d=read(path)
        if cmd=='/set':
            parts=text.split(maxsplit=2)
            if len(parts)!=3 or parts[1] not in KEYS: return say("Example: /set color White\n"+", ".join(KEYS))
            k,v=parts[1:]
            if k in ('specifications','contents','warranty_text'): v=[] if v=='-' else [p.strip() for p in v.split('|') if p.strip()]
            elif v=='-': v=None
            d[k]=v
            d.setdefault("manual_edits",{})[k]=v
            write(path,d)
            label="SKU" if k=="sku" else k.replace("_"," ").capitalize()
            if not v:
                return say(f"{label} cleared.")
            preview=" ".join((" | ".join(v) if isinstance(v,list) else v).split())
            if len(preview)>65:
                return say(f"{label} updated.")
            return say(f"{label} updated to {preview}")
        if cmd=='/save':
            if not d.get('product_name'):return say("Enter a product name before saving. Example: /set product_name HyperX SoloCast")
            ident=time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
            d.update(status='approved',id=ident)
            write(path,d)
            folder.rename(base/ident)
            return say(f"Saved the product and photos on your PC.\nFolder: Inventory/{base.name}/{ident}\n"+cloud.report(base,ident))
        return say(summary(d))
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
    if not bot:return
    base=ROOT/str(bot['id'])
    base.mkdir(parents=True,exist_ok=True)
    cfg=base/'owner.json'
    code=secrets.token_hex(8)
    state=read(cfg) if cfg.exists() else {'owner':None,'offset':0}
    print("Bot: @"+bot['username'])
    if not state['owner']:print("In your private chat send: /start "+code)
    else:print("Paired. Ready for one product at a time.")
    while True:
        try:
            for u in api('getUpdates',offset=state['offset'],timeout=25,allowed_updates=['message']):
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
            if exc.code in (401,409):return print("Invalid token or another bot process running.")
            time.sleep(5)
        except (OSError,ValueError,RuntimeError):time.sleep(5)
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
