"""Generate a reproducible country-level Finance Track analysis package."""

import html
import json
from pathlib import Path

import pandas as pd


INCLUSION = "formal_account_ownership_rate"
ENVIRONMENT = {
    "renewable_energy_pct": {
        "label": "Renewable energy consumption (%)",
        "favorable_column": "renewable_energy_pct_favorable_percentile",
    },
    "energy_intensity_mj_per_2021_ppp_gdp": {
        "label": "Energy intensity (MJ per 2021 PPP GDP)",
        "favorable_column": (
            "energy_intensity_mj_per_2021_ppp_gdp_favorable_percentile"
        ),
    },
    "co2_emissions_tco2e_per_capita": {
        "label": "CO2 emissions excluding LULUCF (t CO2e per capita)",
        "favorable_column": "co2_emissions_tco2e_per_capita_favorable_percentile",
    },
}

WEO_LABELS = {
    "GDP per capita (PPP)": "weo_gross_domestic_product_gdp_per_capita_purchasing_power_parity_ppp_international_dollar_icp_benchmarks_2017_2021",
    "GDP growth": "weo_gross_domestic_product_gdp_constant_prices_percent_change",
    "Inflation": "weo_all_items_consumer_price_index_cpi_period_average_percent_change",
    "Unemployment": "weo_unemployment_rate",
}


def _validate_input(frame: pd.DataFrame) -> None:
    required = {
        "country_code",
        "country_name",
        "year",
        INCLUSION,
        *ENVIRONMENT.keys(),
        *[item["favorable_column"] for item in ENVIRONMENT.values()],
    }
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise KeyError(f"Integrated country data missing columns: {missing}")
    if frame.duplicated(["country_code", "year"]).any():
        raise ValueError("Integrated data must contain unique country-year rows")


def _spearman_summary(
    frame: pd.DataFrame,
    predictor: str,
    outcome: str = INCLUSION,
) -> dict:
    data = frame[[predictor, outcome]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(data) < 3 or data[predictor].nunique() < 2 or data[outcome].nunique() < 2:
        return {
            "indicator": predictor,
            "n": int(len(data)),
            "spearman_rho": None,
            "interpretation": "Insufficient matched, varying observations.",
        }
    rho = float(data[predictor].corr(data[outcome], method="spearman"))
    if rho > 0.05:
        direction = "positive"
    elif rho < -0.05:
        direction = "negative"
    else:
        direction = "near-zero"
    return {
        "indicator": predictor,
        "n": int(len(data)),
        "spearman_rho": rho,
        "interpretation": (
            f"{direction} rank association in this country-year sample; "
            "not a causal effect."
        ),
    }


def _country_records(frame: pd.DataFrame, columns: list[str]) -> list[dict]:
    records = frame[columns].to_dict(orient="records")
    for record in records:
        for key, value in list(record.items()):
            if pd.isna(value):
                record[key] = None
            elif hasattr(value, "item"):
                record[key] = value.item()
    return records


def _svg_trend(summary: pd.DataFrame) -> str:
    width, height = 760, 390
    left, right, top, bottom = 78, 28, 38, 72
    plot_width, plot_height = width - left - right, height - top - bottom
    y_min, y_max = 0.0, 1.0
    bars = []
    for index, row in summary.reset_index(drop=True).iterrows():
        slot = plot_width / max(1, len(summary))
        x = left + slot * (index + 0.5)
        value = float(row["median"])
        bar_height = plot_height * (value - y_min) / (y_max - y_min)
        y = top + plot_height - bar_height
        bars.append((
            x,
            y,
            slot * 0.52,
            bar_height,
            int(row["year"]),
            value,
            int(row["economies"]),
        ))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        "<title id=\"title\">Median country formal account ownership by Findex survey wave</title>",
        "<desc id=\"desc\">Bars represent discrete survey waves, not a continuous annual trend. Country coverage and definitions vary.</desc>",
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="78" y="24" font-family="Arial" font-size="16" font-weight="bold" fill="#163a35">Median formal account ownership by survey wave (discrete waves)</text>',
    ]
    for fraction in (0, 0.25, 0.5, 0.75, 1):
        y = top + plot_height * (1 - fraction)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#dce5e2"/>'
        )
        parts.append(
            f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="11" fill="#445">{fraction:.0%}</text>'
        )
    for x, y, bar_width, bar_height, year, median, count in bars:
        parts.extend([
            f'<rect x="{x-bar_width/2:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" fill="#15946a"/>',
            f'<text x="{x:.1f}" y="{y-8:.1f}" text-anchor="middle" font-family="Arial" font-size="11" fill="#163a35">{median:.0%}</text>',
            f'<text x="{x:.1f}" y="{height-bottom+24}" text-anchor="middle" font-family="Arial" font-size="11" fill="#445">{year}</text>',
            f'<text x="{x:.1f}" y="{height-bottom+41}" text-anchor="middle" font-family="Arial" font-size="10" fill="#667">n={count}</text>',
        ])
    parts.extend([
        f'<text x="{width/2}" y="{height-10}" text-anchor="middle" font-family="Arial" font-size="11" fill="#445">Survey wave (country coverage and outcome definition vary)</text>',
        "</svg>",
    ])
    return "\n".join(parts)


