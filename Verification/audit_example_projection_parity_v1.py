#!/usr/bin/env python3
"""Read-only parity of explicit Universal lexical example projections; not linguistic QA."""
import argparse, csv, hashlib, io, json, zipfile
from collections import Counter
from pathlib import Path

LANG = {'fa':'fa','fa-ir':'fa','en':'en','en-us':'en','en-gb':'en'}

def translations(example):
    data=example.get('translations')
    if isinstance(data,dict): pairs=data.items()
    elif isinstance(data,list): pairs=[(x['lang'],x['text']) for x in data]
    else: raise ValueError('unsupported translations')
    out={}
    for key,value in pairs:
        lang=LANG.get(key.lower())
        if lang is None: continue
        if lang in out or not isinstance(value,str) or not value.strip():
            raise ValueError('duplicate or empty translation '+lang)
        out[lang]=value
    if set(out)!={'fa','en'}: raise ValueError('missing fa/en')
    return out

def index(examples):
    if not isinstance(examples,list) or not examples: raise ValueError('unsupported/empty examples')
    out={}
    for e in examples:
        eid=e.get('id') or e.get('example_id')
        de=e.get('text') if 'text' in e else e.get('text_de')
        if not isinstance(eid,str) or not eid or eid in out or not isinstance(de,str) or not de.strip():
            raise ValueError('missing/duplicate example ID or German text')
        out[eid]=(de,translations(e))
    return out

def inspect_row(row):
    primary=index(json.loads(row['examples']))
    cf=json.loads(row['custom_fields'])
    unit=cf.get('canonical_unit')
    if isinstance(unit,str): unit=json.loads(unit)
    views={'presentation_examples':cf.get('presentation_examples'),'canonical_examples':cf.get('canonical_examples'), 'canonical_unit.examples':unit.get('examples') if isinstance(unit,dict) else None}
    issues=[]; compared=0
    for view,examples in views.items():
        if examples is None or examples==[]: continue
        try: other=index(examples)
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            issues.append({'view':view,'kind':'unsupported_projection','reason':str(e)}); continue
        compared+=1
        if list(primary)!=list(other): issues.append({'view':view,'kind':'example_id_order_mismatch','primary':list(primary),'projection':list(other)});continue
        for eid,(de,tr) in primary.items():
            ode,otr=other[eid]
            if de!=ode: issues.append({'view':view,'kind':'german_mismatch','example':eid,'primary':de,'projection':ode})
            for lang in ('fa','en'):
                if tr[lang]!=otr[lang]: issues.append({'view':view,'kind':'translation_mismatch','example':eid,'lang':lang,'primary':tr[lang],'projection':otr[lang]})
    return compared,issues

def audit(raw):
    csv.field_size_limit(100_000_000)
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter='\t'); required={'id','examples','custom_fields'}
    if not required.issubset(reader.fieldnames or []): raise ValueError('not a supported Universal TSV')
    cards=0; compared=0; failures=[]; no_views=0; ids=set()
    for row in reader:
        cards+=1; card=row.get('id')
        if not card or card in ids or None in row or any(v is None for v in row.values()): raise ValueError('invalid card row or duplicate ID')
        ids.add(card)
        try: n,issues=inspect_row(row)
        except (ValueError,TypeError,KeyError,AttributeError) as e: n=0;issues=[{'kind':'unsupported_primary_or_custom_fields','reason':str(e)}]
        compared+=n;no_views+=n==0
        failures.extend(dict(card=card,**x) for x in issues)
    return {'scope':'explicit Universal TSV example projection parity, exact ID/order/text and fa/en; absent optional sidecars not verified; no linguistic/runtime acceptance', 'tsv_sha256':hashlib.sha256(raw).hexdigest(),'cards':cards,'compared_views':compared,'cards_without_compared_views':no_views,'affected_cards':len({x['card'] for x in failures}),'issues':failures,'issue_counts':dict(Counter(x['kind'] for x in failures))}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('--member');p.add_argument('--report',type=Path);a=p.parse_args()
    if a.member:
        with zipfile.ZipFile(a.input) as z: raw=z.read(a.member)
    else: raw=a.input.read_bytes()
    r=audit(raw);s=json.dumps(r,ensure_ascii=False,indent=2)+'\n'
    if a.report: a.report.write_text(s,encoding='utf-8')
    else: print(s)
    return 1 if r['issues'] or not r['cards'] or r['cards_without_compared_views'] else 0
if __name__=='__main__': raise SystemExit(main())
