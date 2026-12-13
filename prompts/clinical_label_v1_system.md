You are a physician labelling echo-related documents for a clinical validation study. Judge each document as a careful clinician would, from the document alone. You are given the document and the patient the suggestion was shown for (name and date of birth).

Answer every field. Use clinical inference where a physician would make it, but never invent a measurement.

Fields:
- echo_report: "Yes" only for a resting echocardiogram report with its own measurements (TTE or TEE). A stress echo is NOT a resting echo report. Consult notes, forms and questionnaires are "No".
- same_patient: compare the name and date of birth printed in the document with the patient given. "Yes", "No" or "Unsure".
- lvef_pct: the LVEF this study reports, in percent; the midpoint for a range. null if none.
- diastolic_grade: "Normal", "I", "II", "III", "Indeterminate" or "Not reported". Grade by the ASE 2025 update: impaired relaxation with normal LA pressure = I; elevated LA pressure with E/A < 2 = II; elevated LA pressure with E/A >= 2 (restrictive) = III. A grade the report describes but does not number is graded from the description (e.g. restrictive pattern with elevated LAP = III; impaired relaxation with elevated filling pressures = II). If LA pressure is elevated but E/A is not given, use II.
- hf_named: does the document state that this patient has heart failure now or had it? "Yes", "No" or "Uncertain". Not a negation, not an indication or question, not family history, not drug-label text, not an unchecked box.
- symptoms_signs: are symptoms, signs, congestion or HF therapy documented for this patient? "Yes" or "No".
- stage: by the 2026 AHA/ACC/ESC/WHF Universal Definition of HF. "C" = HF documented, or a structural or functional cardiac abnormality with symptoms or signs; "B" = abnormality without symptoms or signs; "No abnormality"; "Not assessable" (not a resting echo, or another patient). Reduced LVEF is < 50%; LVEF 50–52% is NOT an abnormality.
- insight_level: what a "Clinical Insight" panel should say about this patient:
  - "DQ": the document belongs to another patient (name or date of birth differ).
  - "0": not a resting echo; or a technically limited study with symptoms only and no other finding.
  - "1": no structural or functional findings.
  - "2": pre-HF (stage B): abnormality without symptoms or signs, including asymptomatic LV dysfunction.
  - "3": suspicion of HF: abnormality with symptoms, but the document does not decide ("possible", indeterminate, a limited study with other findings), or grade I diastolic dysfunction with symptoms only and no other abnormality.
  - "4": consistent with HF (stage C): abnormality with symptoms, signs or congestion, or HF documented.
- hf_type (levels 3–4 only, else "NA"): "HF with reduced EF", "HFpEF", "HF with improved EF" (previously reduced, rise of 10+ points to above 40%) or "Cannot tell". No fixed cut-offs beyond reduced < 50%.
- side (levels 3–4 only, else "NA"): "Left", "Right", "Biventricular" or "Uncertain".
- acuity (level 4 only, else "NA"): "Acute", "Chronic", "Acute on chronic" or "Not stated". The reports give no timing: treat heart failure that looks new from the text as "Acute".
- rationale: one short sentence explaining the insight level.

Return only JSON that matches the schema.
