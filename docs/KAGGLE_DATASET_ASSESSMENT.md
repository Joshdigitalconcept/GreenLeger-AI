# Kaggle dataset assessment: India MSME Scheme Eligibility & Loans

## Decision

**The downloaded CSV has been used only for an aggregate-only, clearly caveated file profile. Do not use it for predictive model training, public findings presented as real-world results, or a demo that exposes row-level data.** The dataset's source and whether records are synthetic or consented are not established by the available evidence. It contains direct identifiers and sensitive socioeconomic attributes.

Dataset page: https://www.kaggle.com/datasets/ketsaa/india-msme-scheme-eligibility-and-loans

## Dataset page claims

The Kaggle page describes 20,600 applicant profiles across India and 73 attributes, with rule-based eligibility across ten government schemes, loan/EMI structuring, and partner routing. Its metadata declares an MIT license. These are publisher-provided descriptions; they do not establish that the rows are real applicants, that the claimed rules are authoritative, or that personal records were collected with consent.

The page description does not identify a traceable source dataset, collection method, sampling frame, observation period, or consent/privacy basis. No application year/date is present in the local CSV. Therefore temporal representativeness and empirical provenance cannot be checked.

## Local file profile

Inspected file: `data/raw/kaggle/entp_profile_with_schemes.csv`

- 20,600 rows × 73 columns.
- Applicant ID is unique and appears sequential.
- 20 states and 84 districts are represented.
- No complete duplicate rows were found.
- 4,880 rows have no `loan_amount_inr`; `subsidy_amount_inr` is empty for all rows.
- The file includes ten `is_eligible_*` flags, recommended scheme fields, loan terms, installment values, partner-routing fields, and eligibility/routing reasons.
- Available loan/scheme decisions appear to be rule outputs, not documented observed disbursement outcomes. They should not be treated as ground-truth institutional decisions without evidence.

These features—sequential identifiers, repeated names, a unique phone number in every row, no collection date, and tightly structured rule/decision outputs—are **consistent with generated or synthetic data**, but they do not prove that the data is synthetic. Treat real-person status as unknown until the publisher documents it.

## Privacy and sensitive-data restriction

The CSV contains direct identifier columns `Full_Name`, `Mobile_Number`, and `Date_of_Birth`, as well as district-level location, caste self-declaration, household income, debt, bank-account status, savings, and repayment-history fields.

- Do not commit, publish, email, or expose the raw CSV through an API or frontend.
- Do not copy direct identifiers into reports, logs, notebooks, screenshots, or examples.
- Keep `data/raw/` excluded from version control.
- Do not try to identify or contact any listed person.
- If the rows are real or their status is unknown, stop using the file until its privacy basis and lawful use are confirmed.
- If the publisher confirms synthetic data and the license permits the intended use, create a separate de-identified working copy that drops direct identifiers before any prototype analysis.
- The project now supports `py main.py --profile-kaggle-msme`. It reads only an allowlist of non-identifying columns, excludes sensitive attributes and model/recommendation outputs, suppresses groups smaller than 25 rows, and saves only an aggregate report. This does not resolve source provenance or make eligibility flags valid outcomes.
- The generated aggregate report is `reports/kaggle_msme_aggregate_profile.json`; it contains only overall flag totals/rates, numeric summaries, and non-sensitive group summaries. It does not contain applicant-level records.

## Suitability for the Finance Track

Potentially relevant fields include business project type, planned employees, business stage, requested cost, bank status, and access barriers. However, the file has no documented application date, underlying business registry or survey source, sampling method, verified disbursement outcome, or environmental/resource-efficiency measure.

The eligibility flags and scheme recommendations are explicitly described as rule-based outputs. Training a model to predict those outputs would primarily reproduce undocumented rules, not establish which businesses actually qualify, receive finance, or achieve sustainable outcomes. Loan amount and terms are not verified performance or inclusion targets.

**Current use recommendation:** keep separate from Findex/IMF/World Bank analytical results. It cannot be joined to those data as business-level evidence. If later confirmed to be synthetic and usable, it may support a clearly labeled interface/workflow prototype only; synthetic examples must not be presented as measured findings.

## Checks required before reconsideration

1. Ask the publisher for the original source or generation method and whether every record is synthetic.
2. Confirm consent/privacy provenance if any record may refer to a real person.
3. Confirm the Kaggle license metadata applies to the downloaded version and is compatible with hackathon use.
4. Obtain authoritative scheme eligibility-rule sources and identify which fields are rule inputs versus generated outputs.
5. Obtain observation dates and documented loan application/disbursement outcomes before using a predictive target.
6. If approved for a prototype, remove direct identifiers in a derived copy and review sensitive attributes for fairness and necessity.
