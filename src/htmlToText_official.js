// Verbatim copy of the assignment page's export function (echo-hf-documents.jsonl / .txt)
function htmlToText(html) {
  const d = new DOMParser().parseFromString(html, "text/html");
  d.querySelectorAll("style, script, .foot").forEach(n => n.remove());
  const out = [];
  const BLOCK = /^(P|DIV|H1|H2|H3|H4|LI|TR|TABLE|UL|OL|BR)$/;
  (function walk(n) {
    for (const c of n.childNodes) {
      if (c.nodeType === 3) { out.push(c.nodeValue.replace(/\s+/g, " ")); continue; }
      if (c.nodeType !== 1) continue;
      if (c.tagName === "TD" || c.tagName === "TH") { walk(c); out.push(" | "); continue; }
      if (c.tagName === "LI") out.push("\n- ");
      walk(c);
      if (BLOCK.test(c.tagName)) out.push("\n");
    }
  })(d.body);
  return out.join("").replace(/ \| \n/g, "\n").split("\n").map(l => l.trim()).join("\n").replace(/\n{3,}/g, "\n\n").trim();
}
