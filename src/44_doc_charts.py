"""Generate the hand-drawn chart modules (claude.Visualize) for the analysis doc from the analysis table.
Writes outputs/doc_charts/<slug>.jsx, one line each. Rows are computed here from data, never typed."""
import json, os
import pandas as pd

A = pd.read_csv("data/derived/analysis.csv")
M = pd.read_csv("outputs/timeline_monthly.csv")
os.makedirs("outputs/doc_charts", exist_ok=True)


def acts(x):
    return dict(acc=int((x.provider_action == "Accepted").sum()), rej=int((x.provider_action == "Rejected").sum()),
                na=int((x.provider_action == "No action").sum()))


def js(rows):
    return json.dumps(rows, ensure_ascii=False).replace('"', "'")


def stacked(slug, title, sub, rows, label_w=250):
    """Horizontal bars split Accepted (accent) / Rejected (grey) / No action (light grey); count printed in each segment."""
    H = 96 + 38 * len(rows) + 2
    code = (
        "export default () => <claude.Visualize data-claude-component='" + slug + "' sources={{rows:{kind:'data', data:" + js(rows) + "}}}>"
        "{({rows, datum}) => { const x0 = " + str(label_w) + ", y0 = 96, w = 760 - x0 - 60; "
        "const max = Math.max(...rows.map(r => r.acc + r.rej + r.na)); const s = v => v / max * w; "
        "return <svg viewBox='0 0 760 " + str(H) + "' role='img' aria-label='" + title.replace("'", "’") + "' fontSize='12'>"
        "<text data-claude-text-id='title' x='0' y='20' fontSize='15' fontWeight='600' fill='var(--cds-text-primary)'>" + title + "</text>"
        "<text data-claude-text-id='subtitle' x='0' y='42' fill='var(--cds-text-secondary)'>" + sub + "</text>"
        "<g data-claude-anchor='legend' transform='translate(0,58)'><rect width='12' height='12' fill='var(--cds-chart-categorical-1)' fillOpacity='0.6'/><text x='18' y='10' fill='var(--cds-text-secondary)'>Accepted</text>"
        "<rect x='96' width='12' height='12' fill='var(--cds-chart-muted)'/><text x='114' y='10' fill='var(--cds-text-secondary)'>Rejected</text>"
        "<rect x='190' width='12' height='12' fill='var(--cds-chart-muted)' fillOpacity='0.35'/><text x='208' y='10' fill='var(--cds-text-secondary)'>No action</text></g>"
        "<g data-claude-anchor='bars'>{rows.map((r, i) => <g key={r.slug} transform={`translate(0,${y0 + i * 38})`}>"
        "<text x={x0 - 10} y={16} textAnchor='end' fill='var(--cds-text-primary)'>{r.label}</text>"
"<rect x={x0 + s(0)} y={0} width={s(r.acc)} height={24} fill='var(--cds-chart-categorical-1)' fillOpacity='0.6' {...datum(r, 'acc')}><title>{`${r.label}: ${r.acc} accepted`}</title></rect>"
        "{s(r.acc) > 26 ? <text x={x0 + s(0) + s(r.acc) / 2} y={16} textAnchor='middle' fontSize='11' fill='var(--cds-text-primary)' {...datum(r, 'acc')}>{r.acc}</text> : null}"
"<rect x={x0 + s(r.acc)} y={0} width={s(r.rej)} height={24} fill='var(--cds-chart-muted)' fillOpacity='1' {...datum(r, 'rej')}><title>{`${r.label}: ${r.rej} rejected`}</title></rect>"
        "{s(r.rej) > 26 ? <text x={x0 + s(r.acc) + s(r.rej) / 2} y={16} textAnchor='middle' fontSize='11' fill='var(--cds-text-primary)' {...datum(r, 'rej')}>{r.rej}</text> : null}"
"<rect x={x0 + s(r.acc + r.rej)} y={0} width={s(r.na)} height={24} fill='var(--cds-chart-muted)' fillOpacity='0.35' {...datum(r, 'na')}><title>{`${r.label}: ${r.na} no action`}</title></rect>"
        "{s(r.na) > 26 ? <text x={x0 + s(r.acc + r.rej) + s(r.na) / 2} y={16} textAnchor='middle' fontSize='11' fill='var(--cds-text-primary)' {...datum(r, 'na')}>{r.na}</text> : null}"
        "<text x={x0 + s(r.acc + r.rej + r.na) + 8} y={16} fill='var(--cds-text-secondary)' {...datum(r)}>{r.acc + r.rej + r.na}</text></g>)}</g>"
        "</svg>; }}</claude.Visualize>;")
    open(f"outputs/doc_charts/{slug}.jsx", "w").write(code)


