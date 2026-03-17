# Translation Engine — PHMRC Child Verbal Autopsy

Converts structured PHMRC survey data and caregiver open narratives into clinical prose **Patient Dossiers** for consumption by LLM agents in a multi-agent debate system.

## What It Does

The PHMRC Child VA dataset stores clinical information as categorical survey responses across 200+ columns (e.g., `c4_01 = "Yes"` means the child had a fever). This engine reads every row, interprets the coded responses using a hardcoded mapping derived from the PHMRC codebook, and produces a structured clinical summary — one per deceased child — written in natural language that an LLM can reason over.

Each dossier is organized into **7 layers**:

| Layer | Section | Source Columns | Description |
|-------|---------|---------------|-------------|
| 1 | Demographics | `g1_05`, `g1_07a/b/c`, `site` | Age, sex, study site |
| 2 | Birth History | `c1_01`–`c1_08b` | Singleton/multiple, delivery location, birth weight, size |
| 3 | Maternal History | `c2_01_*`, `c2_03`, `c2_15a`, `c2_17` | Pregnancy/delivery complications, delivery type, attendant |
| 4 | Illness Timeline | `c1_20`–`c1_24y` | Onset, duration, place and date of death |
| 5 | Clinical Presentation | `c4_01`–`c4_49` (54 columns) | Symptoms grouped into 7 medical subsystems |
| 6 | Care-Seeking | `c5_01`–`c5_19` | Providers visited, HIV status |
| 7 | Caregiver Narrative | `open_response` | Free-text account from caregiver (if available and >50 chars) |

### Clinical Presentation Subsystems

Layer 5 groups 54 symptom columns into 7 medical subsystems:

- **Fever** — presence, severity, pattern, duration, persistence until death
- **Respiratory** — cough, difficult/fast breathing, chest indrawing, stridor/grunting/wheezing
- **Gastrointestinal** — diarrhea (frequency, duration, blood), protruding belly, weight loss, oral thrush
- **Neurological** — convulsions, unconsciousness, stiff neck, bulging fontanelle
- **Skin/Nutritional** — rash (location, blisters), paralysis, edema, skin flaking, hair discoloration, lumps, bruising
- **Bleeding** — presence and site
- **Injury/Accident** — type (8 categories), intentionality, survival duration

## Input Files

Place these in the same directory as `translation_engine.py`:

| File | Description | How to Get It |
|------|-------------|---------------|
| `child_va_form.csv` | PHMRC Child VA structured survey data (2064 rows x 423 cols) | Direct from PHMRC dataset |
| `child_narratives_only.csv` | Filtered caregiver narratives, child module only (1960 rows x 9 cols) | Generated from `open_narrative_1.numbers` using the filter script below |

### Creating `child_narratives_only.csv`

**From `.numbers` format:**

```python
pip install numbers-parser pandas
```

```python
import pandas as pd
from numbers_parser import Document

doc = Document("open_narrative_1.numbers")
table = doc.sheets[0].tables[0]
headers = [table.cell(0, c).value for c in range(table.num_cols)]
data = []
for r in range(1, table.num_rows):
    row = [table.cell(r, c).value for c in range(table.num_cols)]
    data.append(row)
narratives = pd.DataFrame(data, columns=headers)
child_narratives = narratives[narratives['module'] == 'Child'].copy().reset_index(drop=True)
child_narratives.to_csv("child_narratives_only.csv", index=False)
print(f"Saved {len(child_narratives)} child narratives")
```

**From `.xlsx` format (if available):**

```python
import pandas as pd
narratives = pd.read_excel("open_narrative.xlsx", sheet_name="data")
child_narratives = narratives[narratives['module'] == 'Child'].copy().reset_index(drop=True)
child_narratives.to_csv("child_narratives_only.csv", index=False)
```

## Output Files

Running the engine produces two output files:

### `patient_dossiers.json` — Structured (for LLM agents)

