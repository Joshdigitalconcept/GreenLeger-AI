# GreenLedger AI: project proposal and impact framework

## Project summary

**GreenLedger AI is a research prototype for responsible-finance intelligence.** It
combines observed country-level financial-inclusion estimates with macroeconomic,
financial-access, and environmental indicators to help policymakers and financial
institutions frame questions about where inclusive and resource-efficient finance may
need further investigation.

It does not identify sustainable businesses, determine whether a person or business
qualifies for a loan, recommend an investment, or measure environmental impact achieved.
The current evidence identifies country-level context and exploratory follow-up cases;
business-level validation and a real-world pilot are future work.

## Problem and SDG 12 relevance

People and small businesses may lack access to appropriate formal financial services.
At the same time, financial decisions can influence production and consumption patterns,
but financial-access data alone does not show whether an activity uses resources
efficiently or causes environmental harm.

SDG 12 calls for more sustainable consumption and production. GreenLedger AI addresses
the evidence gap by bringing financial-inclusion, economic, and environmental measures
into one transparent country-level view. It is intended to help teams ask better
follow-up questions and define what evidence a sustainable-finance pilot should collect,
not to infer firm-level environmental performance from national averages.

## Objectives

1. Describe formal account ownership across Global Findex survey waves.
2. Provide a research-only individual account-access model, with the target, validation,
   subgroup error rates, and limitations disclosed.
3. Join observed Findex, IMF, and World Bank indicators at exact country/economy-year
   keys and show data coverage explicitly.
4. Surface transparent exploratory country-level combinations of inclusion gaps and
   environmental context for further research.
5. Define a future pilot measurement plan for financial access and resource efficiency.

## Prototype and intended workflow

1. A user reviews survey-wave inclusion summaries and source/coverage caveats.
2. The user explores separate country-level financial, economic, and environmental
   indicators, without creating a composite sustainability score.
3. A transparent exploratory screen highlights country-year observations for follow-up.
   It does not certify sustainability or recommend financing.
4. A future pilot would work with local financial institutions and participating
   businesses to verify financing outcomes and collect business-level resource-use
   baselines and follow-up measurements.

The current individual account-access predictor is a research demonstration only. Its
positive target class is reported formal financial institution account access, not
qualification for finance. Subgroup evaluation finds substantial regional false-positive
differences; the model must not be used to approve or deny services.

## Data and method

| Source | Current use | Unit | Important limitation |
|---|---|---|---|
| World Bank Global Findex individual microdata | Experimental `account_fin` access model | Respondent, 2024 survey | Survey-based account access is not loan qualification; country-grouped testing reveals major regional error differences |
| World Bank Global Findex country database | Inclusion levels and survey-wave summaries | Country/economy, survey year | Wave coverage and outcome definitions vary; national estimates do not describe individual firms |
| IMF Financial Access Survey | Selected access infrastructure and activity context | Economy, indicator, year | Indicator units and sector coverage vary; source rows are filtered to avoid overlapping categories |
| IMF World Economic Outlook | GDP, inflation, unemployment, and other macro context | Economy, indicator, year | Historical observations, revisions, and projections must be distinguished |
| World Bank Indicators API | Renewable-energy share, energy intensity, and CO2 context | Country, indicator, year | Coverage varies; national measures are not business practices or impact outcomes |
| Kaggle India MSME CSV | Aggregate-only descriptive profile; excluded from predictive analysis | Applicant-like records | Includes direct identifiers and sensitive fields; provenance, consent basis, synthetic status, and verified outcomes are unconfirmed |

Country-level sources are joined on exact uppercase country code and exact year. Missing
indicators are not interpolated. No Findex individual respondent is joined to country
environmental values as though they described that person's or a business's practices.

The exploratory 2021 screen contains 29 rows in the current data. It selects observations
at or below the matched sample's 25th percentile in formal account ownership and with at
least two of three separate environmental favorable percentiles at or above the matched
sample median. This is a transparent research filter, not an impact score, certification,
or finance recommendation.

## Current evidence: what has and has not been measured

**Measured in this prototype**

- Country/economy-year integration contains 772 Findex observations across the available
  survey waves, with source-specific missingness.
- In the 2021 matched-country sample, the report calculates unadjusted Spearman
  associations between formal account ownership and selected economic/environmental
  indicators. These are descriptive associations, not causal findings.
- The Findex account-access model has held-out-economy evaluation, weighted calibration
  summaries, threshold sensitivity, subgroup error counts/rates, unweighted Wilson
  intervals, and economy-grouped cross-validation diagnostics.
- The dashboard/API expose aggregate findings and label the experimental predictor's
  limitations.

**Not measured or established**

- No businesses have been screened or verified as environmentally sustainable by this
  project.
- No lending, disbursement, repayment, or additional financial access was caused by the
  prototype.