def _svg_scatter(frame: pd.DataFrame, indicator: str) -> str:
    width, height = 760, 430
    left, right, top, bottom = 80, 35, 54, 80
    plot_width, plot_height = width - left - right, height - top - bottom
    data = frame[["country_name", INCLUSION, indicator]].copy()
    data[INCLUSION] = pd.to_numeric(data[INCLUSION], errors="coerce")
    data[indicator] = pd.to_numeric(data[indicator], errors="coerce")
    data = data.dropna()
    if data.empty:
        return "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"760\" height=\"430\"><text x=\"20\" y=\"40\">No matched observations available.</text></svg>"

    x_min, x_max = float(data[indicator].min()), float(data[indicator].max())
    if x_min == x_max:
        x_min, x_max = x_min - 1, x_max + 1
    y_min, y_max = 0.0, 1.0

    def x_pos(value: float) -> float:
        return left + (value - x_min) / (x_max - x_min) * plot_width

    def y_pos(value: float) -> float:
        return top + (1 - (value - y_min) / (y_max - y_min)) * plot_height

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>2021 formal account ownership and {html.escape(ENVIRONMENT[indicator]["label"])}</title>',
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<text x="{left}" y="25" font-family="Arial" font-size="15" font-weight="bold" fill="#163a35">Country-level comparison, 2021 (n={len(data)})</text>',
    ]
    for fraction in (0, 0.25, 0.5, 0.75, 1):
        y = top + plot_height * (1 - fraction)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e1e8e5"/>'
        )
        parts.append(
            f'<text x="{left-10}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="10" fill="#445">{fraction:.0%}</text>'
        )
    parts.append(
        f'<line x1="{left}" y1="{top+plot_height}" x2="{width-right}" y2="{top+plot_height}" stroke="#789"/>'
    )
    parts.append(
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_height}" stroke="#789"/>'
    )
    for _, row in data.iterrows():
        parts.append(
            f'<circle cx="{x_pos(float(row[indicator])):.1f}" cy="{y_pos(float(row[INCLUSION])):.1f}" r="4" fill="#138b67" fill-opacity="0.62"/>'
        )
    parts.extend([
        f'<text x="{left+plot_width/2:.1f}" y="{height-38}" text-anchor="middle" font-family="Arial" font-size="11" fill="#445">{html.escape(ENVIRONMENT[indicator]["label"])}</text>',
        f'<text x="18" y="{top+plot_height/2:.1f}" transform="rotate(-90 18 {top+plot_height/2:.1f})" text-anchor="middle" font-family="Arial" font-size="11" fill="#445">Formal account ownership</text>',
        f'<text x="{left}" y="{height-58}" font-family="Arial" font-size="10" fill="#667">Range: {x_min:.2f}–{x_max:.2f}</text>',
        "</svg>",
    ])
    return "\n".join(parts)


