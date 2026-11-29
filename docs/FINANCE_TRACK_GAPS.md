# Finance Track status and remaining work

## Completed data components

- Global Findex 2024 individual microdata and multi-wave country/group database are profiled.
- The Findex `account_fin` individual model is trained and evaluated with survey weights and held-out economies.
- IMF Financial Access Survey and World Economic Outlook exports are processed into country-year features.
- World Bank renewable energy, energy intensity, and CO2 indicators are downloaded and prepared as country-year data.
- Findex, IMF, and environmental data are integrated at country-year level with exact code/year matches and coverage reporting.

## Kaggle MSME candidate: blocked from analysis

The downloaded `data/raw/kaggle/entp_profile_with_schemes.csv` has 20,600 rows and 73 columns. It includes direct personal identifiers and sensitive socioeconomic/financial fields. The Kaggle page describes rule-based scheme eligibility and recommendation outputs, but available documentation does not establish source provenance, whether records are synthetic, collection dates, consent/privacy basis, or verified loan outcomes.

Do not train on, publish, or expose this file unless these issues are resolved. See [KAGGLE_DATASET_ASSESSMENT.md](./KAGGLE_DATASET_ASSESSMENT.md) for the full review and required checks.

## Remaining work

1. Review and tailor the project framing and proposed pilot metrics in
   [PROJECT_PROPOSAL_AND_IMPACT.md](./PROJECT_PROPOSAL_AND_IMPACT.md) with the team and
   any potential implementation partner.
2. Request source/generation and privacy documentation from the Kaggle publisher.
3. If the file is confirmed synthetic and licensed for use, create a separate de-identified copy before using it solely for a labeled workflow prototype. Do not represent generated eligibility or loan terms as observed results.
4. If a credible real business-level dataset is not available, keep the current results explicitly individual-level or country-level; do not claim a business-level model.
5. Review the generated report `reports/finance_track/finance_track_insights.html` and CSV tables. It contains country wave summaries, latest-wave access extremes, 2021 correlations, and an exploratory country follow-up screen.
6. Complete a final visual/browser review of the dashboard, including phone-sized layouts and the visible scope statements.
7. Investigate the observed regional error-rate differences with domain stakeholders; do not deploy individual estimates for decisions. Descriptive subgroup metrics are not a fairness certification.

## API status

The dashboard at `/` presents the trained model estimate and aggregate country report.
`POST /predict/financial-access` loads the trained Findex pipeline from
`models/financial_inclusion.joblib` and estimates individual formal-account access from
Findex survey features. It is not a credit or business-eligibility endpoint. The binary
label uses a 0.5 threshold, and the reported probability is not claimed to be calibrated.
The aggregate `/insights` response contains country/economy-level report data only.
`GET /model/subgroups` exposes weighted observed/predicted access rates and error rates
for supported sex, income, and region subgroups in the held-out model evaluation.
These comparisons use a 0.5 threshold, omit groups with fewer than 100 test respondents,
and are descriptive—not evidence that the model is fair. The model's positive label
means reported formal financial institution account access, not loan eligibility. A
false positive means estimated access for a respondent whose observed `account_fin`
label is 0. The report now includes
unweighted Wilson intervals for subgroup false-positive rates, while clearly noting these
do not account for the complex survey design; weighted and raw confusion counts; weighted
calibration summaries; sensitivity at thresholds 0.25, 0.35, 0.5, 0.65, and 0.75; and
regional diagnostics across each of the selected model's economy-grouped cross-validation folds. The latest held-out test
split had regional false-positive rates ranging from 4.6% to 99.9% by survey-weighted
estimates (unweighted range: 9.9% to 99.9%). The 99.9% high-income result repeats in
all three selected-model grouped CV folds (99.7% to 100.0%); South Asia varies sharply
across folds, indicating validation instability for that region. Threshold changes
alter the overall and regional error tradeoffs but do not remove the disparity.
Unweighted Wilson intervals exclude complex survey design and should not be read as
design-based inference. This disparity rules out using these individual estimates to
approve or deny services. Retrain the model to regenerate diagnostics.
Start the app with `py -m uvicorn src.api.main:app --reload`; see the README for the
request fields and interactive API docs.
