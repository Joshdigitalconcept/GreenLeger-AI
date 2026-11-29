# GreenLedger AI

GreenLedger AI is a decision-support machine-learning project for analysing financial inclusion and sustainable financing opportunities.

This project includes Global Findex profiling, an evaluated individual-level account-access model, a model-backed API and demo dashboard, and country-level Finance Track insights. Raw datasets are not committed. The profiling pipeline reads files in place and creates derived reports without changing source files.

## Finance Track completion status

| Requirement | Current status | Next deliverable |
|---|---|---|
| Individual/business financial-access prediction | Experimental individual Findex `account_fin` model; held-out regional error disparities are substantial | Keep out of eligibility decisions; investigate disparities before any wider use |
| IMF macroeconomic and financial-access context | FAS and WEO exports processed into country-year features | Exact country-code/year matches reported |
| Environmental indicators | Three World Bank indicators downloaded and processed | Coverage is reported separately for each indicator |
| Integrated opportunity analysis | Country-level Findex, IMF, and environment table plus exploratory follow-up screen | Validate opportunity framework; it is not a business rating or investment recommendation |
| Kaggle finance/sme data | Aggregate-only profile generated; not approved for predictive use | Verify provenance, synthetic status, consent, and outcome validity |
| Country trend analysis | Country-level data is integrated and shown in the report/dashboard | Explain uneven coverage and avoid causal claims |
| Sustainability opportunity framework | Separate measured indicators and within-year ranks available | Do not claim business-level sustainability |
| API and frontend contract | Dashboard, aggregate-insights API, and experimental model endpoint | Complete final demo review; prominently retain model limitations |

This status means the project has a country-level evidence table and demo dashboard, but it is not yet a complete sustainable-finance solution. The experimental individual account-access model has substantial region-level error differences and must not be used for eligibility decisions. The Kaggle candidate has sensitive applicant-like records and undocumented provenance, so it is limited to privacy-conscious aggregate profiling and is not used for predictive modeling. A verified business-level dataset/model, demonstrated environmental impact, and final competition proposal/pitch materials are still outstanding. See the [Kaggle assessment](docs/KAGGLE_DATASET_ASSESSMENT.md) and [Finance Track status](docs/FINANCE_TRACK_GAPS.md).

Submission-ready project framing and a proposed (not yet measured) pilot impact plan are in [docs/PROJECT_PROPOSAL_AND_IMPACT.md](docs/PROJECT_PROPOSAL_AND_IMPACT.md).

Prepare IMF data if the source exports have changed:

```powershell
py main.py --prepare-imf
```

Download and prepare three World Bank environmental indicators, preserving timestamped raw JSON snapshots:

```powershell
py main.py --prepare-environment
```

After both country-year tables are prepared, build exact country-code/year matches:

```powershell
py main.py --build-opportunities
```

The integrated table and matched-coverage report are written to `data/processed/country_opportunity_context.csv` and `reports/country_opportunity_coverage.json`. There is no composite sustainability score; separate within-year percentiles are exploratory country comparisons only.

To profile the Kaggle MSME CSV without loading direct identifiers or saving applicant-level rows:

```powershell
py main.py --profile-kaggle-msme
```

This produces only an aggregate report at `reports/kaggle_msme_aggregate_profile.json`. Scheme eligibility flags are treated as unverified, publisher-provided rule outputs—not actual approvals, finance access, or population estimates. The raw CSV remains unchanged. Do not use the report as empirical evidence until provenance and privacy questions are resolved.

Generate submission-ready country insights, SVG charts, and exploratory follow-up rows from the integrated data:

```powershell
py main.py --build-insights
```

Open `reports/finance_track/finance_track_insights.html`. The CSV outputs and the country follow-up list are linked/described in the report; the shortlist is not an investment recommendation.

## API

After training the Findex model with `py main.py --train-model`, start the API:

```powershell
py -m uvicorn src.api.main:app --reload
```

Open `http://127.0.0.1:8000/` for the demo dashboard, or
`http://127.0.0.1:8000/docs` to try the endpoint directly. The dashboard reads aggregate
report data from `GET /insights` and links only the generated SVG chart assets.
`POST /predict/financial-access`
accepts Findex-style individual features (`age`, `female`, `educ`, `inc_q`, `emp_in`,
`urbanicity`, and `regionwb`) and returns an estimated formal-account-access probability.
Use official Findex codebook category codes for the categorical features. The response is
a survey-based estimate, not a loan eligibility, creditworthiness, or sustainability
decision; its binary label uses a 0.5 threshold and its probability is not represented as
calibrated. The endpoint returns HTTP 503 if the trained model file is unavailable.

## Project structure

```text
greenledger-ai/
├── data/
│   ├── raw/
│   ├── processed/
│   └── external/
├── notebooks/
├── src/
│   ├── data/
│   ├── features/
│   ├── models/
│   ├── analytics/
│   └── api/
├── models/
├── reports/
├── tests/
├── docs/
└── main.py
```

## Dataset setup

No datasets are bundled in this workspace. Obtain and place them as documented in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

The World Bank Global Findex Microdata site distributes survey data in formats and access workflows that may require acceptance of terms. The website is: https://www.worldbank.org/en/publication/globalfindex

The available World Bank API indicators can be downloaded without an account, for example from `https://api.worldbank.org/v2/country/all/indicator/{INDICATOR}?format=json&per_page=20000`.

For Kaggle datasets, download through Kaggle's terms and place the original files under `data/raw/kaggle/`. Never commit credentials.

## Run

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
py -m pip install -r requirements.txt
py main.py
```

To inspect available Findex files and generate a local data profile:

```powershell
py main.py
```

The report is written to `reports/findex_data_profile.json`. The recommended first model target is the observed microdata field `account_fin`; see the profile and [data-source register](docs/DATA_SOURCES.md). Model training is intentionally not triggered by the profile command.

After reviewing the target definition, retrain and compare the baseline models with:

```powershell
py main.py --train-model
```

This compares logistic regression, a decision tree, and a random forest using survey weights and country-grouped cross-validation, then evaluates the selected model on economies held out from fitting. Outputs are saved to `models/financial_inclusion.joblib` and `reports/financial_inclusion_evaluation.json`. This model is for research and analytics only; it is not integrated into an automated credit decision.

## Scope and limitations

- The platform does not make loan approvals or automated credit decisions.
- Country-level environmental indicators must not be presented as evidence about an individual or business.
- Survey weights and complex sampling designs must be accounted for before nationally representative conclusions or inference are made.
- Association from a model is not evidence of causation.
- A prediction target must be selected only after inspecting an actual dataset.
#   G r e e n L e g e r - A I  
 