- No change in energy, water, material use, waste, or emissions has been measured.
- The country-level 2021 shortlist does not establish that investment in a country will
  improve inclusion or environmental outcomes.
- The experimental individual model is not suitable for eligibility decisions.

## Proposed impact measurement plan

All metrics below are **future pilot metrics**, not results achieved by the current
prototype. Set targets only after a partner, eligible population, baseline period, and
measurement method have been agreed. Report counts and denominators, missingness, and
disaggregation where privacy and sample sizes permit.

| Outcome area | Proposed metric and definition | Baseline and follow-up | Evidence required |
|---|---|---|---|
| Underserved people reached | Unique consenting people meeting a partner-defined underserved criterion who receive information or complete a supported application | Establish during pilot enrollment; report monthly | De-duplicated, access-controlled partner records; publish aggregate counts only |
| Business access to finance | Number and proportion of eligible participating businesses applying for, approved for, and receiving finance; report each stage separately | Pre-pilot access status; track application and disbursement dates | Verified lender decisions and disbursement records; distinguish application, approval, and receipt |
| Additional access | Difference in finance receipt or appropriate service use between the supported cohort and a suitable comparison/baseline group, with selection and uncertainty disclosed | Pre-register baseline and comparison design; follow at 6 and 12 months | Consent-based participant and comparison data; avoid causal language unless design supports it |
| Energy productivity | Energy consumed per unit of physical output (for example, kWh per item or per tonne), alongside absolute energy use | Metered or documented baseline before financing; repeat at 6 and 12 months, seasonally adjusted where appropriate | Bills, meters, production records, consistent boundaries and units |
| Water productivity | Water withdrawn or consumed per unit of physical output, alongside absolute water use | Baseline before financing; repeat at 6 and 12 months | Meter or bill records and production data; distinguish withdrawal from consumption |
| Material efficiency and waste | Material input per unit of output; waste generated and waste diverted, each with a defined mass/volume boundary | Baseline before financing; repeat at 6 and 12 months | Purchasing, production, and waste records with consistent definitions |
| Greenhouse-gas intensity | tCO2e per unit of output using a stated organizational boundary, emission factors, and scopes; report absolute emissions too | Establish a documented baseline; repeat annually or at agreed milestones | Activity data and transparent calculation method; independent verification where feasible |
| Responsible-finance safeguards | Share of participating firms with documented environmental baseline, resource-efficiency plan, and grievance channel | Record before financing and review at each milestone | Dated evidence and partner review; do not treat a self-declared plan as verified impact |
| Inclusion and outcome gaps | Differences in reach, application completion, approvals, disbursements, and resource outcomes by relevant voluntary demographic/business groups | Establish before pilot; review quarterly with privacy thresholds | Consent, lawful collection, sufficiently supported groups, restricted access, and disclosure control |

For resource outcomes, report both **intensity** (per unit of output) and **absolute
totals**. An improvement in intensity can coexist with higher total consumption if
production grows. Use consistent reporting boundaries, disclose missing data, and avoid
attributing changes to financing without an appropriate evaluation design.

## Safeguards and limitations

- Do not use the individual account-access model to determine eligibility, pricing,
  creditworthiness, or access to services.
- Do not infer business sustainability or individual environmental behavior from
  country-level indicators.
- Do not claim emissions, waste, or resource savings until measured against a defensible
  baseline with a stated method.
- Do not use or disclose the Kaggle MSME records at applicant level unless provenance,
  privacy basis, and intended use are verified.
- Preserve missingness and source definitions; do not manufacture complete coverage by
  interpolation.
- For any future pilot, establish consent, purpose limitation, security, retention,
  grievance processes, and independent review before collecting sensitive data.
- Review subgroup outcomes throughout the pilot. Metrics are monitoring tools, not
  automatic fairness guarantees.

## Expected outcomes and scalability

**Expected prototype outcome:** a reproducible, transparent research workflow and working
dashboard that demonstrates how financial inclusion and environmental context can be
examined together at country level.

**Potential future outcome:** if validated with local partners and business-level
measurements, the workflow could support targeting of research, technical assistance,
or responsible-finance pilots. Scaling would require compatible country/business data,
reliable outcome measurement, local context, privacy safeguards, and evidence that the
approach improves outcomes without creating unequal access.

## Submission positioning

> **GreenLedger AI is a responsible-finance research prototype that combines country-level financial-inclusion, economic, and environmental evidence to help institutions and policymakers identify where further inclusive and resource-efficient finance research may be valuable. It does not rate businesses, make credit decisions, or claim environmental impact.**

For the demo, show the aggregate country insights first. If showing the individual
predictor, identify it as an experimental Findex account-access model, state that it
does not predict loan qualification, and disclose the held-out regional error disparity.
Present the impact table as a plan for a future pilot, not as achieved impact.
