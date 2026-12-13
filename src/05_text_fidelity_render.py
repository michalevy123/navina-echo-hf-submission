"""Render every document in headless Chrome and record three texts per document:
- official: the assignment page's own export (htmlToText, copied verbatim into src/htmlToText_official.js)
- browser:  document.body.innerText after layout (what a reader sees, in reading order)
- ours:     the conversion used for the LLM run (data/raw/documents.jsonl)
Writes data/derived/text_fidelity/texts.jsonl
"""
import json, sys
from playwright.sync_api import sync_playwright

s = open("data/raw/assignment.html", encoding="utf-8").read()
sc = s[s.find("const DOC_PACK"):]
pack = json.JSONDecoder().raw_decode(sc[sc.find("=") + 1:].lstrip())[0]
fn = open("src/htmlToText_official.js").read()
ours = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
out = open("data/derived/text_fidelity/texts.jsonl", "w")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 900, "height": 1200})
    pg.add_init_script(fn + "\nwindow.htmlToText = htmlToText;")
    pg.set_content("<html><body></body></html>")
    pg.evaluate(fn + "\nwindow.htmlToText = htmlToText;")
    for i, (d, v) in enumerate(sorted(pack["docs"].items())):
        html = v["h"].replace("</head>", pack["styles"][v["s"]] + "</head>")
        official = pg.evaluate("h => window.htmlToText(h)", html)
        pg.set_content(html)
        browser = pg.evaluate("() => document.body.innerText")
        out.write(json.dumps({"doc_id": d, "official": official, "browser": browser, "ours": ours[d]}) + "\n")
        if i % 200 == 0:
            print(i, flush=True)
            pg.evaluate(fn + "\nwindow.htmlToText = htmlToText;")
    b.close()
print("done")
