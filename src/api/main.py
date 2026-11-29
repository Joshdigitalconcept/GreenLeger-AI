"""FastAPI endpoints for the trained Findex financial-access model."""

import json
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "models" / "financial_inclusion.joblib"
INSIGHTS_PATH = PROJECT_ROOT / "reports" / "finance_track" / "finance_track_insights.json"
MODEL_EVALUATION_PATH = PROJECT_ROOT / "reports" / "financial_inclusion_evaluation.json"
FRONTEND_PATH = Path(__file__).resolve().parent / "static" / "index.html"
CHART_PATHS = {
    "inclusion_trend.svg": PROJECT_ROOT / "reports" / "finance_track" / "inclusion_trend.svg",
    "inclusion_vs_renewables_2021.svg": (
        PROJECT_ROOT / "reports" / "finance_track" / "inclusion_vs_renewables_2021.svg"
    ),
}
_loaded_model = None

app = FastAPI(
    title="GreenLedger AI",
    description=(
        "Decision-support analytics for financial inclusion and sustainable finance. "
        "The prediction endpoint estimates individual formal-account access from "
        "Global Findex survey features; it is not a credit-decision service."
    ),
)


@app.get("/", include_in_schema=False)
def home():
    if not FRONTEND_PATH.is_file():
        raise HTTPException(status_code=503, detail="GreenLedger web interface is unavailable.")
    return FileResponse(FRONTEND_PATH)


@app.get("/insights")
def get_insights() -> dict:
    if not INSIGHTS_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail="Finance Track insights are unavailable. Generate the report first.",
        )
    with INSIGHTS_PATH.open(encoding="utf-8") as report_file:
        return json.load(report_file)


@app.get("/model/subgroups")
def get_model_subgroups() -> dict:
    if not MODEL_EVALUATION_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail="Subgroup evaluation is unavailable. Retrain the model to generate it.",
        )
    with MODEL_EVALUATION_PATH.open(encoding="utf-8") as report_file:
        report = json.load(report_file)
    if "subgroup_metrics" not in report:
        raise HTTPException(
            status_code=503,
            detail="Subgroup evaluation is missing. Retrain the model to generate it.",
        )
    selected_model = report.get("selected_model")
    return {
        "subgroup_metrics": report["subgroup_metrics"],
        "calibration": report.get("calibration"),
        "threshold_sensitivity": report.get("threshold_sensitivity"),
        "validation": {
            "split_method": report.get("split_method"),
            "selected_model": selected_model,
            "selected_model_folds": report.get("cross_validation", {}).get(
                selected_model, {}
            ).get("folds", []),
        },
    }


@app.get("/insights/charts/{chart_name}", include_in_schema=False)
def get_insights_chart(chart_name: str):
    chart_path = CHART_PATHS.get(chart_name)
    if chart_path is None:
        raise HTTPException(status_code=404, detail="Chart not found.")
    if not chart_path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Finance Track chart is unavailable. Generate the report first.",
        )
    return FileResponse(chart_path, media_type="image/svg+xml")


class FinancialAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: int | None = Field(
        default=None,
        ge=15,
        le=120,
        description="Respondent age; use the age recorded in the survey.",
    )
    female: int | None = Field(default=None, description="Use the official Findex codebook category.")
    educ: int | None = Field(default=None, description="Use the official Findex codebook category.")
    inc_q: int | None = Field(default=None, description="Use the official Findex codebook category.")
    emp_in: int | None = Field(default=None, description="Use the official Findex codebook category.")
    urbanicity: int | None = Field(default=None, description="Use the official Findex codebook category.")
    regionwb: int | None = Field(default=None, description="Use the official Findex codebook category.")

    @model_validator(mode="after")
    def require_a_feature(self):
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("Provide at least one non-null Findex feature.")
        return self


class FinancialAccessResponse(BaseModel):
    estimated_account_access_probability: float = Field(ge=0, le=1)
    estimated_account_access: bool
    model_status: str
    limitations: list[str]


def _get_model():
    global _loaded_model
    if _loaded_model is None:
        if not MODEL_PATH.is_file():
            raise HTTPException(
                status_code=503,
                detail="Trained financial-access model is unavailable. Train it before prediction.",
            )
        _loaded_model = joblib.load(MODEL_PATH)
    return _loaded_model


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_loaded": _loaded_model is not None,
        "model_available": MODEL_PATH.is_file(),
    }


@app.post(
    "/predict/financial-access",
    response_model=FinancialAccessResponse,
)
def predict_financial_access(payload: FinancialAccessRequest) -> dict:
    """Estimate Findex account access; never use as a credit or eligibility decision."""
    model = _get_model()
    features = pd.DataFrame([payload.model_dump()])
    classes = list(model.classes_)
    if 1 not in classes:
        raise RuntimeError("The loaded model does not expose the expected positive class (1).")
    positive_class_index = classes.index(1)
    probability = float(model.predict_proba(features)[0][positive_class_index])
    return {
        "estimated_account_access_probability": probability,
        "estimated_account_access": probability >= 0.5,
        "model_status": "loaded",
        "limitations": [
            "This is an individual-level estimate trained on 2024 Global Findex survey data.",
            "It is not a prediction of loan qualification, creditworthiness, or business sustainability.",
            "The estimate is associational, not causal, and should not be used to deny or approve services.",
            "The binary estimate uses a 0.5 threshold; the probability is not presented as calibrated.",
        ],
    }
