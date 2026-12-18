def calculate_cell_risk(
    report_count: int,
    outage_count: int,
    voltage_count: int,
    latest_report_age_minutes: float,
) -> dict:
    if min(
        report_count,
        outage_count,
        voltage_count,
        latest_report_age_minutes,
    ) < 0:
        raise ValueError("Inputs cannot be negative")
    if report_count != outage_count + voltage_count:
        raise ValueError(
            "Report count must equal outage_count + voltage_count"
        )
    if report_count == 0:
        return {
            "risk_score": 0,
            "risk_level": "low",
            "confidence": "low",
        }

    # 1. Report volume: maximum 40 points
    volume_score = min(report_count * 20, 40)

    # 2. Issue severity: maximum 30 points
    severity_score = min(
        outage_count * 15 + voltage_count * 5,
        30,
    )

    # 3. Report recency: maximum 30 points
    if latest_report_age_minutes <= 15:
        recency_score = 30
    elif latest_report_age_minutes <= 30:
        recency_score = 20
    elif latest_report_age_minutes <= 60:
        recency_score = 10
    else:
        recency_score = 5

    # Combine all components
    risk_score = min(
        round(volume_score + severity_score + recency_score),
        100,
    )

    # Classify risk level
    if risk_score >= 80:
        risk_level = "critical"
    elif risk_score >= 60:
        risk_level = "high"
    elif risk_score >= 30:
        risk_level = "moderate"
    else:
        risk_level = "low"

    # Estimate confidence from supporting report volume
    if report_count >= 3:
        confidence = "high"
    elif report_count == 2:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "confidence": confidence,
    }