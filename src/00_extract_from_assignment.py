import re,json,sys,html
s=open(sys.argv[1],encoding='utf-8').read()
sc=s[146332:]
dec=json.JSONDecoder()
def grab(name):
    i=sc.find(name)
    j=sc.find('=',i)+1
    while sc[j]==' ': j+=1
    return dec.raw_decode(sc[j:])[0]
rows=grab('const ROWS'); pack=grab('const DOC_PACK')
i=sc.find('RUBRIC'); print(sc[i:i+1000])
json.dump(rows,open('data/raw/recommendations.json','w'),indent=1)
import csv
w=csv.DictWriter(open('data/raw/recommendations.csv','w',newline=''),fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows), rows[0])
print(pack.keys(), len(pack['docs']), len(pack['styles']))
k=list(pack['docs'])[0]; print(k, list(pack['docs'][k].keys()))
from html.parser import HTMLParser
def totext(h):
    h=re.sub(r'<(script|style)[^>]*>.*?</\1>','',h,flags=re.S)
    h=re.sub(r'<(br|/p|/div|/tr|/li|/h\d|/table)[^>]*>','\n',h,flags=re.I)
    h=re.sub(r'</t[dh]>',' | ',h,flags=re.I)
    h=re.sub(r'<[^>]+>','',h); h=html.unescape(h)
    return re.sub(r'\n\s*\n+','\n',re.sub(r'[ \t]+',' ',h)).strip()
with open('data/raw/documents.jsonl','w') as f:
    for d,v in pack['docs'].items():
        f.write(json.dumps({'doc_id':d,'text':totext(v['h'])})+'\n')
    import os
os.makedirs('data/raw/docs_html',exist_ok=True)
for d,v in pack['docs'].items():
    open(f'data/raw/docs_html/{d}.html','w').write(v['h'].replace('</head>',pack['styles'][v['s']]+'</head>'))
