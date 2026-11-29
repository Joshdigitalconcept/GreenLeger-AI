# Data dictionary

This dictionary defines the minimum managed schema. Column names must be adapted to actual source variables and documented here before use.

| Field | Type | Required | Definition | Provenance |
|---|---:|---:|---|---|
| country_code | string | Yes | ISO 3-letter country code | Normalized source geography |
| country_name | string | Yes | Human-readable country name | Normalized source geography |
| year | integer | Yes | Calendar year | Source reporting year |
| observation_level | string | Yes | One of: `individual`, `householder`, `company`, `sector`, `country` | Data source structure |
| survey_weight | float | Conditional | Weight used to produce population estimates | Findex or survey metadata |
| prediction_target | binary | Conditional | Binary outcome chosen after dataset inspection | Explicitly derived from an observed source variable |

## Findex microdata fields selected for initial analysis

The World Bank microdata codebook is authoritative for response coding and should be consulted before feature preparation.

| Field | Role | Meaning / handling |
|---|---|---|
| `year` | Survey metadata | Survey year; observed file contains 2024 only |
| `economy` | Geography | Economy name |
| `economycode` | Geography / grouping | Economy code; use to form country-grouped train/test splits |
| `regionwb` | Candidate predictor | Broad World Bank region; retain as categorical |
| `wpid_random` | Record identifier | Random respondent ID; never use as a predictor |
| `wgt` | Survey weight | Weight assigned to each observation; use in weighted estimates and model evaluation |
| `female` | Candidate predictor | Sex category; preserve the codebook category mapping |
| `age` | Candidate predictor | Respondent age |
| `educ` | Candidate predictor | Education category; use as categorical unless the official labels justify ordering |
| `inc_q` | Candidate predictor | Within-economy income quintile; use as categorical or explicitly justify ordering |
| `emp_in` | Candidate predictor | Employment category; use codebook labels |
| `urbanicity` | Candidate predictor | Urban/rural category; use codebook labels |
| `account_fin` | Recommended target | Binary formal financial institution account/debit-card indicator as defined in the 2025 edition codebook; do not include related account variables as predictors |

## Country-level Findex, IMF, and environment fields

| Field | Role | Meaning / handling |
|---|---|---|
| `country_code` | Join key | Uppercase country/economy code; Findex `codewb`, World Bank API ISO3 code, or IMF `SERIES_CODE` prefix |
| `fiaccount_t_d` / `formal_account_ownership_rate` | Country outcome/analytics | Country estimate of financial-institution account ownership; observed proportions range from 0 to 1 |
| `fas_branches_excluding_headquarters` | Country context | IMF FAS branches for the selected banking sector |
| `fas_automated_teller_machines_atms` | Country context | IMF FAS ATM counts |
| `fas_deposit_accounts`, `fas_loan_accounts` | Country context | IMF FAS account counts for selected deposit-taking corporations |
| `fas_outstanding_deposits`, `fas_outstanding_loans` | Country context | IMF FAS values; retain reported units and do not compare across countries without unit/currency harmonization |
| `fas_registered_mobile_money_accounts`, `fas_registered_mobile_money_agent_outlets` | Country context | IMF FAS mobile-money counts |
| `weo_*` | Country context | Selected IMF World Economic Outlook country-year series; check original indicator units |
| `renewable_energy_pct` | Environmental measure | World Bank `EG.FEC.RNEW.ZS`; share of total final energy consumption |
| `energy_intensity_mj_per_2021_ppp_gdp` | Environmental measure | World Bank `EG.EGY.PRIM.PP.KD`; primary energy intensity |
| `co2_emissions_tco2e_per_capita` | Environmental measure | World Bank `EN.GHG.CO2.PC.CE.AR5`; CO2 excluding LULUCF per capita |
| `*_favorable_percentile` | Derived comparison | Within-year relative percentile with direction documented; not a composite sustainability score |
| `inclusion_gap_rank` | Derived comparison | Within-year country rank by formal account ownership, with rank 1 denoting the lowest observed rate |

Derived fields are not to be stored as source facts. Every derived column must include an algorithm and source-column lineage in a future dataset profile.
