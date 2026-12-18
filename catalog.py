"""Shared inventory layout and local Excel snapshots."""
import json,io,textwrap
from datetime import datetime
from PIL import Image,ImageOps

# Logical field, display name, column width in pixels
LAYOUT=[
 ('product_name','Product name',330), ('brand','Brand',130), ('photos','Photos',122),
 ('sku','SKU',200), ('model_number','Model',182), ('color','Color',110),
 ('contents','Box contents',250), ('warranty_text','Warranty',236),
 ('serial_number','Serial number',212), ('part_number','Part number',194),
 ('manufacturer','Manufacturer',170), ('made_in','Made in',120),
 ('manufacture_year','Year made',114), ('manufacture_date','Date made',128),
 ('specifications','Specifications',485), ('decoded_codes','Barcodes and QR',260),
 ('record','Details',120), ('id','Item ID',225)]
def display(d,k):
    v=d.get(k)
    if k=='decoded_codes':
        v=[str(x.get('role',x['format']))+'  '+x['value'] for x in v or []]
    if isinstance(v,list):return '\n'.join(map(str,v))
    return str(v or '')

def export(base):
    import xlsxwriter
    saved=[]
    for f in sorted(base.glob('*/record.json')):
        if f.parent.name=='draft':continue
        d=json.loads(f.read_text(encoding='utf8'))
        if d.get('status')=='approved':saved.append((f.parent,d))
    if not saved:return None
    file=base/datetime.now().strftime('Inventory_%Y%m%d_%H%M%S_%f.xlsx')
    with xlsxwriter.Workbook(str(file),{'strings_to_formulas':False,'strings_to_urls':False}) as w:
        s=w.add_worksheet("Inventory")
        s.hide_gridlines(2)
        s.set_zoom(90)
        s.set_landscape()
        s.fit_to_pages(1,0)
        s.repeat_rows(0)
        hdr=w.add_format({'bg_color':'#123C52','font_color':'white','bold':True,'valign':'vcenter','indent':1})
        rows={}
        for parity,bg in enumerate(['#EAF5F4','#FFFFFF']):
            for style in ('body','title','link'):
                rows[parity,style]=w.add_format({'bg_color':bg,'valign':'bottom' if style=='link' else 'vcenter','text_wrap':True,'num_format':'@',
                  'font_color':'#006E70' if style=='link' else '#15394A','indent':1,
                  'bold':style=='title','underline':style=='link','bottom':1,'bottom_color':'#D9E8EA'})
        s.freeze_panes(1,1)
        s.set_row_pixels(0,38)
        for j,(key,title,width) in enumerate(LAYOUT):
            s.set_column_pixels(j,j,width,None,{'hidden':key=='id'})
            s.write_string(0,j,title,hdr)
        for i,(folder,d) in enumerate(saved,1):
            lines=1
            for j,(k,title,width) in enumerate(LAYOUT):
                if k in ('photos','record'):
                    target=folder if k=='photos' else folder/'record.json'
                    s.write_url(i,j,'external:'+str(target.resolve()),rows[i%2,'link'],'Open folder' if k=='photos' else 'View JSON')
                    continue
                v=display(d,k)
                lines=max(lines,sum(max(1,len(textwrap.wrap(x,max(6,(width-28)//9)))) for x in v.splitlines()))
                s.write_string(i,j,v,rows[i%2,'title' if j==0 else 'body'])
            s.set_row_pixels(i,min(528,max(112,lines*21+18)))
            img=next(iter(sorted(folder.glob('photo_*.*'))),None)
            if img:
                try:
                    with Image.open(img) as raw:
                        thumb=ImageOps.exif_transpose(raw).convert("RGB")
                        thumb.thumbnail((95,72))
                        b=io.BytesIO()
                        thumb.save(b,format="PNG")
                        b.seek(0)
                        s.insert_image(i,2,"cover.png",{'image_data':b,'x_offset':10,'y_offset':6,'object_position':1})
                except OSError:pass
        s.autofilter(0,0,len(saved),len(LAYOUT)-1)
    return file
