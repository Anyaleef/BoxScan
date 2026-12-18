"""Conservative checks for identity fields and extraction of labelled OCR rows."""
import re

def norm(t):
    return re.sub(r'\s+', '', t).casefold()

def check(fields, lines, codes, add, warnings):
    titles = fields['product_name']
    if len(fields['brand'])==1 and len(titles)>1:
        brand = next(iter(fields['brand']))
        for full in list(titles):
            if not full.casefold().startswith(brand.casefold()+' '): continue
            for short in list(titles):
                if norm(full[len(brand):]) == norm(short):
                    for i in titles.pop(short):
                        add('product_name', full, i)
    for k in list(fields['model_number']):
        if re.fullmatch(r'[x×]\s*\d{1,2}',k,re.I) or any(norm(k)==norm(t) for t in titles):
            fields['model_number'].pop(k)
            warnings.append(f"Check model: {k} may be a quantity or product name.")
    for k in list(fields['warranty_text']):
        if 'technical support' in k.lower() and 'warranty' not in k.lower():
            fields['warranty_text'].pop(k)
    for k in list(fields['unclassified_codes']):
        if k.isdigit() and not any(k==v for _,v in codes) and not any(k in norm(t) for ts in lines.values() for t,h in ts):
            fields['unclassified_codes'].pop(k)
            warnings.append("Unconfirmed numeric text excluded from identifiers.")
    for k in ('sku','serial_number','part_number'):
        label={'sku':r'sku','serial_number':r'serial(?:number|no)?|s/n','part_number':r'part(?:number|no)|p/n'}[k]
        for v,refs in list(fields[k].items()):
            if not any(re.search('(?:'+label+r')[:.#-]?'+re.escape(norm(v)),norm(' '.join(t for t,h in lines.get(i,[])))) for i in refs):
                fields[k].pop(v)
                for i in refs: add('unclassified_codes',v,i)
                warnings.append(f"Unverified {k}: {v}. Check printed label.")
    for country,refs in list(fields['made_in'].items()):
        if not any(re.search('(?:madein|manufacturedin|countryoforigin|ארץהייצור)[:.-]?'+re.escape(norm(country).removeprefix('madein')),norm(' '.join(t for t,h in lines.get(i,[])))) for i in refs):
            fields['made_in'].pop(country)
            warnings.append("Check country of manufacture. An address is insufficient.")
    labels = {norm(k):k for k in ('Fan Type','Dimensions','Bearing Type','LED Type','Fan Speed','Airflow',
        'Air Pressure','Fan Noise Level','Lifespan','Connector','Rated Voltage','Operating Voltage','Rated Current',
        'Weight','Power','Frequency','Capacity','Interface','Resolution','Battery Life','Input','Output')}
    table, printed, sold = {}, [], set()
    for i, pairs in lines.items():
        texts = [t for t,h in pairs]
        for j,t in enumerate(texts):
            n=norm(t)
            nxt=texts[j+1] if j+1<len(texts) else ''
            if n in labels and 0<len(nxt)<90 and norm(nxt) not in labels:
                table.setdefault(i,{})[labels[n]]=nxt
            if n in ('modelname','modelnumber','model','modelno.') and nxt:
                m=re.search(r'\(([A-Z0-9-]{4,30})\)$', nxt,re.I)
                code=m[1] if m else nxt.strip()
                if re.fullmatch(r'[a-zA-Z0-9-]{4,32}',code) and any(x.isdigit() for x in code):
                    add('model_number',code,i)
            if n=='warranty' and re.fullmatch(r'\d+\s*(?:months?|years?)',nxt,re.I):
                add('warranty_text',nxt,i)
            match=re.match(r'(?:madein|manufacturedin)[:.-]?([a-z]+)(?:/|$)',n)
            if match and not fields['made_in']: add('made_in',match[1].title(),i)
            match=re.match(r'sold-?to[:#]?(\d+)$',n)
            if match: sold.add(match[1])
            digits=re.sub('[ /-]','',t)
            if re.fullmatch(r'\d{12,13}',digits) and all(digits!=v for _,v in codes):
                if sum(int(x)*(1 if j%2==0 else 3) for j,x in enumerate(digits[::-1]))%10==0:
                    printed.append({'image':i,'value':digits,'source':'OCR only, verify printed digits'})
    table={i:r for i,r in table.items() if len(r)>=3}
    if table: warnings.append("Check OCR table values and units against the box.")
    return table,printed,sold
