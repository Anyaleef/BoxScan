"""BoxScan 1.7. Always retain independent barcode and OCR results."""
import json
import sys
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageOps
import zxingcpp
import localocr
from reconcile import check
from vision import FIELDS, LISTS, extract

def read_codes(im):
    # Resample small photos for the decoder only. Never edit the source file.
    found = set()
    gray = im.convert("L")
    for factor in (1, 2, 3):
        if factor > 1 and max(im.size) * factor > 4500:
            continue
        frame = gray if factor == 1 else gray.resize((gray.width*factor, gray.height*factor))
        for code in zxingcpp.read_barcodes(frame):
            if code.valid:
                found.add((str(code.format), code.text))
    return sorted(found)

def scan(paths, progress=None):
    """Report each completed attempt, including failures, before starting the next."""
    def images():
        for i,path in enumerate(paths,1):
            yield i,path
            if progress:
                progress(i,len(paths),diagnostics[-1].get("status","done"))

    codes, fields, warnings = {}, {k:{} for k in FIELDS + LISTS}, []
    diagnostics, all_lines, recovered = [], {}, {}
    def add(key,value,idx):
        for existing in fields[key]:
            if "".join(existing.split()).casefold()=="".join(value.split()).casefold():
                value=existing
                break
        refs = fields[key].setdefault(value, [])
        if idx not in refs:
            refs.append(idx)
    for i, path in images():
        print(f"[{i}/{len(paths)}] {path.name}", flush=True)
        report = {"image":i}
        diagnostics.append(report)
        try:
            with Image.open(path) as raw:
                im = ImageOps.exif_transpose(raw).convert("RGB")
        except Exception as exc:
            report["status"]="unreadable"
            warnings.append(f"Image {i} could not be opened: {exc}")
            continue
        try:
            decoded=read_codes(im)
        except Exception as exc:
            decoded=[]
            report["decoder_error"]=type(exc).__name__
            warnings.append(f"Image {i}: barcode reader failed. Check printed codes.")
        for kind, value in decoded:
            codes.setdefault((kind,value), []).append(i)

        print("  Local OCR...", flush=True)
        try:
            lines = localocr.read(im)
        except Exception as exc:
            lines = []
            report["ocr_error"] = str(exc)[:200]
            warnings.append(f"Image {i}: local OCR unavailable. See diagnostics.")
        if localocr.shipping(lines):
            for key in list(codes):
                if i in codes[key]: codes[key].remove(i)
                if not codes[key]: del codes[key]
            report["status"]="shipping label skipped"
            warnings.append(f"Image {i}: shipping label excluded from fields. Photo still saved and synced on approval. Use /cancel and resend without it to exclude the photo.")
            continue
        all_lines[i] = lines
        text = [s for s,h in lines]
        report["ocr_lines"] = len(lines)
        try:
            rows, attempts = extract(im,text,i==len(paths))
        except Exception as exc:
            rows, attempts = [],[{"error":type(exc).__name__}]
        report["attempts"] = attempts
        if not any(k!="review" for row in rows for k in row):
            if not (text or decoded):
                report["status"]="unreadable"
                warnings.append(f"Image {i}: no details recovered.")
            else:
                report["status"]="OCR or codes only"
        if attempts and all(a.get("error") for a in attempts):
            warnings.append("Vision unavailable for some photos. Check Ollama and review OCR results.")
        elif any(a.get("fields") and not a.get("complete_object") for a in attempts):
            warnings.append(f"Image {i}: retained complete fields from a partial answer. Verify values.")
        for row in rows:
            for key,val in row.items():
                for v in (val if key in LISTS else [val]):
                    add(key,v,i)
        recovered[i] = localocr.recover(lines,{v for _,v in codes})
    # Keep OCR suggestions separate from model values. Fill gaps, do not replace conflicts.
    fallback = set()
    for key,(value,ids) in localocr.hints(all_lines).items():
        if not fields[key]:
            for i in ids:
                add(key,value,i)
            fallback.add(key)
    for key in ("specifications","unclassified_codes","made_in"):
        if fields[key] and key!="unclassified_codes":
            continue
        for i,row in recovered.items():
            if key not in row:
                continue
            for v in (row[key] if key in LISTS else [row[key]]):
                if key=="unclassified_codes" and any(v in fields[k] for k in ("sku","part_number","serial_number","model_number")):
                    continue
                add(key,v,i)
                fallback.add(key)
    if fallback:
        warnings.append("Verify OCR suggestions: "+", ".join(sorted(fallback)))
    table,printed,sold=check(fields,all_lines,codes,add,warnings)
    item = {"ocr_specification_tables":table, "printed_code_candidates":printed, "status":"pending_review", "images":[p.name for p in paths]}
    for key in FIELDS:
        item[key] = next(iter(fields[key])) if len(fields[key]) == 1 else None
        if len(fields[key]) > 1:
            warnings.append(f"Check {key}: {list(fields[key])}")
    for key in LISTS:
        item[key] = list(fields[key])
    item["decoded_codes"] = []
    for (kind, value), refs in codes.items():
        entry = {"format":kind, "value":value, "images":refs}
        if kind == "EAN-13" and len(value)==13 and value.startswith("0"):
            entry["upc_a_equivalent"] = value[1:]
        if value in sold:
            entry["role"]="Sold-To"
        item["decoded_codes"].append(entry)
    if not codes:
        warnings.append("No codes decoded. Check the label and try a close-up if needed.")
    item["review"].extend(warnings)
    item["evidence_by_image"] = {k:v for k,v in fields.items() if v}
    item["diagnostics"] = diagnostics
    item["ocr_candidates"] = recovered
    if any(not any(a.get("fields") and a.get("complete_object") for a in d.get("attempts",[])) for d in diagnostics):
        item["ocr_lines_by_image"] = {i:[s for s,h in lines] for i,lines in all_lines.items()}
    from normalize import tidy
    from reconcile import resolve
    return resolve(tidy(item),all_lines,codes)

def main():
    from picker import select_photos
    print("BoxScan 1.7 | Local Windows edition", flush=True)
    paths = select_photos(sys.argv[1:])
    if not paths:
        return
    item = scan(paths)
    directory = Path(__file__).resolve().parent / "Results"
    directory.mkdir(exist_ok=True)
    target = directory / datetime.now().strftime("Box_%Y%m%d_%H%M%S_%f.json")
    with target.open("x", encoding="utf-8") as out:
        json.dump(item, out, ensure_ascii=False, indent=2)
    print("Saved:", target)
    for message in item["review"]:
        print("Review:", message)
    if sys.platform == "win32":
        import subprocess
        subprocess.Popen(["notepad.exe", str(target)])

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
