import json,re,pandas as pd,collections
r=pd.read_csv('data/raw/recommendations.csv').set_index('doc_id')
D={json.loads(l)['doc_id']:json.loads(l)['text'] for l in open('data/raw/documents.jsonl')}
titles=collections.Counter(t.split('\n')[0].split(' - ')[0] for t in D.values())
print(titles.most_common(40))
rows=[]
for d,t in D.items():
    row=r.loc[d]
    title=t.split('\n')[0].split(' - ')[0]
    m=re.search(r'Patient Name:\s*\|?\s*([^|\n]+)',t)
    nm=m.group(1).strip() if m else None
    last=row.patient_name.split(',')[0].strip().upper()
    efs=re.findall(r'(?:LVEF|EF|ejection fraction)[^\n]{0,40}?(\d+(?:\.\d+)?)\s*(%?)',t,flags=re.I)
    dec=[float(v) for v,p in efs if float(v)<1]
    pct=[float(v) for v,p in efs if float(v)>=1]
    rows.append(dict(doc_id=d,title=title,name_in_doc=nm,name_match=(nm is not None and last in nm.upper()),
        n_pages_marker=t.lower().count('page '),dec_ef=bool(dec),min_pct=min(pct) if pct else None,
        neg_hf=bool(re.search(r'(no|without|negative for|rule out|r/o)[^.\n]{0,30}heart failure',t,re.I)),
        hx=bool(re.search(r'history of[^.\n]{0,40}heart failure',t,re.I)),
        action=row.provider_action,rule=row.logic_triggered,reason=row.rejection_reason))
x=pd.DataFrame(rows); x.to_csv('data/derived/recon.csv',index=False)
print(x.name_in_doc.isna().sum(),'docs without Patient Name field')
print(pd.crosstab(x.name_match,x.action))
print(pd.crosstab(x.dec_ef,x.action))
print(pd.crosstab(x.neg_hf,x.action)); print(pd.crosstab(x.hx,x.action))
print(pd.crosstab(x.title.where(x.title.isin(x.title.value_counts().index[:12]),'other'),x.action))