# 1 wrong patient
lab = {"different_patient": ("Different patient (name and DOB differ)", "different"),
       "namesake_different_dob": ("Same name, different DOB and MRN", "namesake")}
rows = [dict(label=lab[g][0], slug=lab[g][1], **acts(A[A.identity_check == g])) for g in lab]
stacked("wrong-patient", "24 cards were about someone else; 5 HF codes went into the wrong chart",
        "Cards whose document describes a different patient, by how the mismatch shows, and what providers did", rows, 270)

# 2 not echo
names = {"nephrology_consult": "Nephrology consult note", "cardiology_consult": "Cardiology consult note",
         "insurance_questionnaire": "Insurance questionnaire", "home_health_form": "Home health intake form",
         "preop_assessment": "Pre-operative risk assessment", "stress_echo": "Stress echo (not a resting echo)"}
ne = A[A.primary_cause.str.startswith("2")]
rows = [dict(label=names[t], slug=t, **acts(ne[ne.doc_type == t])) for t in ne.doc_type.value_counts().index]
stacked("not-echo", "87 documents that are not resting echo reports got echo cards; none was accepted",
        "Cards whose primary cause is the classifier, by document type and provider action", rows)

# 3 stage under the 2026 definition
st = [("stage_C", "Stage C (HF documented)"), ("stage_B_only", "Stage B only (pre-HF)"),
      ("no_cardiac_abnormality", "No cardiac abnormality"), ("not_echo_no_hf_evidence", "Not echo, no HF evidence")]
rows = [dict(label=l, slug=s, **acts(A[A.stage_2026 == s])) for s, l in st]
stacked("stage-2026", "Every accepted card is stage C; the other 680 cards were never accepted",
        "Cards by the HF stage their own document supports (2026 Universal Definition), and provider action", rows)

# 4 justified: HF type named in the document
j = A[A.primary_cause.str.startswith("5")]
rows = [dict(label="Document does not name the HF type", slug="type-not-named", **acts(j[j.hf_type_stated_in_doc == False])),
        dict(label="Document names the HF type", slug="type-named", **acts(j[j.hf_type_stated_in_doc == True]))]
stacked("justified-type", "Justified cards fail only when the document already names the HF type",
        "Justified cards (stage C documented). 103 of 103 rejections say “More specific diagnosis available”", rows, 270)

# 5 rule precision: valid vs not a finding, per rule
rows = []
for r, name in [("R1", "R1 · EF below 50"), ("R2", "R2 · “heart failure” mention"), ("R3", "R3 · dysfunction mention")]:
    f = A[A[f"{r}_fired"] == True]
    rows.append(dict(rule=name, slug=r.lower(), valid=int(f[f"{r}_spurious_reason"].isna().sum()), fired=len(f)))
code = (
    "export default () => <claude.Visualize data-claude-component='rule-precision' sources={{rows:{kind:'data', data:" + js(rows) + "}}}>"
    "{({rows, datum}) => { const x0 = 220, y0 = 80, w = 390; const max = Math.max(...rows.map(r => r.fired)); const s = v => v / max * w; "
    "return <svg viewBox='0 0 760 220' role='img' aria-label='Rule precision' fontSize='12'>"
    "<text data-claude-text-id='title' x='0' y='20' fontSize='15' fontWeight='600' fill='var(--cds-text-primary)'>Most rule triggers are not findings: R3 is right 1 time in 10</text>"
    "<text data-claude-text-id='subtitle' x='0' y='42' fill='var(--cds-text-secondary)'>Documents where each rule fired; blue = the trigger is a real finding for this patient (precision printed at the end)</text>"
    "<g data-claude-anchor='bars'>{rows.map((r, i) => <g key={r.slug} transform={`translate(0,${y0 + i * 44})`}>"
    "<text x={x0 - 10} y={17} textAnchor='end' fill='var(--cds-text-primary)'>{r.rule}</text>"
    "<rect x={x0} y={0} width={s(r.fired)} height={26} fill='var(--cds-chart-muted)' fillOpacity='0.45' {...datum(r, 'fired')}><title>{`${r.rule}: fired on ${r.fired} documents`}</title></rect>"
    "<rect x={x0} y={0} width={s(r.valid)} height={26} fill='var(--cds-chart-categorical-1)' {...datum(r, 'valid')}><title>{`${r.rule}: ${r.valid} real findings`}</title></rect>"
    "<text x={x0 + s(r.valid) + 6} y={17} fill='var(--cds-text-primary)' {...datum(r, 'valid')}>{r.valid}</text>"
    "<text x={x0 + s(r.fired) + 8} y={17} fill='var(--cds-text-secondary)' {...datum(r)}>{`${r.fired} fired · ${Math.round(r.valid / r.fired * 100)}%`}</text></g>)}</g>"
    "</svg>; }}</claude.Visualize>;")
