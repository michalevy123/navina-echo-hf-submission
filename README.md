# Echo HF: why heart-failure suggestions are rejected, and what to build instead

Navina Clinical AI Manager home assignment · Michal Levy, MD. All data is synthetic, as provided by Navina.

v1 suggestions were accepted 17% of the time (119 of 700 acted on). Of the 1,000 cards, 689 should not have been shown, and they explain 478 of the 581 rejections (82%). The repository holds the analysis behind that finding and a v2 prototype, "Navina Clinical Insight", graded by the 2026 Universal Definition of HF.

## Principle

The LLM reads; the code decides. Claude Sonnet 5.5 extracted facts and verbatim quotes from each document with a versioned prompt. Every threshold, match and metric is computed in numbered scripts, and every LLM output records the model, prompt version and run date.

## Contents

| Path | What it holds |
|---|---|
| `outputs/echo_hf_extracted_table.xlsx` | The extracted table: one row per card, its primary cause, every issue present, the 2026 stage and the evidence |
| `outputs/` | Every number used in the deck (`findings.json`), the analysis table, v2 insights and metrics, the timeline |
| `docs/Echo HF - LLM usage note.pdf` | How LLMs were used: executive summary and the detailed log |
| `docs/AI_usage_log.md` | The same log as text |
| `docs/issues_register.csv` | Product failures (P), data limitations (D) and corrections to the analysis itself (A) |
| `docs/03_v2_clinical_insight_spec.md` | v2 levels, rules and ICD-10-CM mapping |
| `docs/02_text_fidelity.md` | Check that the text read matches the source documents |
| `prompts/` | Versioned prompts and the extraction schema |
| `src/` | Numbered, re-runnable scripts |
| `data/derived/` | Script outputs, including the raw LLM extractions |

## Reproduce

The scripts start from the assignment page. Save it as `data/raw/assignment.html`, then:

```
python3 src/00_extract_from_assignment.py data/raw/assignment.html
python3 src/01_regex_recon.py
```

and the later scripts in numeric order. LLM steps need `ANTHROPIC_API_KEY` (and `GEMINI_API_KEY` for the second model) in the environment. The saved LLM outputs in `data/derived/` let every later script run without a new LLM call.
