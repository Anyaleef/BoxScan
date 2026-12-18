"""Generate a new, local Excel snapshot. Use only literal text for scanned data."""
import json,io
from datetime import datetime
from PIL import Image,ImageOps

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
        hdr=w.add_format({'bg_color':'#123C52','font_color':'white','bold':True,'valign':'vcenter'})
        rows=[w.add_format({'bg_color':bg,'valign':'vcenter','text_wrap':True,'num_format':'@'}) for bg in ['#EAF5F4','#FFFFFF']]
        cols=['photo','product_name','brand','model_number','sku','color','part_number','serial_number','manufacturer','made_in','manufacture_year','manufacture_date','warranty_text','specifications','contents','decoded_codes','id']
        s.freeze_panes(1,2)
        s.set_row(0,28)
        for j,k in enumerate(cols):
            s.set_column(j,j,[18,38,17,24,24,16,24,25,22,18,21,21,31,65,34,45,32][j])
            s.write_string(0,j,{'sku':'SKU','id':'Folder ID','decoded_codes':'Barcodes and QR'}.get(k,k.replace('_',' ').title()),hdr)
        for i,(folder,d) in enumerate(saved,1):
            s.set_row(i,105)
            for j,k in enumerate(cols):
                v=d.get(k)
                if k=='decoded_codes':
                    v=[str(x.get('role',x['format']))+'  '+x['value'] for x in v or []]
                if isinstance(v,list):v='\n'.join(v)
                s.write_string(i,j,str(v or ''),rows[i%2])
            img=next(folder.glob("photo_*.*"),None)
            if img:
                try:
                    with Image.open(img) as raw:
                        thumb=ImageOps.exif_transpose(raw).convert("RGB")
                        thumb.thumbnail((110,120))
                        b=io.BytesIO()
                        thumb.save(b,format="PNG")
                        b.seek(0)
                        s.insert_image(i,0,"cover.png",{'image_data':b,'x_offset':6,'y_offset':6,'object_position':1})
                except OSError:pass
        s.autofilter(0,0,len(saved),len(cols)-1)
    return file