open("outputs/doc_charts/rule-precision.jsx", "w").write(code)

# 6 no action share by cause
short = {"1": "1 Wrong patient", "2": "2 Not echo", "3": "3 Rules on non-finding text", "4": "4 Pre-HF called HF", "5": "5 Justified"}
rows = []
for c in sorted(A.primary_cause.unique()):
    x = A[A.primary_cause == c]
    rows.append(dict(cause=short[c[0]], slug=f"cause-{c[0]}", no_action=int((x.provider_action == "No action").sum()), cards=len(x)))
overall = dict(no_action=int((A.provider_action == "No action").sum()), cards=len(A))
code = (
    "export default () => <claude.Visualize data-claude-component='no-action-by-cause' sources={{rows:{kind:'data', data:" + js(rows) + "}, all:{kind:'data', data:[" + js(overall) + "]}}}>"
    "{({rows, all, datum}) => { const x0 = 200, y0 = 70, w = 480; const s = p => p / 0.5 * w; const tot = all.at(0); const ref = tot.no_action / tot.cards; "
    "return <svg viewBox='0 0 760 " + str(70 + 34 * len(rows) + 36) + "' role='img' aria-label='No action share by cause' fontSize='12'>"
    "<text data-claude-text-id='title' x='0' y='20' fontSize='15' fontWeight='600' fill='var(--cds-text-primary)'>No action is about 30% whatever the card's quality</text>"
    "<text data-claude-text-id='subtitle' x='0' y='42' fill='var(--cds-text-secondary)'>Share of cards left without action, by primary cause; dashed line = all cards</text>"
    "<g data-claude-anchor='bars'>{rows.map((r, i) => <g key={r.slug} transform={`translate(0,${y0 + i * 34})`}>"
    "<text x={x0 - 10} y={15} textAnchor='end' fill='var(--cds-text-primary)'>{r.cause}</text>"
    "<rect x={x0} y={0} width={s(r.no_action / r.cards)} height={22} fill='var(--cds-chart-muted)' {...datum(r, 'no_action')}><title>{`${r.cause}: ${r.no_action} of ${r.cards} cards`}</title></rect>"
    "<text x={x0 + s(r.no_action / r.cards) + 6} y={15} fill='var(--cds-text-primary)' {...datum(r, 'no_action')}>{`${Math.round(r.no_action / r.cards * 100)}%`}</text></g>)}</g>"
    "<g data-claude-anchor='reference'><line x1={x0 + s(ref)} x2={x0 + s(ref)} y1={y0 - 8} y2={y0 + rows.length * 34} stroke='var(--cds-chart-reference)' strokeDasharray='4 3'/>"
    "<text x={x0 + s(ref)} y={y0 + rows.length * 34 + 16} textAnchor='middle' fill='var(--cds-text-secondary)' {...datum(tot)}>{`all cards ${Math.round(ref * 100)}%`}</text></g>"
    "</svg>; }}</claude.Visualize>;")
open("outputs/doc_charts/no-action-by-cause.jsx", "w").write(code)

# 7 timeline: monthly acceptance among acted + no-action share, with the change log
rows = [dict(month=m.month, cards=int(m.cards), acc=int(m.accepted), rej=int(m.rejected), na=int(m.no_action),
             dec=int(m.decimal_ef), rng=int(m.range_low_end)) for m in M.itertuples()]
