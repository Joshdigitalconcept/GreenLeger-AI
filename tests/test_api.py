import numpy as np
import pytest
from fastapi import HTTPException

from src.api import main as api


class StubModel:
    classes_ = np.array([0, 1])

    def predict_proba(self, features):
        assert list(features.columns) == [
            "age",
            "female",
            "educ",
            "inc_q",
            "emp_in",
            "urbanicity",
            "regionwb",
        ]
        return np.array([[0.2, 0.8]])


def test_financial_access_endpoint_returns_scoped_probability(monkeypatch):
    monkeypatch.setattr(api, "_get_model", lambda: StubModel())
    request = api.FinancialAccessRequest(age=30, female=1)
    response = api.predict_financial_access(request)

    assert response["estimated_account_access_probability"] == 0.8
    assert response["estimated_account_access"] is True
    assert any("not a prediction of loan" in item for item in response["limitations"])


def test_prediction_returns_service_unavailable_without_model(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_loaded_model", None)
    monkeypatch.setattr(api, "MODEL_PATH", tmp_path / "missing.joblib")

    with pytest.raises(HTTPException) as error:
        api.predict_financial_access(api.FinancialAccessRequest(age=30))

    assert error.value.status_code == 503


def test_financial_access_request_rejects_empty_and_extra_fields():
    with pytest.raises(ValueError):
        api.FinancialAccessRequest()
    with pytest.raises(ValueError):
        api.FinancialAccessRequest(age=30, applicant_id="private-id")


def test_home_serves_frontend():
    response = api.home()
    assert response.path == api.FRONTEND_PATH


def test_insights_endpoint_serves_aggregate_report():
    report = api.get_insights()
    assert report["analysis_unit"] == "country/economy-year"
    assert report["latest_survey_wave"] == 2024
    assert "opportunity_screen" in report


def test_model_subgroup_endpoint_returns_only_subgroup_results(tmp_path, monkeypatch):
    report_path = tmp_path / "evaluation.json"
    report_path.write_text(
        '{"selected_model":"example","subgroup_metrics":{"by_feature":{"female":{"groups":[]}}},"calibration":{"score":0.1},"threshold_sensitivity":{"thresholds":[]},"cross_validation":{"example":{"folds":[{"regional_subgroups":{"groups":[]}}]}}}',
        encoding="utf-8",
    )
    monkeypatch.setattr(api, "MODEL_EVALUATION_PATH", report_path)

    result = api.get_model_subgroups()

    assert result["subgroup_metrics"] == {
        "by_feature": {"female": {"groups": []}}
    }
    assert result["validation"]["selected_model_folds"] == [
        {"regional_subgroups": {"groups": []}}
    ]


def test_dashboard_surfaces_subgroup_error_rate_caution():
    page = api.FRONTEND_PATH.read_text(encoding="utf-8")
    assert "renderSubgroupRisk" in page
    assert "survey-weighted regional false-positive rates" in page
    assert "do not use individual estimates to approve or deny services" in page


def test_chart_endpoint_only_serves_named_chart_assets():
    response = api.get_insights_chart("inclusion_trend.svg")
    assert response.path == api.CHART_PATHS["inclusion_trend.svg"]

    with pytest.raises(HTTPException) as error:
        api.get_insights_chart("..")
    assert error.value.status_code == 404
