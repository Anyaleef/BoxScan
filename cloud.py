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
from catalog import LAYOUT, display
COLS=[k for k,_,_ in LAYOUT]
HEADERS=[title for _,title,_ in LAYOUT]
LEGACY=['id','product_name','brand','manufacturer','model_number','part_number','sku','serial_number',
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
    found=call(s,'GET',DRIVE+'files',params={'q':q,'fields':'files(id,name,md5Checksum,mimeType)'})['files']
    if len(found)>1: raise ValueError('Duplicate Drive entries. Check the target folder.')
    if found:
        f=found[0]
        if f['mimeType']!=mime:raise ValueError('Drive file type mismatch')
    else:
        meta={'name':name,'mimeType':mime,'appProperties':{'boxscan':key}}
        if parent:meta['parents']=[parent]
        f=call(s,'POST',DRIVE+'files',json=meta,params={'fields':'id'})
    if parent and mime==FOLDER and found and f.get('name')!=name:
        call(s,'PATCH',DRIVE+'files/'+f['id'],json={'name':name},params={'fields':'id'})
    if path:
        data=path.read_bytes()
        checksum=md5(data,usedforsecurity=False).hexdigest()
        if f.get('md5Checksum')!=checksum:
            result=call(s,'PATCH',UPLOAD+f['id'],params={'uploadType':'media','fields':'md5Checksum'},
                        headers={'Content-Type':mime},data=data)
            if result.get('md5Checksum')!=checksum:raise IOError('Incomplete Drive upload')
    return f['id']
def prepare(s,book):
    api=SHEETS+book
    meta=call(s,'GET',api,params={'fields':'sheets(properties(sheetId,title,gridProperties))'})
    first=meta['sheets'][0]['properties']
    tab=first['sheetId']
    prefix=api+'/values/'+quote("'"+first['title'].replace("'","''")+"'!",safe='')
    header=call(s,'GET',prefix+'A1:R1').get('values',[])
    if header and header not in ([LEGACY],[HEADERS]):
        raise ValueError('Unexpected inventory layout. No changes made.')
    ids=call(s,'GET',prefix+('A:A' if header==[LEGACY] else 'R:R')).get('values',[])
    if not header and ids:raise ValueError('Unrecognized nonempty inventory')
    index={}
    for i,row in enumerate(ids[1:],1):
        if not row:continue
        if row[0] in index:raise ValueError('Duplicate inventory ID')
        index[row[0]]=i
    def dim(a,b,axis='COLUMNS'):
        return dict(sheetId=tab,dimension=axis,startIndex=a,endIndex=b)
    requests=[]
    if header==[LEGACY]:
        # Move entire columns in place, preserving even products absent on this PC.
        old=LEGACY.copy()
        for pos,key in enumerate(COLS):
            source=old.index(key)
            if source!=pos:
                requests.append({'moveDimension':dict(source=dim(source,source+1),destinationIndex=pos)})
                old.insert(pos,old.pop(source))
    if header!=[HEADERS]:
        requests.append({'updateSheetProperties':{'properties':{'sheetId':tab,'gridProperties':{'frozenRowCount':1,'frozenColumnCount':1}},'fields':'gridProperties.frozenRowCount,gridProperties.frozenColumnCount'}})
        for col,(key,title,width) in enumerate(LAYOUT):
            requests.append({'updateDimensionProperties':{'range':dim(col,col+1),'properties':{'pixelSize':width,'hiddenByUser':key=='id'},'fields':'pixelSize,hiddenByUser'}})
        fmt={'backgroundColor':rgb('123C52'),'textFormat':{'bold':True,'foregroundColor':rgb('FFFFFF')},'verticalAlignment':'MIDDLE','horizontalAlignment':'LEFT'}
        requests.append(write_row(tab,0,[cell(title,fmt) for title in HEADERS]))
        requests.append({'updateDimensionProperties':{'range':dim(0,1,'ROWS'),'properties':{'pixelSize':38},'fields':'pixelSize'}})
        requests.append({'setBasicFilter':{'filter':{'range':{'sheetId':tab,'startRowIndex':0,'startColumnIndex':0,'endColumnIndex':len(COLS)}}}})
    if requests:call(s,'POST',api+':batchUpdate',json={'requests':requests})
    return dict(tab=tab,index=index,next=max(1,len(ids)),limit=first['gridProperties']['rowCount'])

def rgb(code):
    return dict(zip(('red','green','blue'),[int(code[i:i+2],16)/255 for i in (0,2,4)]))
def cell(value,fmt):
    return {'userEnteredValue':{'stringValue':value},'userEnteredFormat':fmt}
def write_row(tab,n,cells):
    return {'updateCells':{'start':{'sheetId':tab,'rowIndex':n,'columnIndex':0},'rows':[{'values':cells}],'fields':'userEnteredValue,userEnteredFormat'}}
def compact(d,k):
    # Keep payloads intact, including line breaks inside an individual QR code.
    if k=='decoded_codes':
        return '  •  '.join(str(x.get('role',x['format']))+'  '+x['value'] for x in d.get(k) or [])
    if isinstance(d.get(k),list):return '  •  '.join(map(str,d[k]))
    return display(d,k)

def upsert(s,book,state,d):
    idx=state['index']
    n=idx.get(d['id'],state['next'])
    tab=state['tab']
    req=[]
    if n>=state['limit']:
        req.append({'appendDimension':{'sheetId':tab,'dimension':'ROWS','length':100}})
        state['limit']+=100
    cells=[]
    for k in COLS:
        v=compact(d,k)
        style={'bold':k=='product_name','foregroundColor':rgb('15394A'),'fontFamily':'Arial','fontSize':10}
        if k in ('specifications','decoded_codes','contents'):style['fontSize']=9
        if k in ('photos','record'):
            style.update(link={'uri':v},underline=True,foregroundColor=rgb('006E70'))
            v='Open photos' if k=='photos' else 'View JSON'
        cells.append(cell(v,{'backgroundColor':rgb('F0F6F8' if n%2==0 else 'FFFFFF'),
                      'textFormat':style,'verticalAlignment':'MIDDLE','wrapStrategy':'WRAP',
                      'horizontalAlignment':'CENTER' if k in ('photos','record') else 'LEFT','numberFormat':{'type':'TEXT'}}))
    req.append(write_row(tab,n,cells))
    dim={'sheetId':tab,'dimension':'ROWS','startIndex':n,'endIndex':n+1}
    req.append({'autoResizeDimensions':{'dimensions':dim}})
    # Apply a minimum height only to short records. Long records use native wrapping.
    if all(len(c['userEnteredValue']['stringValue'])<=max(12,(width-20)//10)
           and '\n' not in c['userEnteredValue']['stringValue'] for c,(_,_,width) in zip(cells,LAYOUT)):
        req.append({'updateDimensionProperties':{'range':dim,'properties':{'pixelSize':56},'fields':'pixelSize'}})
    call(s,'POST',SHEETS+book+':batchUpdate',json={'requests':req})
    idx[d['id']]=n
    state['next']=max(state['next'],n+1)
def sync(base,only=None):
    if not STATE.exists():return "Google is not connected. Run Start-BoxScan.cmd --google on your PC."
    base=Path(base)
    if not base.name.isdigit():raise ValueError('Invalid bot directory')
    s=connect()
    root=ensure(s,None,'root-'+base.name,'BoxScan',FOLDER)
    book=ensure(s,root,'inventory','BoxScan Inventory',BOOK)
    state=prepare(s,book)
    count=0
    for path in sorted(base.glob('*/record.json')):
        folder=path.parent
        if folder.name=='draft' or (only and folder.name!=only) or folder.is_symlink():continue
        if not re.fullmatch(r'\d{8}_\d{6}_[a-f0-9]{6}',folder.name) or path.is_symlink():continue
        d=json.loads(path.read_text(encoding='utf8'))
        if d.get('status')!='approved' or d.get('id')!=folder.name:continue
        images=sorted(p for p in folder.glob('photo_*.*') if p.suffix.lower() in ('.jpg','.png','.webp') and not p.is_symlink())
        if not images or sorted(d['images'])!=[p.name for p in images]:raise ValueError('Missing photos')
        item=ensure(s,root,d['id'],' '.join(d['product_name'].split())[:105]+' - '+d['id'],FOLDER)
        for p in images:
            mime={'.jpg':'image/jpeg','.png':'image/png','.webp':'image/webp'}[p.suffix.lower()]
            ensure(s,item,p.name,p.name,mime,p)
        record=ensure(s,item,'record','record.json','application/json',path)
        d['photos']='https://drive.google.com/drive/folders/'+item
        d['record']='https://drive.google.com/open?id='+record
        upsert(s,book,state,d)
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