events = [dict(date="2026-10", slug="v23", label="v2.3 monitoring + no_action on expiry (14 Oct)")]
code = (
    "export default () => <claude.Visualize data-claude-component='timeline' sources={{rows:{kind:'data', data:" + js(rows) + "}, events:{kind:'data', data:" + js(events) + "}}}>"
    "{({rows, events, datum}) => { const x0 = 56, y0 = 90, w = 540, h = 220; const step = w / (rows.length - 1); const x = i => x0 + i * step; const y = p => y0 + h - p / 0.6 * h; "
    "const acc = r => r.acc / (r.acc + r.rej); const na = r => r.na / r.cards; "
    "const path = f => rows.map((r, i) => `${i ? 'L' : 'M'}${x(i)},${y(f(r))}`).join(' '); "
    "const tot = rows.reduce((a, r) => ({acc: a.acc + r.acc, rej: a.rej + r.rej}), {acc: 0, rej: 0}); const mean = tot.acc / (tot.acc + tot.rej); "
    "return <svg viewBox='0 0 760 404' role='img' aria-label='Acceptance by month' fontSize='12'>"
    "<text data-claude-text-id='title' x='0' y='20' fontSize='15' fontWeight='600' fill='var(--cds-text-primary)'>Acceptance stayed flat for 18 months; no change in the window moved it</text>"
    "<text data-claude-text-id='subtitle' x='0' y='42' fill='var(--cds-text-secondary)'>By month of recommendation. Blue: accepted among acted-on cards. Grey: share of cards with no action.</text>"
    "<text data-claude-text-id='subtitle2' x='0' y='60' fill='var(--cds-text-secondary)'>v1.3 (decimal and range EF parsing, 2 Jun 2025) went live before the first card; its errors appear in every quarter.</text>"
    "<g data-claude-anchor='y-axis'>{[0, 0.2, 0.4, 0.6].map(t => <g key={t}><line x1={x0} x2={x0 + w} y1={y(t)} y2={y(t)} stroke='var(--cds-chart-grid)'/><text x={x0 - 8} y={y(t) + 4} textAnchor='end' fill='var(--cds-text-secondary)'>{`${t * 100}%`}</text></g>)}</g>"
    "<g data-claude-anchor='target'><line x1={x0} x2={x0 + w} y1={y(0.6)} y2={y(0.6)} stroke='var(--cds-chart-reference)' strokeDasharray='4 3'/><text data-claude-text-id='target-label' x={x0 + 6} y={y(0.6) - 6} fill='var(--cds-text-secondary)'>target 60%</text></g>"
    "<g data-claude-anchor='events'>{events.map(e => { const i = rows.findIndex(r => r.month === e.date); return <g key={e.slug}><line x1={x(i)} x2={x(i)} y1={y0 + 10} y2={y0 + h} stroke='var(--cds-chart-reference)' strokeDasharray='2 3'/><text x={x(i) - 6} y={y0 + 22} textAnchor='end' fill='var(--cds-text-secondary)' {...datum(e)}>{e.label}</text></g>; })}</g>"
    "<g data-claude-anchor='series-no-action'><path d={path(na)} fill='none' stroke='var(--cds-chart-muted)' strokeWidth='2'/>{rows.map((r, i) => <circle key={r.month} cx={x(i)} cy={y(na(r))} r='3' fill='var(--cds-chart-muted)' {...datum(r, 'na')}><title>{`${r.month}: no action ${r.na} of ${r.cards}`}</title></circle>)}"
    "<text x={x0 + w + 6} y={y(na(rows.at(-1))) + 4} fill='var(--cds-text-secondary)'>no action</text></g>"
    "<g data-claude-anchor='series-acceptance'><path d={path(acc)} fill='none' stroke='var(--cds-chart-categorical-1)' strokeWidth='2.5'/>{rows.map((r, i) => <circle key={r.month} cx={x(i)} cy={y(acc(r))} r='3.5' fill='var(--cds-chart-categorical-1)' {...datum(r, 'acc')}><title>{`${r.month}: accepted ${r.acc} of ${r.acc + r.rej} acted on (${Math.round(acc(r) * 100)}%)`}</title></circle>)}"
    "<text x={x0 + w + 6} y={y(acc(rows.at(-1))) + 4} fill='var(--cds-chart-categorical-1)' {...datum(tot)}>{`accepted (${Math.round(mean * 100)}% overall)`}</text></g>"
    "<g data-claude-anchor='x-axis'>{rows.map((r, i) => i % 3 === 0 ? <text key={r.month} x={x(i)} y={y0 + h + 18} textAnchor='middle' fill='var(--cds-text-secondary)'>{r.month}</text> : null)}</g>"
    "<g data-claude-anchor='parse-errors'>{rows.map((r, i) => <rect key={r.month} x={x(i) - 5} y={y0 + h + 62 - (r.dec + r.rng) * 5} width='10' height={(r.dec + r.rng) * 5} fill='var(--cds-chart-muted)' {...datum(r, 'dec')}><title>{`${r.month}: ${r.dec} decimal EF, ${r.rng} range low end`}</title></rect>)}"
    "<text data-claude-text-id='parse-label' x={x0} y={y0 + h + 80} fill='var(--cds-text-secondary)'>Cards from v1.3 parsing (decimal EF or the low end of a range), per month</text></g>"
    "</svg>; }}</claude.Visualize>;")
open("outputs/doc_charts/timeline.jsx", "w").write(code)
print(sorted(os.listdir("outputs/doc_charts")))