def generate_finance_track_report(
    input_path: str | Path = "data/processed/country_opportunity_context.csv",
    output_dir: str | Path = "reports/finance_track",
    candidate_path: str | Path = "data/processed/finance_track_opportunity_candidates.csv",
) -> dict:
    """Write aggregate findings, CSV tables, SVG charts, and a standalone HTML report."""
    source = Path(input_path)
    if not source.is_file():
        raise FileNotFoundError(f"Integrated country data not found: {source}")
    frame = pd.read_csv(source, low_memory=False)
    _validate_input(frame)
    frame["year"] = pd.to_numeric(frame.year, errors="raise").astype(int)
    frame[INCLUSION] = pd.to_numeric(frame[INCLUSION], errors="coerce")
    invalid = frame[INCLUSION].notna() & ~frame[INCLUSION].between(0, 1)
    if invalid.any():
        raise ValueError("Formal account rates must be proportions from 0 to 1")

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    wave_summary = (
        frame.groupby("year")
        .agg(
            economies=(INCLUSION, "count"),
            median=(INCLUSION, "median"),
            mean=(INCLUSION, "mean"),
            minimum=(INCLUSION, "min"),
            maximum=(INCLUSION, "max"),
        )
        .reset_index()
        .sort_values("year")
    )
    wave_summary.to_csv(output / "inclusion_by_survey_wave.csv", index=False)

    latest_year = int(frame.year.max())
    latest = frame[frame.year == latest_year].copy()
    latest = latest.dropna(subset=[INCLUSION])
    lowest = latest.nsmallest(10, INCLUSION)
    highest = latest.nlargest(10, INCLUSION)
    ranking_columns = [
        "country_code",
        "country_name",
        "year",
        INCLUSION,
        *ENVIRONMENT.keys(),
    ]
    latest_ranking = pd.concat([
        lowest.assign(access_group="lowest observed rates"),
        highest.assign(access_group="highest observed rates"),
    ]).drop_duplicates("country_code")
    latest_ranking[
        ranking_columns + ["access_group"]
    ].to_csv(output / f"country_access_extremes_{latest_year}.csv", index=False)

    environment_year = 2021
    compare = frame[frame.year == environment_year].copy()
    correlations = [
        _spearman_summary(compare, column)
        for column in ENVIRONMENT
    ]
    economic_correlations = []
    for label, column in WEO_LABELS.items():
        if column in compare:
            economic_correlations.append({
                "label": label,
                **_spearman_summary(compare, column),
            })

    if compare.empty:
        candidates = pd.DataFrame()
        candidate_threshold = None
    else:
        inclusion_threshold = float(compare[INCLUSION].quantile(0.25))
        favorability_columns = [item["favorable_column"] for item in ENVIRONMENT.values()]
        compare["environment_indicators_above_matched_median"] = (
            compare[favorability_columns].ge(0.5).sum(axis=1)
        )
        candidates = compare[
            (compare[INCLUSION] <= inclusion_threshold)
            & (compare["environment_indicators_above_matched_median"] >= 2)
        ].copy()
        candidate_columns = [
            "country_code",
            "country_name",
            "year",
            INCLUSION,
            *ENVIRONMENT.keys(),
            *favorability_columns,
            "environment_indicators_above_matched_median",
        ]
        candidates = candidates[candidate_columns].sort_values(
            [INCLUSION, "environment_indicators_above_matched_median"],
            ascending=[True, False],
        )
        candidate_threshold = inclusion_threshold

    candidate_output = Path(candidate_path)
    candidate_output.parent.mkdir(parents=True, exist_ok=True)
    candidates.to_csv(candidate_output, index=False)

    correlations_output = output / f"country_correlations_{environment_year}.csv"
    pd.DataFrame(correlations + economic_correlations).to_csv(
        correlations_output,
        index=False,
    )

    trend_svg = _svg_trend(wave_summary)
    trend_path = output / "inclusion_trend.svg"
    trend_path.write_text(trend_svg, encoding="utf-8")
    scatter_path = output / "inclusion_vs_renewables_2021.svg"
    scatter_path.write_text(
        _svg_scatter(compare, "renewable_energy_pct"),
        encoding="utf-8",
    )

    rank_2021 = compare[
        ["country_code", "country_name", INCLUSION, *ENVIRONMENT.keys()]
    ].dropna(subset=[INCLUSION]).copy()
    rank_2021 = rank_2021.sort_values(INCLUSION)
    lowest_examples = _country_records(
        rank_2021.head(5),
        ["country_code", "country_name", INCLUSION],
    )
    highest_examples = _country_records(
        rank_2021.tail(5).sort_values(INCLUSION, ascending=False),
        ["country_code", "country_name", INCLUSION],
    )

    report = {
        "source_file": str(source),
        "analysis_unit": "country/economy-year",
        "findex_measure": (
            "fiaccount_t_d, formal financial-institution account ownership "
            "estimate; represented as a 0-1 proportion."
        ),
        "survey_wave_summary": _country_records(
            wave_summary,
            ["year", "economies", "median", "mean", "minimum", "maximum"],
        ),
        "latest_survey_wave": latest_year,
        "latest_wave_economies": int(len(latest)),
        "latest_wave_lowest_access_examples": lowest_examples,
        "latest_wave_highest_access_examples": highest_examples,
        "environment_comparison_year": environment_year,
        "environment_correlations_with_account_ownership": correlations,
        "economic_correlations_with_account_ownership": economic_correlations,
        "opportunity_screen": {
            "screening_year": environment_year,
            "definition": (
                "Exploratory follow-up list: country-year rows at or below the "
                "25th percentile of observed formal account ownership and at least "
                "two of three measured environmental favorable percentiles at or "
                "above 0.5."
            ),
            "inclusion_rate_threshold": candidate_threshold,
            "candidate_rows": int(len(candidates)),
            "candidate_file": str(candidate_output),
            "is_investment_recommendation": False,
        },
        "charts": [
            str(trend_path),
            str(scatter_path),
        ],
        "latest_extremes_table": str(output / f"country_access_extremes_{latest_year}.csv"),
        "limitations": [
            "Survey-wave means/medians are unweighted across economy-level estimates, not global adult-population estimates.",
            "Country/economy coverage varies by wave; 2022 has unusually few overall-country observations.",
            "The 2024 Findex account definition changed; comparisons over time are descriptive and not a clean causal trend.",
            "Environment indicators are country-level, not firm or individual practices.",
            "Only matched observed years are used; no interpolation is performed.",
            "Spearman associations are descriptive, unadjusted, and not causal.",
            "The candidate screen is an exploratory shortlist based on transparent independent thresholds, not a composite sustainability score or investment recommendation.",
            "The Kaggle MSME candidate is excluded because its provenance and privacy basis remain unverified.",
        ],
    }
    report_path = output / "finance_track_insights.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    _write_html(report, output / "finance_track_insights.html")
    return report


