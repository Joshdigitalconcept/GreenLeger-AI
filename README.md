# GreenLedger AI

> **Responsible-finance research prototype** combining financial-inclusion data with
> country-level economic and environmental context.

GreenLedger AI helps researchers and policymakers explore where financial-inclusion gaps
and resource-efficiency context may warrant further investigation. It combines World
Bank Global Findex estimates with selected IMF and World Bank indicators in a transparent
dashboard.

**This is a research prototype, not a credit-decision or sustainability-rating system.**
It does not determine loan eligibility, certify sustainable businesses, recommend
investments, or claim environmental impact.

## Contents

- [Project status](#project-status)
- [Quick start](#quick-start)
- [What the prototype does](#what-the-prototype-does)
- [Data and outputs](#data-and-outputs)
- [Model evaluation and safeguards](#model-evaluation-and-safeguards)
- [Command-line workflows](#command-line-workflows)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Limitations](#limitations)

## Project status

| Component | Status |
|---|---|
| Findex financial-inclusion analysis | Country-level survey-wave summaries and exploratory comparisons generated |
| IMF and environmental context | FAS, WEO, and three World Bank environmental series processed and joined by exact country/year |
| Exploratory country follow-up screen | Generated for 2021 using separate, transparent thresholds; not a recommendation |
| Demo dashboard and API | Implemented; presents aggregate insights and an experimental Findex model endpoint |
| Individual access model | Experimental only; substantial regional error disparities make it unsuitable for decisions |
| Business-level sustainability assessment | Not implemented; no verified firm-level sustainability dataset is available |
| Measured environmental impact | Not available; impact measures are proposed for a future pilot |

The current analysis integrates **772 country/economy-year Findex observations**. Coverage
varies by source, indicator, and survey wave. The Kaggle MSME CSV is restricted to
aggregate-only profiling while its provenance and privacy basis remain unverified.

## Quick start

### Requirements

- Windows PowerShell
- Python 3.10 or later
- Project data files in `data/raw/` for the data-processing workflows

Raw datasets are not included in this project folder. See
[Data sources](docs/DATA_SOURCES.md) for what belongs in each directory.

### Run the dashboard

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload
```

Open:

- Dashboard: <http://127.0.0.1:8000/>
- Interactive API documentation: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

The repository includes a saved model and generated reports. If you need to retrain the
model, see [Model training](#model-evaluation-and-safeguards). Press **Ctrl+C** in the
terminal to stop the server.

### Set up a fresh Python environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

## What the prototype does

1. **Explore financial inclusion:** summarize Global Findex formal-account ownership
   estimates across available survey waves.
2. **Add country context:** join Findex, IMF, and environmental data on exact country
   codes and years; show coverage and missing observations.
3. **Identify research questions:** surface country-year observations for possible
   follow-up using separate indicators rather than an opaque composite score.
4. **Demonstrate an experimental model:** estimate reported formal account access from
   Findex individual survey features. This is not a loan eligibility prediction.

## Data and outputs

### Sources used

| Source | Use | Observation level |
|---|---|---|
| World Bank Global Findex individual microdata | Experimental `account_fin` model | Individual survey respondent |
| World Bank Global Findex country database | Inclusion estimates and survey-wave summaries | Country/economy and survey year |
| IMF Financial Access Survey (FAS) | Financial infrastructure and access context | Economy, indicator, and year |
| IMF World Economic Outlook (WEO) | Macroeconomic context | Economy, indicator, and year |
| World Bank Indicators API | Renewable-energy share, energy intensity, and CO₂ context | Country, indicator, and year |
| Kaggle India MSME CSV | Restricted aggregate profile only | Applicant-like records; not used for model training |

Country-level data is joined only on exact country-code/year matches. Missing years are
not interpolated. Environmental country indicators must not be interpreted as the
practices of a particular person or business.

### Main generated outputs

- [Country insights report](reports/finance_track/finance_track_insights.html)
- [Machine-readable findings](reports/finance_track/finance_track_insights.json)
- [Country opportunity context](data/processed/country_opportunity_context.csv)
- [Coverage report](reports/country_opportunity_coverage.json)
- [Exploratory follow-up rows](data/processed/finance_track_opportunity_candidates.csv)
- [Model evaluation report](reports/financial_inclusion_evaluation.json)

The 2021 follow-up screen currently contains 29 rows. It selects observations with lower
formal account ownership and relatively favorable values on at least two measured
environmental indicators. It is an exploratory research filter—not a sustainability
certification, investment recommendation, or business assessment.

## Model evaluation and safeguards

The experimental model predicts the Global Findex `account_fin` target: reported formal
financial-institution account access. It does **not** predict loan qualification,
creditworthiness, or business sustainability.

The latest evaluation uses survey weights and held-out economies. Overall held-out
survey-weighted ROC-AUC is **0.837**, but regional false-positive rates range from **4.6%
to 99.9%** at the 0.5 threshold. The high-income result repeats in grouped
cross-validation. This substantial disparity means the model must **not** be used to
approve or deny financial services. The dashboard displays subgroup counts, error rates,
calibration summaries, threshold sensitivity, and validation details as research
diagnostics—not as a fairness certification.

To retrain and regenerate evaluation artifacts:

```powershell
py main.py --train-model
```

The pipeline compares logistic regression, a decision tree, and a random forest using
survey-weighted, economy-grouped cross-validation, then evaluates the selected model on
held-out economies. Outputs are saved to:

- `models/financial_inclusion.joblib`
- `reports/financial_inclusion_evaluation.json`

Model probabilities are not claimed to be calibrated for decisions. Subgroup Wilson
intervals in the report are unweighted and do not account for the complex survey design.

## Command-line workflows

Run commands from the project root. They expect the relevant raw and processed data
files to be present.

### Profile local datasets

```powershell
py main.py
```

Writes `reports/findex_data_profile.json` when Findex files are available.

### Prepare IMF country-year features

```powershell
py main.py --prepare-imf
```

### Download and prepare World Bank environmental indicators

```powershell
py main.py --prepare-environment
```

This workflow accesses the World Bank API and saves timestamped raw JSON snapshots.

### Build the country-level integration

After preparing IMF and environmental data:

```powershell
py main.py --build-opportunities
```

### Generate the country insights report and charts

After the integration table exists:

```powershell
py main.py --build-insights
```

Open `reports/finance_track/finance_track_insights.html`.

### Profile the Kaggle MSME CSV

```powershell
py main.py --profile-kaggle-msme
```

This creates `reports/kaggle_msme_aggregate_profile.json` without including applicant
identifiers. The source contains sensitive fields and unverified publisher-generated
eligibility outputs. Do not use it for prediction or publish row-level records unless
provenance, privacy basis, and outcomes are verified.

## Project structure

```text
data/
  raw/                 Local source datasets (not committed)
  processed/           Derived country-year tables
docs/                  Data, methodology, proposal, and limitations
models/                Saved experimental model
notebooks/             Analysis notebooks
reports/               Generated evaluations and insights
src/
  analytics/           Country-level integration and reporting
  api/                 FastAPI service and dashboard
  data/                Dataset profiling and preparation
  features/            Model preprocessing
  models/              Training and evaluation
tests/                 Automated tests
main.py                Data and model workflow command line
```

## Documentation

- [Project proposal and impact framework](docs/PROJECT_PROPOSAL_AND_IMPACT.md)
- [Finance Track status and remaining work](docs/FINANCE_TRACK_GAPS.md)
- [Data source register](docs/DATA_SOURCES.md)
- [Data dictionary](docs/DATA_DICTIONARY.md)
- [Kaggle dataset assessment](docs/KAGGLE_DATASET_ASSESSMENT.md)

## Limitations

- Country-level associations are descriptive and do not establish causality.
- Survey-wave country averages are not population-weighted global adult estimates.
- Findex definitions and country coverage vary between waves; 2022 has unusually few
  overall-country observations.
- Environmental data coverage is incomplete and is not firm-level evidence.
- The project has not measured reductions in energy use, water use, waste, or emissions.
- No verified business-level sustainability or loan-outcome model has been built.
- The Kaggle MSME candidate contains direct identifiers and sensitive socioeconomic and
  financial data; its source provenance, consent basis, synthetic status, and outcome
  validity are not established.
- Any environmental impact metrics in the proposal are future pilot measures, not
  achieved results.

Run the test suite with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
