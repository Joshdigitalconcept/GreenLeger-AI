# Dataset register

Do not combine sources unless observation level, geography, time period, and join keys are checked.

| Source | Intended use | Observation level | Main limitations |
|---|---|---|---|
| World Bank Global Findex | Formal account ownership and financial-service use | Individual responses and country/group/year estimates | Survey weights/design apply; outcome definitions may change between editions |
| IMF Financial Access Survey (FAS) | Financial access infrastructure and activity | Country/indicator/sector/year | Sector/counterparty, unit, and coverage differ; do not sum overlapping categories |
| IMF World Economic Outlook (WEO) | Macroeconomic context | Country/indicator/year | Historical values, revisions, and projections must be distinguished |
| World Bank Indicators API v2 | Environmental country context | Country/indicator/year | Coverage varies by indicator; source values may be revised |
| Kaggle India MSME Scheme Eligibility & Loans | Candidate scheme-navigation prototype only, pending validation | Applicant-like records | Provenance, synthetic status, consent basis, and verified outcomes are not documented; file contains direct identifiers |

## Local Findex files

| File | Observed shape | Coverage | Notes |
|---|---:|---|---|
| `findex_microdata_2025_labelled_update112425.csv` | 144,090 × 199 | 2024 survey; 140 economies | Contains respondent weight `wgt`, random respondent ID, demographic and inclusion fields |
| `GlobalFindexDatabase2025.csv` | 8,577 × 438 | 2011, 2014, 2017, 2021, 2022, 2024; 174 economy codes | Has `group`/`group2` subgroup records; filter both to `all` for overall country estimates |

For the individual model, `account_fin` is the candidate target. The Global Findex codebook describes financial institution account/debit-card ownership; its 2024 definition has an update. The 2024 model must not be presented as a constant definition across earlier survey waves. Consult the [official codebook](https://microdata.worldbank.org/index.php/catalog/7860/download/351895).

## Local IMF files

| File | Observed shape | Coverage | Selected use |
|---|---:|---|---|
| `dataset_2026-11-28T17_38_54.684569092Z_DEFAULT_INTEGRATION_IMF.STA_FAS_9.0.0.csv` | 32,482 × 34 | 195 economies; 31 indicators; 2004-2025 | Branches, ATMs, accounts, deposits, loans, mobile money |
| `dataset_2026-11-28T17_40_25.092236990Z_DEFAULT_INTEGRATION_IMF.RES_WEO_9.0.0.csv` | 8,202 × 79 | 210 economies; 145 indicators; 1980-2031 | GDP growth, GDP per capita, CPI inflation, unemployment |

The processed extract is `data/processed/imf_country_year.csv`. Economy codes are parsed from the three-character prefix of IMF `SERIES_CODE`. FAS filters are chosen to avoid summing across sector and counterparty rows. WEO indicator metadata must be retained for units and historical/projection interpretation.

## Environmental indicators

The World Bank API pipeline stores timestamped raw JSON under `data/raw/world_bank_environment/`, then creates `data/processed/world_bank_environment_country_year.csv`.

| Indicator | ID | Definition |
|---|---|---|
| Renewable energy share | `EG.FEC.RNEW.ZS` | Renewable energy consumption (% of total final energy consumption) |
| Energy intensity | `EG.EGY.PRIM.PP.KD` | Energy intensity level of primary energy (MJ per 2021 PPP GDP) |
| CO2 emissions per capita | `EN.GHG.CO2.PC.CE.AR5` | CO2 excluding LULUCF per capita (t CO2e/capita) |

The older `EN.ATM.CO2E.PC` is no longer available from the API; the new CO2 indicator has a different definition and must not be treated as a numerically interchangeable continuation. The API reports updates; raw snapshots and their metadata are preserved. Missing years are not interpolated.

## Current country-level integration

The generated [country opportunity table](../data/processed/country_opportunity_context.csv) keeps Findex rows with `group=all` and `group2=all`, and joins IMF/environment data only on exact uppercase country code and year. It contains 772 Findex country-year rows for 2011, 2014, 2017, 2021, 2022, and 2024. See the [coverage report](../reports/country_opportunity_coverage.json).

The Findex country field `fiaccount_t_d` is a proportion (0 to 1). Environmental measures remain separate columns; the pipeline creates within-year favorable percentiles, not a weighted composite score or certification. No country-level measure should be attributed to an individual or business.

The 2022 overall-country Findex slice has only 16 records. Environmental indicator coverage is incomplete and is reported per field. For 2024, the selected renewable-energy and energy-intensity series have no matched observations in the downloaded API data, so do not imply those values are available for the latest survey year.

## Kaggle candidate: not approved for analysis

The local candidate is `data/raw/kaggle/entp_profile_with_schemes.csv`, from Kaggle's [India MSME Scheme Eligibility & Loans](https://www.kaggle.com/datasets/ketsaa/india-msme-scheme-eligibility-and-loans). The Kaggle page declares an MIT license and describes 20,600 applicant profiles, rule-based scheme eligibility, loan/EMI structuring, and partner routing. It does not establish a traceable source dataset, whether rows are synthetic, collection period, consent/privacy basis, or verified disbursement outcomes.

The CSV contains name, mobile number, date of birth, and sensitive socioeconomic/financial fields. Do not train on, publish row-level records from, or expose it unless provenance, privacy basis, and intended use are verified. A restricted aggregate-only profile was generated with `py main.py --profile-kaggle-msme`; it omits identifier values and sensitive attributes and does not validate the scheme flags. See [the full assessment](./KAGGLE_DATASET_ASSESSMENT.md).