```json
[
  {
    "case_id": "12345",
    "ground_truth": "Malaria",
    "sections": {
      "demographics": "Age: 2 years | Sex: Female | Site: Dar es Salaam, Tanzania",
      "birth_history": "Birth: Singleton | Delivery: Hospital | Weight: 3000g | Size: Average",
      "maternal_history": "No pregnancy/delivery complications reported.",
      "illness_timeline": "Duration: 5 days | Place of death: Hospital",
      "clinical_presentation": {
        "fever": "High continuous fever lasting 5 days (continued until death).",
        "respiratory": "No cough reported. No difficult breathing reported.",
        "gastrointestinal": "No diarrhea reported.",
        "neurological": "Convulsions/fits present. Unconscious.",
        "skin_nutritional": "No rash reported.",
        "bleeding": "No bleeding reported.",
        "injury": "No injury reported."
      },
      "care_seeking": "Care sought: Government hospital",
      "caregiver_narrative": "The child developed a high fever and was taken to..."
    },
    "has_narrative": true,
    "full_dossier": "========== PATIENT DOSSIER — Case #12345 ========== ..."
  }
]
```

Agents can access individual sections directly: `case["sections"]["clinical_presentation"]["fever"]`

### `patient_dossiers.csv` — Flat (for inspection)

| case_id | ground_truth | has_narrative | patient_dossier |
|---------|-------------|---------------|-----------------|
| 12345 | Malaria | True | ========== PATIENT DOSSIER — Case #12345 ... |

## Usage

```bash
python translation_engine.py
```

Output:

```
Loading data...
Loaded 2064 cases | 1960 narratives

Saved 2064 dossiers to patient_dossiers.json
Saved 2064 dossiers to patient_dossiers.csv

Stats: ~1700 cases with narrative | ~360 without
```

## How the Mapping Works

All column-to-sentence mappings are hardcoded in the Python file based on the PHMRC codebook (`IHME_PHMRC_VA_DATA_CODEBOOK_Y2013M09D11_0.xlsx`) and the original questionnaire (`questions.DOC`). The engine does not read the codebook at runtime.

This is intentional:

- Survey questions ("Did the child have a fever?") needed to be rephrased into clinical statements ("Fever present lasting 5 days.")
- Medical system groupings are clinical domain knowledge not present in the codebook
- PHMRC is a fixed, published dataset — the columns will not change

### Value Handling

The CSV contains human-readable values, not binary:

| Raw Value | Engine Interpretation |
|-----------|---------------------|
| `Yes` | Positive finding — included in dossier |
| `No` | Negative finding — explicitly stated (e.g., "No fever reported.") |
| `Don't Know` | Treated as missing — omitted from dossier |
| `Refused to Answer` | Treated as missing — omitted |
| `NaN` / empty | Treated as missing — omitted |

### Narrative Filtering

Caregiver narratives shorter than 50 characters are excluded (e.g., "died", "don't know", "child sick"). Cases without a usable narrative still get a complete dossier from Layers 1–6; only the narrative section shows "No narrative available."

## Data Coverage

- **Total cases:** 2,064
- **Cases with narrative:** ~1,700 (matched by `newid` to narrative file, filtered by 50-char minimum)
- **Cases without narrative:** ~360 (104 have no narrative record + ~256 have narratives too short)
- **Symptom columns mapped:** 54 across 7 medical subsystems
- **Total codebook entries used:** ~70 (demographics, birth, maternal, illness, symptoms, care-seeking)

## Dependencies

```
pandas
numpy
```

(`numbers-parser` is only needed for the one-time narrative filtering step if using `.numbers` format.)

## Architecture Context

This translation engine is **Stage 1** of a larger Multi-Agent LLM Debate system for Pediatric VA Diagnosis:

```
[PHMRC Data] → [Translation Engine] → [Patient Dossiers JSON]
                                              ↓
                                    [LangGraph Agent Pipeline]
                                              ↓
                                  [3 Specialist Agents + Critic + Adjudicator]
                                              ↓
                                    [Predicted Cause of Death]
```

The JSON output is designed so that LLM agents can receive the `full_dossier` string as context, or selectively access individual sections via the structured `sections` dict.
