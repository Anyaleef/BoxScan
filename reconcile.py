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
        if re.fullmatch(r'[x×]\s*\d{1,2}',k,re.I):
            fields['model_number'].pop(k)
            warnings.append(f"Check model: {k} may be a quantity.")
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

# Read anchored label/value pairs independently of Ollama. Retain every candidate
# in evidence; never choose between two different explicit serial numbers.
LABELS={
    'model_number':r'm\s*/\s*n|model\s*(?:number|no\.?|#)|model(?=\s*[:：])',
    'serial_number':r's\s*/\s*n|serial\s*(?:number|no\.?|#)',
    'part_number':r'p\s*/\s*n|part\s*(?:number|no\.?|#)|art\.?\s*-?\s*no\.?',
    'sku':r'sku',
    'color':r'(?:id\s*\+\s*)?colou?r',
    'product_name':r'(?:model|product)\s*name',
}
def key(t):
    return re.sub(r'[\W_]+','',t.casefold())

def resolve(d,lines,codes):
    ev=d['evidence_by_image']
    warnings=d['review']
    found={}
    def offer(k,v,i):
        bucket=found.setdefault(k,{})
        bucket.setdefault(norm(v),[v,[]])[1].append(i)
    for i,pairs in lines.items():
        words=[s.strip() for s,h in pairs]
        bars=[v for (kind,v),refs in codes.items() if i in refs and kind in ('Code 128','Data Matrix','Code 39')]
        for j,t in enumerate(words):
            nxt=words[j+1] if j+1<len(words) else ''
            for k,pattern in LABELS.items():
                m=re.fullmatch(r'(?:'+pattern+r')\s*[.:：#]*\s*(.*)',t,re.I)
                if not m:continue
                v=(m[1].strip() or nxt).strip()
                if re.fullmatch(r'[x×]\s*\d{1,2}',v,re.I):continue
                if not v or re.match(r'^(?:S/N|P/N|MODEL|UPC|EAN|MAC|INPUT|SKU|Serial)\s*[:#]',v,re.I):continue
                if k=='product_name':
                    if not (3<=len(v)<=85 and any(c.isalpha() for c in v)):continue
                    if re.match(r'(?:fan type|manufacturer|voltage|input|warranty|model number|color|part number)$',v,re.I):continue
                    parenthesized=re.fullmatch(r'(.+?)\s*\(([A-Za-z0-9-]{4,30})\)',v)
                    if parenthesized:
                        offer('model_number',parenthesized[2],i)
                        v=parenthesized[1].strip()
                    # Keep readable word boundaries if vision and OCR agree.
                    v=max([v]+[x for x in ev.get(k,{}) if norm(x)==norm(v)],key=len)
                    offer(k,v,i)
                    if not parenthesized and len(v)<=40 and re.search(r'\d',v) and not re.search(r'\(|\)',v):
                        # Some boxes print a separately barcoded model under the retail title.
                        below=words[j+1 if m[1].strip() else j+2:][:1]
                        matches=[b for b in bars if below and norm(b)==norm(below[0])
                                 and re.fullmatch(r'[A-Z]{1,5}-[A-Z0-9][A-Z0-9 -]{3,35}',b,re.I)
                                 and not b.upper().startswith(('SN-','PN-')) and re.search(r'\d',b)]
                        offer('model_number',matches[0] if len(matches)==1 else v,i)
                elif k=='color':
                    if re.fullmatch(r'[\w -]{2,30}',v):offer(k,re.sub(r'^\d[A-Z]-','',v),i)
                elif re.fullmatch(r'[A-Za-z0-9][\w ./+-]{2,45}',v) and re.search(r'\d',v):
                    if k!='model_number' and ' ' in v and not any(norm(v)==norm(b) for b in bars):continue
                    matches=[b for b in bars if norm(v)==norm(b)]
                    # A missed repeated digit can be corrected only with independent
                    # corroboration from a labelled candidate or another printed line.
                    if not matches and len(v)>=9:
                        matches=[b for b in bars if len(b)==len(v)+1 and
                                 any(b[:a]+b[a+1:]==v for a in range(len(b))) and
                                 (b in ev.get(k,{}) or b in d.get("unclassified_codes",[]) or
                                  re.sub(r'(.)\1+',r'\1',v)==re.sub(r'(.)\1+',r'\1',b))]
                    offer(k,matches[0] if len(matches)==1 else v,i)
            for b in bars:
                if (re.fullmatch(r'SN[\dA-Z-]{6,30}',b,re.I) and norm(t)==norm(b)
                    and any(c.isdigit() for c in b) and not re.match('SOLD-?TO',t,re.I)):
                    offer('serial_number',b,i)
            if re.fullmatch(r'(?:made|manufactured)\s*in\s*China(?:\s+BATT.*)?',t,re.I):
                offer('made_in','China',i)
            guarantee=re.search(r'\b(\d{1,2})[\s-]*(years?|months?)\s*(?:manufacturer[’\x27]?s?\s*)?(?:warranty|guarantee)',t,re.I)
            if guarantee:offer('warranty_text',guarantee[1]+' '+guarantee[2].lower().rstrip('s')+('s' if guarantee[1]!='1' else ''),i)
    def accept(k,v):
        d[k]=v
        warnings[:]=[w for w in warnings if not w.startswith(('Check '+k+':','Unverified '+k+':'))]
    for k,options in found.items():
        ev.setdefault(k,{})
        for value,refs in options.values():
            ev[k][value]=sorted(set(refs+ev[k].get(value,[])))
        if len(options)==1:
            v=next(iter(options.values()))[0]
            if k=='warranty_text':
                if not d.get(k):d[k]=[v]
            else:
                accept(k,v)
                if k in ('part_number','serial_number','sku') and not any(norm(v)==norm(x) for _,x in codes):
                    warnings.append(f"Verify {k}: {v} (printed text only).")
        elif k!='warranty_text':
            accept(k,None)
            warnings.append(f"Check {k}: different printed labels {list(x[0] for x in options.values())}")
    # Match candidates against distinct photos, not the number of retries.
    sources={i:' '.join(t for t,h in pairs) for i,pairs in lines.items()}
    def support(v):
        return {i for i,t in sources.items() if key(v) and key(v) in key(t)}
    for k in ('brand','manufacturer','product_name','color','model_number'):
        if k in found:continue
        candidates=ev.get(k,{})
        if not candidates:continue
        counts={}
        for v,refs in candidates.items():
            if k=='product_name' and norm(v) in ('webcam','keyboard','fan','motherboard','laptop','microphone'):continue
            if re.search(r'\b(?:warehouse|shipping label|shipment|delivery note)\b',v,re.I):continue
            hits=support(v)
            votes=len(set(refs))
            if hits or votes>1:
                counts[v]=(len(hits),votes)
        if k=='product_name':
            model=key(d.get('model_number') or '')
            if model and any(support(v) and not model.startswith(key(v)) and ' ' in v for v in counts):
                counts={v:c for v,c in counts.items() if not model.startswith(key(v))}
            # Collapse a short title only at a word boundary or with OCR support.
            for short in list(counts):
                if any(norm(long)!=norm(short) and (long.casefold().startswith(short.casefold()+' ')
                       or long.casefold().endswith(' '+short.casefold())) and support(long)
                       for long in counts):
                    counts.pop(short)
        if counts:
            best=max(counts.values())
            winners=[v for v,n in counts.items() if n==best]
            if len(winners)==1 and (k!='manufacturer' or len(candidates)==1):
                accept(k,winners[0])
                if len(candidates)>1 and best[0]<2:
                    warnings.append(f"Verify {k}: {winners[0]} (other readings differed).")
    if 'manufacturer' not in found and not d.get('manufacturer') and d.get('brand'):
        # Prefer a printed company name extending the brand over the same short logo.
        options=ev.get('manufacturer',{})
        related=[v for v in options if key(v).startswith(key(d['brand'])) and support(v)]
        if len(related)==len(options) and related:
            long=max(related,key=len)
            if all(key(long).startswith(key(v)) for v in related):
                accept('manufacturer',long)
                warnings.append('Verify manufacturer: a company address may identify the importer.')
    if not d.get('product_name') and d.get('model_number') and 'product_name' not in found:
        model=d['model_number']
        if support(model):
            accept('product_name',model)
            warnings.append('Only the model was confirmed. Check the product name.')
    if d.get('model_number'):
        warnings[:]=[w for w in warnings if w!='Only a product name was found. Check model code.']
    if d.get('made_in'):warnings[:]=[w for w in warnings if not w.startswith('Check country of manufacture.')]
    known={key(d.get(k) or '') for k in ('product_name','model_number','part_number','serial_number','sku')}
    known.update(key(v) for _,v in codes)
    d['unclassified_codes']=[v for v in d['unclassified_codes'] if key(v) not in known and
        not re.fullmatch(r'(?:SINCE\d{4}|LGA\d+|(?:0?5\d)-?\d{7})',v,re.I)]
    if not d['unclassified_codes']:
        warnings[:]=[w.removesuffix(', unclassified_codes') if w.startswith('Verify OCR suggestions: ') else w
                     for w in warnings if w!='Verify OCR suggestions: unclassified_codes']
    # Suppress unsupported warranty prose, retain it in evidence for review.
    for w in d.get('warranty_text',[])[:]:
        if len(w)>35 and not support(w):
            d['warranty_text'].remove(w)
            warnings.append('Warranty wording could not be confirmed. Check the box.')
    for spec in d['specifications'][:]:
        if re.search(r'\b(?:best seller|no\.?\s*1\s+oled)\b',spec,re.I) or norm(spec) in ('pp','5'):
            d['specifications'].remove(spec)
    return d
