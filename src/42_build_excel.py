"""Build outputs/echo_hf_extracted_table.xlsx: one row per card, classified by primary cause and by every
issue in the register, with live summary sheets (COUNTIFS formulas over the Cards sheet)."""
import csv
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

A = pd.read_csv("data/derived/analysis.csv").merge(pd.read_csv("data/derived/issue_tags.csv"), on="doc_id")
R = pd.read_csv("data/raw/recommendations.csv")[["doc_id", "patient_name", "doc_date", "recommendation_date"]]
A = A.merge(R, on="doc_id")
REG = list(csv.reader(open("docs/issues_register.csv")))[1:]

F = Font(name="Arial", size=10); FB = Font(name="Arial", size=10, bold=True); FT = Font(name="Arial", size=13, bold=True)
HEAD = PatternFill("solid", fgColor="E8EDF5")
wb = Workbook()

# --- README
ws = wb.active; ws.title = "README"
lines = [
    ("Echo HF suggestions: extracted table and failure classification", FT),
    ("One row per suggestion (1,000). Built from the recommendations table, the v1 rule replay and an LLM extraction (Claude Sonnet 5.5, prompt v1).", F),
    ("Decisions (identity, 2026 stage, rule validity, primary cause, issue tags) are computed in code from the extracted facts: src/30, src/41.", F),
    ("", F),
    ("Sheets", FB),
    ("Cards: one row per card. primary_cause = the single first failure point in pipeline order. issue_ids = every register issue present on the card (a card can carry several).", F),
    ("Issues: the register's issues with live counts from the Cards sheet (COUNTIFS).", F),
    ("Cause x action: cards by primary cause and provider action (live counts).", F),
    ("", F),
    ("Counting note", FB),
    ("Issue counts here include every card where the issue is present. The analysis document's cause breakdown counts each card once, by primary cause, so issue counts can be larger.", F),
    ("", F),
    ("Status", FB),
    ("Working draft: the LLM extraction is checked in code and against a second model; it awaits the blind clinical labels (80-document sample).", F),
    ("Clinical thresholds (provisional): reduced LVEF < 50%; diastolic dysfunction grade II or higher counts as a functional abnormality.", F),
    ("Data: synthetic, provided by Navina. Documents were supplied as HTML renderings, not the original PDFs.", F),
]
for i, (t, f) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = f; c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 130

# --- Cards
cols = [("doc_id", "Doc ID", 13), ("patient_id", "Patient ID", 11), ("rule_label", "Rule label (v1)", 26),
        ("provider_action", "Provider action", 13), ("rejection_reason", "Rejection reason", 30),
        ("primary_cause", "Primary cause", 44), ("issue_ids", "Issue IDs", 26), ("stage_2026", "Stage (2026 definition, from document)", 24),
        ("identity_check", "Identity check", 24), ("doc_type", "Document type (LLM)", 22), ("is_echo_report", "Echo report?", 10),
        ("lvef_current_pct", "LVEF this study (%)", 10), ("diastolic_grade", "Diastolic grade", 11),
        ("hf_assertions", "HF mention assertions", 34), ("hf_type_stated_in_doc", "HF type named?", 10),
        ("symptoms_signs", "Symptoms / signs documented", 30), ("hf_therapy", "HF therapy documented", 24),
        ("R1_fired", "R1 fired", 8), ("R1_spurious_reason", "R1: what it linked (if not a real LVEF<50)", 30),
        ("R2_fired", "R2 fired", 8), ("R2_spurious_reason", "R2: what it matched (if not real HF)", 28),
        ("R3_fired", "R3 fired", 8), ("R3_spurious_reason", "R3: what it matched (if not real)", 28),
        ("evidence_sentence_v1", "Evidence the v1 card showed (first span)", 60), ("evidence_negated_v1", "Evidence negated?", 10),
        ("best_evidence_quote", "Best evidence quote (LLM)", 60), ("name_in_doc", "Name in document", 22), ("name_in_table", "Name on card", 22),
        ("dob_in_doc", "DOB in document", 12), ("dob_in_table", "DOB on card", 12), ("doc_date", "Document date", 12),
        ("recommendation_date", "Recommendation date", 12), ("llm_notes", "LLM notes", 50)]
