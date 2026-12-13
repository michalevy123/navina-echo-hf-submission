# Echo HF v2: the "Clinical Insight" panel (spec, agreed with Michal)

v2 replaces the v1 suggestion with a **Clinical Insight** panel. It is built from the clinical guidelines, not from the v1.3 rules, and it is shown for every resting echo report, including a normal one: "no findings" is clinically useful to know.

## What the panel shows

1. **Insight level** (one of):

| Level | Wording in the panel | When |
|---|---|---|
| Data quality alert | Document may belong to another patient | Name or DOB in the document differs from the patient. No insight is shown. A patient-verification step is needed (deck point). |
| 0 | Echo not assessable for HF | Not a resting echo (a stress echo does not replace a resting echo), or a limited study with symptoms only and no other finding |
| 1 | No structural or functional findings | Normal echo |
| 2 | Pre-HF findings (stage B), not HF | Structural or functional abnormality with no symptoms or signs in the document; includes asymptomatic LV dysfunction |
| 3 | Possible HF (stage C): findings raising suspicion of HF | Abnormality plus symptoms, but the document does not decide ("possible", indeterminate, limited study with other findings) |
| 4 | Findings consistent with HF (stage C) | Abnormality plus symptoms, signs or congestion, or HF documented |

2. **Findings:** structural (LVH, LA enlargement, LV dilation, wall-motion abnormality, significant valve disease) and functional (LVEF < 50%, diastolic grade I–III, elevated LA pressure, reduced RV function), each with its value.
3. **HF type** (levels 3–4), by the 2026 definition without fixed cut-offs: HF with reduced EF, HFpEF, HF with improved EF. Side: left, right, biventricular. Acuity (level 4): acute, chronic, acute on chronic, not stated. HF mimics (CKD, obesity, pregnancy) flagged.
4. **Suggested ICD-10-CM code** that the clinician may add to the chart (level 4 only; levels 0–3 carry no HF code).
5. **Rationale**, consistent with the guidelines: the abnormality (value + verbatim quote), symptoms or signs (quote, or "not documented in this report"), evidence of congestion (E/e′, RVSP, IVC), and the reference (2026 Universal Definition, Table 1; ASE 2025 for diastolic grade).

## Clinical rules (Michal's decisions)

- Reduced LVEF < 50%; 50–52% is not an abnormality.
- Any diastolic dysfunction grade with symptoms or signs can support stage C.
- A stress echo is not a resting echo report.
- A technically limited study, or an LVEF given only as a visual range across 50% (e.g. 45–55%), with symptoms is level 3 and carries a flag ("Technically limited study" / "LVEF only as a visual range").
- Grade I diastolic dysfunction with symptoms as the only abnormality is level 3.
- Side at level 3 is shown only when it is documented (right-sided congestion or RV dysfunction; LV systolic dysfunction or reduced LVEF); otherwise not shown. HFpEF with right-sided congestion (dilated IVC, elevated RA pressure) is labelled right-sided; it is coded I50.3x only, and the right-sided congestion is described in words (the echo cannot tell whether it is a separate process).
- Clinical inference is allowed where a physician would make it: a grade described but not numbered (restrictive + elevated LAP = grade III; impaired relaxation + elevated filling pressures = grade II).

## ICD-10-CM mapping (level 4)

| Type and side | Unspecified | Acute | Chronic | Acute on chronic |
|---|---|---|---|---|
| HF with reduced EF (left) | I50.20 | I50.21 | I50.22 | I50.23 |
| HFpEF (left) | I50.30 | I50.31 | I50.32 | I50.33 |
| Combined systolic and diastolic | I50.40 | I50.41 | I50.42 | I50.43 |
| Right HF | I50.810 | I50.811 | I50.812 | I50.813 |
| Biventricular | I50.82 | | | |

HF with improved EF has no code of its own; it is coded by the current EF state (AHA Coding Clinic).

## Reference labels and evaluation

- Michal's 30 blind labels, re-expressed as insight levels (sheet "Echo HF blind labels", tab "V2 insight"; levels prefilled from her earlier stage labels, which she confirms, plus HF type, side and acuity).
- v2 on all 1,000 against v1: how the output changes (descriptive, not accuracy).
- v2 on the 30 against Michal's labels: the independent check.

## Reserved for later

- **Advanced HF (stage D)** has its own colour in the panel legend but is not derived from the echo: it needs evidence from the rest of the record (recurrent admissions despite therapy, advanced therapies) or a clinician's decision. Kept for the multi-source product.
