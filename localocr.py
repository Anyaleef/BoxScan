"""Local CPU text recognition. Printed codes without a label remain unclassified."""
import re
from functools import lru_cache

@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()

def read(im):
    import numpy as np
    sample = im.copy()
    sample.thumbnail((2100,2100))
    hits,_ = engine()(np.asarray(sample)[:,:,::-1].copy())
    # Sideways labels often fragment into short strings. Retry once with horizontal lines.
    boxes=[p for p,t,score in hits or [] if float(score)>=.6 and len(t)>=3]
    tall=sum(max(y for x,y in p)-min(y for x,y in p)>1.6*(max(x for x,y in p)-min(x for x,y in p)) for p in boxes)
    if tall>=2 and tall*2>=len(boxes):
        rotated=sample.rotate(90,expand=True)
        try:
            alt,_=engine()(np.asarray(rotated)[:,:,::-1].copy())
        except Exception:
            alt=[]
        def quality(group):
            return sum(min(len(t),50)*float(sc) for _,t,sc in group or [] if float(sc)>=.6)
        if quality(alt)>quality(hits):
            sample,hits=rotated,alt
    lines = []
    for points,text,score in hits or []:
        if float(score) >= .60 and text.strip():
            height = max(p[1] for p in points)-min(p[1] for p in points)
            lines.append((text.strip(),height/sample.height))
    return lines

def recover(lines, codes):
    out = {}
    words = [s for s,_ in lines]
    specs, identifiers = [], []
    for word in words:
        token = re.sub(r"\s+","",word)
        if re.fullmatch(r"(?:LP)?DDR[2-6]X?|(?:\d+[xX×])?\d+(?:GB|TB|MB)(?:[|/]\d+(?:GB|TB|MB))?|\d+(?:\.\d+)?(?:MHz|GHz|MT/s|W|mAh)",token,re.I):
            specs.append(word)
        elif (re.fullmatch(r"[A-Z0-9][A-Z0-9./_-]{6,38}",token)
              and sum(x.isdigit() for x in token)>=3 and any(x.isalpha() for x in token)
              and token not in codes):
            identifiers.append(word)
        m = re.fullmatch(r"MADEIN(TAIWAN|CHINA|JAPAN|VIETNAM|GERMANY|USA|MEXICO|INDIA|KOREA|THAILAND|MALAYSIA|ISRAEL|ITALY|CANADA)",token,re.I)
        if m:
            out["made_in"] = m.group(1).upper()
    if specs:
        out["specifications"] = specs
    if identifiers:
        out["unclassified_codes"] = identifiers
    return out

def hints(all_lines):
    # Match a printed standalone word to a domain and a prominent repeated title.
    # These can only be suggestions, never verified model or serial numbers.
    domains, names, titles = set(), {}, {}
    for i,lines in all_lines.items():
        for word,height in lines:
            m = re.fullmatch(r"(?:www\.)?([a-z0-9-]{3,})\.(?:com|net|io|co|org)(?:/.*)?",word,re.I)
            if m:
                domains.add(m[1].upper())
            if word.isalpha():
                names.setdefault(word.upper(),[]).append(i)
            key = re.sub(r"\s+","",word).upper()
            if len(key)>=8 and height>=.030 and key.isalnum() and sum(c.isalpha() for c in key)>=5:
                titles.setdefault(key,{})[i]=word
    result = {}
    brands = domains.intersection(names)
    if len(brands)==1:
        brand=next(iter(brands))
        result["brand"] = (brand,names[brand])
    choices=[v for v in titles.values() if len(v)>1]
    if len(choices)==1:
        title=max(choices[0].values(),key=len)
        # Restore a lost space only where the same word is printed separately.
        prefixes=[key for key in names if len(key)>=5 and title.upper().startswith(key)
                  and title[len(key):len(key)+1].isalpha()]
        if prefixes:
            cut=max(map(len,prefixes))
            title=title[:cut]+" "+title[cut:]
        result["product_name"]=(title,list(choices[0]))
    return result

def shipping(lines):
    text=' '.join(x for x,h in lines).upper()
    if re.search(r'(?:MODEL\s*(?:NAME|NO|#)|P/N|S/N|M/N)',text):
        return False
    return bool(re.search(r'\b(?:UPS|DHL|FEDEX|USPS)\b|UPSWAREHOUSE|משלוח',text)
                and re.search(r'WARE|SHIP TO|TRACKING|CONSIGNEE|WAYBILL|DELIVERY|נמען|שולח',text))
