"""Opt-in Google Drive and Sheets mirror for approved items only."""
from pathlib import Path
import json, os, io, re, mimetypes
from urllib.parse import quote
from hashlib import md5

HERE=Path(__file__).resolve().parent
CONFIG=HERE/'.private'
STATE=CONFIG/'google.json'
DRIVE='https://www.googleapis.com/drive/v3/'
UPLOAD='https://www.googleapis.com/upload/drive/v3/files/'
SHEETS='https://sheets.googleapis.com/v4/spreadsheets/'
SCOPE=['https://www.googleapis.com/auth/drive.file']
FOLDER='application/vnd.google-apps.folder'
BOOK='application/vnd.google-apps.spreadsheet'
COLS=['id','product_name','brand','manufacturer','model_number','part_number','sku','serial_number',
      'color','made_in','manufacture_year','manufacture_date','specifications','contents','warranty_text','decoded_codes','photos','record']
def config():
    return json.loads(STATE.read_text(encoding='utf8'))
def verify(session,email):
    response=session.get(DRIVE+'about',params={'fields':'user(emailAddress)'},timeout=25)
    response.raise_for_status()
    if not email or response.json()['user']['emailAddress'].casefold()!=email.casefold():
        raise ValueError("Wrong Google account. No files were uploaded.")
def setup():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import AuthorizedSession
    CONFIG.mkdir(exist_ok=True)
    client=CONFIG/'client.json'
    if not client.exists():
        path=input("Drop your Google Desktop OAuth client JSON here, then press Enter: ").strip().strip('"')
        client=Path(path)
    expected=config()['email'] if STATE.exists() else input("Storage Google email: ").strip()
    flow=InstalledAppFlow.from_client_secrets_file(str(client),SCOPE)
    creds=flow.run_local_server(host='127.0.0.1',port=0,open_browser=True,login_hint=expected,
        prompt='consent',authorization_prompt_message='Complete sign-in in your browser.',timeout_seconds=240)
    verify(AuthorizedSession(creds),expected)
    if not creds.refresh_token: raise ValueError("Google did not grant offline access.")
    tmp=CONFIG/'google.tmp'
    tmp.write_text(json.dumps(dict(email=expected,auth=json.loads(creds.to_json()))),encoding='utf8')
    os.replace(tmp,STATE)
    print("Connected to",expected,". Restart the bot and send /sync for older approved items.")
def connect():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    cfg=config()
    session=AuthorizedSession(Credentials.from_authorized_user_info(cfg['auth'],SCOPE))
    verify(session,cfg['email'])
    return session
def call(s,method,url,**kw):
    r=s.request(method,url,timeout=90,**kw)
    r.raise_for_status()
    return r.json()
def ensure(s,parent,key,name,mime,path=None):
    q=("trashed=false and appProperties has { key='boxscan' and value='"+key+"' }")
    if parent:q+=" and '"+parent+"' in parents"
    found=call(s,'GET',DRIVE+'files',params={'q':q,'fields':'files(id,md5Checksum,mimeType)'})['files']
    if len(found)>1: raise ValueError('Duplicate Drive entries. Check the target folder.')
    if found:
        f=found[0]
        if f['mimeType']!=mime:raise ValueError('Drive file type mismatch')
    else:
        meta={'name':name,'mimeType':mime,'appProperties':{'boxscan':key}}
        if parent:meta['parents']=[parent]
        f=call(s,'POST',DRIVE+'files',json=meta,params={'fields':'id'})
    if path:
        data=path.read_bytes()
        checksum=md5(data,usedforsecurity=False).hexdigest()
        if f.get('md5Checksum')!=checksum:
            result=call(s,'PATCH',UPLOAD+f['id'],params={'uploadType':'media','fields':'md5Checksum'},
                        headers={'Content-Type':mime},data=data)
            if result.get('md5Checksum')!=checksum:raise IOError('Incomplete Drive upload')
    return f['id']
def upsert(s,book,values):
    url=SHEETS+book+'/values/'
    current=call(s,'GET',url+'A:A').get('values',[])
    if not current:
        call(s,'PUT',url+'A1:R1',params={'valueInputOption':'RAW'},json={'values':[COLS]})
    elif current[0]!=['id'] or call(s,'GET',url+'A1:R1').get('values')!=[COLS]:
        raise ValueError("Inventory header changed")
    matches=[n for n,row in enumerate(current,1) if row==[values[0]]]
    if len(matches)>1:raise ValueError("Duplicate inventory IDs")
    if matches:
        n=matches[0]
        call(s,'PUT',url+f'A{n}:R{n}',params={'valueInputOption':'RAW'},json={'values':[values]})
    else:
        call(s,'POST',url+'A:R:append',params={'valueInputOption':'RAW','insertDataOption':'INSERT_ROWS'},json={'values':[values]})
def sync(base,only=None):
    if not STATE.exists():return "Google is not connected. Run Connect-Google.cmd on your PC."
    base=Path(base)
    if not base.name.isdigit():raise ValueError('Invalid bot directory')
    s=connect()
    root=ensure(s,None,'root-'+base.name,'BoxScan',FOLDER)
    book=ensure(s,root,'inventory','BoxScan Inventory',BOOK)
    count=0
    for path in sorted(base.glob('*/record.json')):
        folder=path.parent
        if folder.name=='draft' or (only and folder.name!=only) or folder.is_symlink():continue
        if not re.fullmatch(r'\d{8}_\d{6}_[a-f0-9]{6}',folder.name) or path.is_symlink():continue
        d=json.loads(path.read_text(encoding='utf8'))
        if d.get('status')!='approved' or d.get('id')!=folder.name:continue
        images=sorted(p for p in folder.glob('photo_*.*') if p.suffix.lower() in ('.jpg','.png','.webp') and not p.is_symlink())
        if not images or sorted(d['images'])!=[p.name for p in images]:raise ValueError('Missing photos')
        item=ensure(s,root,d['id'],d['id']+' - '+d['product_name'][:90],FOLDER)
        for p in images:
            mime={'.jpg':'image/jpeg','.png':'image/png','.webp':'image/webp'}[p.suffix.lower()]
            ensure(s,item,p.name,p.name,mime,p)
        record=ensure(s,item,'record','record.json','application/json',path)
        d['photos']='https://drive.google.com/drive/folders/'+item
        d['record']='https://drive.google.com/open?id='+record
        d['decoded_codes']=[x.get('role',x['format'])+' '+x['value'] for x in d.get('decoded_codes',[])]
        def fmt(v):return '\n'.join(map(str,v)) if isinstance(v,list) else str(v or '')
        upsert(s,book,[fmt(d.get(k)) for k in COLS])
        count+=1
    return f"Synced {count} approved item(s).\nhttps://docs.google.com/spreadsheets/d/{book}/edit"
def report(base,only=None):
    try:return sync(base,only)
    except Exception as exc:
        print('Google sync failed:',type(exc).__name__,getattr(getattr(exc,'response',None),'status_code',''))
        return 'Google sync incomplete. Your local files are safe. Check your connection and Google setup, then use /sync.'
if __name__=='__main__':
    try:setup()
    except Exception as exc:
        print('Setup failed:',type(exc).__name__, 'Check your desktop client file, enabled APIs and account selection.')
        raise SystemExit(1)