def _write_html(report: dict, destination: Path) -> None:
    def table(headers: list[str], rows: list[list[str]]) -> str:
        head = "".join(f"<th>{html.escape(value)}</th>" for value in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{html.escape(value)}</td>" for value in row) + "</tr>"
            for row in rows
        )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    wave_rows = []
    for row in report["survey_wave_summary"]:
        wave_rows.append([
            str(row["year"]),
            str(row["economies"]),
            f"{row['median']:.1%}",
            f"{row['mean']:.1%}",
        ])
    correlation_rows = []
    for item in report["environment_correlations_with_account_ownership"]:
        correlation_rows.append([
            ENVIRONMENT[item["indicator"]]["label"],
            str(item["n"]),
            "Not available" if item["spearman_rho"] is None else f"{item['spearman_rho']:.3f}",
            item["interpretation"],
        ])
    candidate = report["opportunity_screen"]
    warning_items = "".join(
        f"<li>{html.escape(item)}</li>" for item in report["limitations"]
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GreenLedger AI | Finance Track insights</title>
<style>
body{{font-family:Arial,sans-serif;max-width:1080px;margin:32px auto;padding:0 20px;color:#183a34;line-height:1.55}}
h1,h2{{color:#12684f}} .notice{{background:#f1f7f4;padding:14px 18px;border-left:5px solid #15946a}}
table{{border-collapse:collapse;width:100%;margin:16px 0 28px}}th,td{{border:1px solid #d5e0dc;padding:8px;text-align:left}}th{{background:#edf5f1}}
img{{max-width:100%;height:auto;border:1px solid #e1e8e5;margin:8px 0 24px}}
.small{{color:#536761;font-size:.92em}} code{{background:#f1f4f3;padding:2px 4px}}
</style></head><body>
<h1>GreenLedger AI: Finance Track country insights</h1>
<p class="notice"><strong>Decision-support research only.</strong> Country-level findings do not describe an individual or business. Correlations are not causal. This report does not recommend credit or investment decisions.</p>
<h2>Financial inclusion across survey waves</h2>
<p>The chart and table show unweighted summaries across available country/economy estimates using the Findex formal financial-institution account ownership field. Bars show discrete survey waves, not a continuous annual time series.</p>
<img src="inclusion_trend.svg" alt="Median formal account ownership by survey wave">
{table(["Survey year","Economies","Median estimate","Mean estimate"],wave_rows)}
<h3>Lowest and highest observed rates in {report["latest_survey_wave"]}</h3>
<p>These are country/economy-level survey estimates and do not rank individuals or businesses.</p>
{table(["Lowest-access economy","Account estimate"],[[item["country_name"], f'{item[INCLUSION]:.1%}'] for item in report["latest_wave_lowest_access_examples"]])}
{table(["Highest-access economy","Account estimate"],[[item["country_name"], f'{item[INCLUSION]:.1%}'] for item in report["latest_wave_highest_access_examples"]])}
<h2>Inclusion and environmental context (2021)</h2>
<p>Spearman associations are computed only over country-years with both values observed. They are descriptive and unadjusted.</p>
<img src="inclusion_vs_renewables_2021.svg" alt="Account ownership compared with renewable energy use">
{table(["Indicator","Matched n","Spearman rho","Interpretation"],correlation_rows)}
<h2>Exploratory country follow-up screen</h2>
<p>{candidate["candidate_rows"]} country-year rows meet both stated thresholds in {candidate["screening_year"]}: account ownership at or below the observed 25th percentile (threshold {candidate["inclusion_rate_threshold"]:.1%}) and at least two of three environmental favorable percentiles at or above the matched-country median. The indicators remain separate; this rule is a research shortlist only—not a sustainability certification, investment recommendation, or business-level assessment.</p>
<p>Candidate table: <code>{html.escape(candidate["candidate_file"])}</code></p>
<h2>Limitations</h2><ul>{warning_items}</ul>
<p class="small">Companion machine-readable report: <code>finance_track_insights.json</code>. CSV tables and SVG charts are in this report folder.</p>
</body></html>"""
    destination.write_text(document, encoding="utf-8")
