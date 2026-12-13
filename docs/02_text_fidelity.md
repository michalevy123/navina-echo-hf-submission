# Text fidelity: does the exported text represent the documents correctly?

**Verdict: yes.** Each document's exported text holds every word of its content, in reading order, with tables kept row by row and checkbox states kept. Four things are lost, listed at the end of this note; none of them changes what a document says.

## What was compared (all 1,000 documents)
| Version | How it was made |
|---|---|
| **Browser** (reference) | Each document's HTML, with its facility stylesheet, rendered in headless Chrome; `document.body.innerText` taken after layout |
| **Official export** | The assignment page's own `htmlToText` (copied verbatim into `src/htmlToText_official.js`), which produces `echo-hf-documents.jsonl` / `.txt` |
| **Ours** | The Python conversion used as LLM input (`data/raw/documents.jsonl`) |

Scripts: `src/05_text_fidelity_render.py`, `src/06_text_fidelity_compare.py`. Output: `data/derived/text_fidelity/`.

## Results
| Check | Official export | Ours |
|---|---|---|
| Words in the browser text but missing (case-insensitive) | 9–10 per document, all from the footer line ("<facility> · Confidential health information · Document DOC-…"), which the export removes (`.foot`) | **0** |
| Words not in the browser text (glued or invented words) | **0** | 5–7 per document: the HTML `<title>` (e.g. "Transthoracic Echocardiogram Report - DOC-…") and the footer |
| Word-order agreement with the browser | 0.995–0.996 once the footer is set aside | 0.993–0.996 |

Layout audit of the HTML: no grid, float, absolute positioning or multi-column CSS in any document, so DOM order is reading order. Flex appears in the stylesheets but is used by no document. No form inputs, images, SVG, canvas, hidden elements or CSS-generated text. Checkboxes are glyphs (☐ ☑) in 32 documents, so their state is kept in the text.

## Visual check
Screenshots of 11 documents, one per facility template plus forms, a merged-cell table and the first document, are in `data/derived/text_fidelity/shots/`. Three were read side by side with the official text: DOC-5CAC52 (TTE), DOC-1B4127 (insurance form), DOC-59A078 (stress echo with a merged-cell table). Content, order and table rows match.

## What is lost (none changes the clinical content)
1. **Numbering of ordered lists**: the Impression's "1. 2. 3." becomes "- ". The order is kept, the numbers are not.
2. **Emphasis and case**: bold labels and CSS upper-casing of headings.
3. **Merged table cells**: a value spanning two columns (e.g. "Exercise time | 8 min 45 sec" under Rest and Peak) reads as if it belongs to the first column only. 6 documents have merged cells.
4. **Footer** (official export only): facility name and document ID.

## How this differs from production
Production reads PDFs through the text layer or OCR and drops form controls (design doc 3.2). So the text the rules ran on had **no checkbox state** ("☐ Heart failure" became "Heart failure"), and may contain OCR errors that cannot be seen here. This analysis therefore sees the documents more cleanly than production did.
