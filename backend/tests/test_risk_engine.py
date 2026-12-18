import pytest

from backend.query_reports.risk_engine import calculate_cell_risk


def test_zero_reports_returns_low_risk():
    result = calculate_cell_risk(0, 0, 0, 0)

    assert result == {
        "risk_score": 0,
        "risk_level": "low",
        "confidence": "low",
    }


def test_single_recent_outage():
    result = calculate_cell_risk(1, 1, 0, 10)

    assert result["risk_score"] == 65
    assert result["risk_level"] == "high"
    assert result["confidence"] == "low"


def test_single_voltage_fluctuation():
    result = calculate_cell_risk(1, 0, 1, 45)

    assert result["risk_score"] == 35
    assert result["risk_level"] == "moderate"


def test_multiple_recent_outages():
    result = calculate_cell_risk(2, 2, 0, 20)

    assert result["risk_score"] == 90
    assert result["risk_level"] == "critical"
    assert result["confidence"] == "medium"


def test_high_report_volume():
    result = calculate_cell_risk(3, 3, 0, 5)

    assert result["risk_score"] == 100
    assert result["risk_level"] == "critical"
    assert result["confidence"] == "high"


def test_negative_inputs_are_rejected():
    with pytest.raises(ValueError, match="Inputs cannot be negative"):
        calculate_cell_risk(-1, -1, 0, 10)


def test_inconsistent_report_counts_are_rejected():
    with pytest.raises(ValueError, match="Report count must equal"):
        calculate_cell_risk(2, 1, 0, 10)