wc = wb.create_sheet("Cards")
for j, (_, h, w) in enumerate(cols, 1):
    c = wc.cell(row=1, column=j, value=h); c.font = FB; c.fill = HEAD; c.alignment = Alignment(wrap_text=True, vertical="top")
    wc.column_dimensions[get_column_letter(j)].width = w
for i, r in enumerate(A[[k for k, _, _ in cols]].itertuples(index=False), 2):
    for j, v in enumerate(r, 1):
        if isinstance(v, float) and pd.isna(v):
            v = None
        elif hasattr(v, "item"):
            v = v.item()
        c = wc.cell(row=i, column=j, value=v); c.font = F
wc.freeze_panes = "B2"; wc.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(A) + 1}"
n = len(A) + 1

# --- Issues (live counts)
wi = wb.create_sheet("Issues")
hdr = ["ID", "Issue", "Type", "Pipeline step", "Severity", "Status", "Cards tagged", "Accepted", "Rejected", "No action", "Acceptance among acted"]
for j, h in enumerate(hdr, 1):
    c = wi.cell(row=1, column=j, value=h); c.font = FB; c.fill = HEAD; c.alignment = Alignment(wrap_text=True)
k = 2
for row in REG:
    if not row[0].startswith("P"):
        continue
    vals = [row[0], row[1], row[2], row[3], row[6], row[7]]
    for j, v in enumerate(vals, 1):
        wi.cell(row=k, column=j, value=v).font = F
    tag = f'"*"&$A{k}&"*"'
    wi.cell(row=k, column=7, value=f"=COUNTIF(Cards!$G$2:$G${n},{tag})")
    wi.cell(row=k, column=8, value=f'=COUNTIFS(Cards!$G$2:$G${n},{tag},Cards!$D$2:$D${n},"Accepted")')
    wi.cell(row=k, column=9, value=f'=COUNTIFS(Cards!$G$2:$G${n},{tag},Cards!$D$2:$D${n},"Rejected")')
    wi.cell(row=k, column=10, value=f'=COUNTIFS(Cards!$G$2:$G${n},{tag},Cards!$D$2:$D${n},"No action")')
    wi.cell(row=k, column=11, value=f'=IF(H{k}+I{k}=0,"-",H{k}/(H{k}+I{k}))').number_format = "0%"
    for j in range(7, 12):
        wi.cell(row=k, column=j).font = F
    k += 1
for col, w in zip("ABCDEFGHIJK", [7, 52, 16, 24, 10, 12, 10, 10, 10, 10, 12]):
    wi.column_dimensions[col].width = w
wi.freeze_panes = "C2"
wi.cell(row=k + 1, column=1, value="Counts are live formulas over the Cards sheet (column G, Issue IDs). A card can carry several issues. P22 and the data limitations (D) and analysis corrections (A) are not card-level and are listed in the register.").font = Font(name="Arial", size=9, italic=True)

# --- Cause x action
wx = wb.create_sheet("Cause x action")
causes = sorted(A.primary_cause.unique()); acts = ["Accepted", "Rejected", "No action"]
for j, h in enumerate(["Primary cause"] + acts + ["Total", "Acceptance among acted"], 1):
    c = wx.cell(row=1, column=j, value=h); c.font = FB; c.fill = HEAD
for i, cz in enumerate(causes, 2):
    wx.cell(row=i, column=1, value=cz).font = F
    for j, a in enumerate(acts, 2):
        wx.cell(row=i, column=j, value=f'=COUNTIFS(Cards!$F$2:$F${n},$A{i},Cards!$D$2:$D${n},"{a}")').font = F
    wx.cell(row=i, column=5, value=f"=SUM(B{i}:D{i})").font = F
    wx.cell(row=i, column=6, value=f'=IF(B{i}+C{i}=0,"-",B{i}/(B{i}+C{i}))').number_format = "0%"
t = len(causes) + 2
wx.cell(row=t, column=1, value="Total").font = FB
for j in range(2, 6):
    L = get_column_letter(j); wx.cell(row=t, column=j, value=f"=SUM({L}2:{L}{t-1})").font = FB
wx.cell(row=t, column=6, value=f"=B{t}/(B{t}+C{t})").number_format = "0%"
wx.column_dimensions["A"].width = 50
for col in "BCDEF":
    wx.column_dimensions[col].width = 14

wb.save("outputs/echo_hf_extracted_table.xlsx")
print("saved")
