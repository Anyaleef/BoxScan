"""Checks that can also run on saved 1.3 records. Never auto-approve a draft."""
import re

def tidy(d):
    ev=d.get("evidence_by_image",{})
    warnings=d.setdefault("review",[])
    def accepted(k,v):
        d[k]=v
        warnings[:]=[w for w in warnings if not w.startswith("Check "+k+":")]
    names=list(ev.get("product_name",{}))
    if not d.get("product_name") and len(names)==2:
        short,long=sorted(names,key=len)
        if re.sub(r"\s+(fan|microphone|headset|keyboard|mouse|memory kit)$","",long,flags=re.I).casefold()==short.casefold():
            accepted("product_name",long)
    models=list(ev.get("model_number",{}))
    if not d.get("model_number") and len(models)==2:
        short,long=sorted(models,key=len)
        match=re.fullmatch(r"(.+?)\s*\(([^()]+)\)",long)
        if match and match[2].casefold()==short.casefold() and any(m.casefold().replace(" ","")==match[1].casefold().replace(" ","") for m in names):
            accepted("model_number",short)
    if str(d.get("color")).casefold() in ('rgb','argb','rgb lighting','addressable rgb'):
        d['color']=None
        warnings.append("RGB describes lighting. Verify housing color.")
    if d.get("brand") and d.get("model_number") and str(d.get("product_name")).casefold()==(d["brand"]+" "+d["model_number"]).casefold():
        d["model_number"]=None
        warnings.append("Only a product name was found. Check model code.")
    keep=[]
    for v in d.get("unclassified_codes",[]):
        if re.fullmatch(r'[A-Za-z0-9._/-]{5,}',v) and any(c.isdigit() for c in v):
            if not v.isdigit() or any(x.get('value')==v and not x.get('role') for x in d.get('decoded_codes',[])):
                keep.append(v)
    d['unclassified_codes']=keep
    for w in list(warnings):
        if w.startswith('Unverified ') and any(x.isdigit() and len(x)>=5 for x in re.findall(r'\d+',w)) and re.search(r': \d+\.',w):
            warnings.remove(w)
    if d.get('printed_code_candidates'):
        warnings[:]=[w for w in warnings if not w.startswith("No codes decoded.")]
        warnings.append("Verify OCR barcode digits before using them.")
    d['review']=list(dict.fromkeys(warnings))
    return d
