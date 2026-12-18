# BijliRadar — Hyperlocal Power Intelligence

**Community-powered outage reporting and locality-level risk monitoring.**

[Live dashboard](https://bijliradar.amplify.app) · [GitHub repository](https://github.com/endlurinikhilbabu-hub/BijliRadar)

## Overview

BijliRadar lets community members report power outages and voltage fluctuations for a locality grid cell. Its dashboard displays locality report records and a heuristic risk indicator calculated from the rolling two-hour report summary.

The current deployment uses community-submitted reports. It does not receive live electricity-grid telemetry or verified DISCOM outage data. Risk scores are indicators, not outage probabilities or validated predictions. The grid map is illustrative and is not a geographic map.

## Features

- Submit a power-outage or voltage-fluctuation report for a grid cell, with an optional description.
- View all retrieved report records for the configured locality and a separate summary of reports in the rolling two-hour window.
- See report counts, issue breakdowns, freshness, risk levels, and evidence confidence for affected grid cells.
- View an average risk index and risk distribution across cells represented in the current two-hour summary.
- Apply a five-minute reporting cooldown per locality and grid cell.
- Use a read-only Playwright test to compare a selected cell’s displayed risk values with the API summary.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Mangum |
| API | AWS API Gateway |
| Compute | AWS Lambda |
| Persistence | Amazon DynamoDB |
| Frontend hosting | AWS Amplify Hosting |
| Tests | pytest, Playwright |

## Architecture

```text
Browser
  ├── React dashboard hosted on AWS Amplify
  └── HTTPS requests to API Gateway
        └── AWS Lambda
              └── FastAPI application (Mangum adapter)
                    └── Amazon DynamoDB
```

For report submission, the API validates the request and writes the report and its cooldown lock in a DynamoDB transaction. For summary requests, the API queries reports in the requested locality and time window, aggregates them by grid cell, calculates risk indicators, and returns the summary to the dashboard.

The Lambda entry point is `backend.main.handler`. The repository includes `Dockerfile.lambda` for building a Python 3.12 Lambda container image. AWS infrastructure and deployment settings are not provisioned by this repository.

## Risk scoring

The backend's rule-based risk engine combines report volume, issue severity, and the age of the latest report. It is not a trained model.

| Component | Calculation | Maximum |
| --- | --- | ---: |
| Report volume | `min(report_count * 20, 40)` | 40 |
| Issue severity | `min(outage_count * 15 + voltage_count * 5, 30)` | 30 |
| Recency | Based on the age of the latest report (see below) | 30 |

Recency points are assigned as follows:

| Latest report age | Points |
| --- | ---: |
| 15 minutes or less | 30 |
| More than 15 and up to 30 minutes | 20 |
| More than 30 and up to 60 minutes | 10 |
| More than 60 minutes | 5 |

The final score is the sum of the three components, capped at 100.

| Score | Risk level |
| ---: | --- |
| 0–29 | Low |
| 30–59 | Moderate |
| 60–79 | High |
| 80–100 | Critical |

Evidence confidence is based only on the number of reports for a cell: zero or one report is low, two are medium, and three or more are high. It does not verify report authenticity or represent statistical confidence.

## API

Production API base URL:

```text
https://bsjr6jmkt5.execute-api.ap-south-1.amazonaws.com
```

The frontend's configured locality is `kadiri-central`.

### Health check

```http
GET /health
```

Returns a service health response. It does not check DynamoDB availability.

### Submit a report

```http
POST /reports
Content-Type: application/json
```

Example request:

```json
{
  "locality_id": "kadiri-central",
  "grid_cell": "B2",
  "issue_type": "power_outage",
  "description": "Electricity supply interrupted"
}
```

`issue_type` must be `power_outage` or `voltage_fluctuation`. `locality_id` must be 2–50 characters, `grid_cell` 2–10 characters, and `description` is optional with a 300-character maximum.

| Status | Meaning |
| ---: | --- |
| 201 | Report created |
| 409 | A cooldown is active for this locality and grid cell |
| 422 | Request validation failed |
| 503 | The report could not be processed because of a backend or database error |

### Retrieve reports

```http
GET /reports?locality_id=kadiri-central
```

Returns the locality's report records, newest first, excluding cooldown-lock records. This endpoint is not limited to the two-hour summary window; the dashboard's report list and report count use this response.

### Retrieve the locality summary

```http
GET /reports/summary?locality_id=kadiri-central
```

Returns totals and affected grid cells for the rolling two-hour window, including report counts, issue-type counts, latest report times, risk scores, risk levels, confidence, and display status.

## Local development

### Requirements

- Python 3.12 (the Lambda container runtime used by this project)
- Node.js and npm
- AWS credentials with access to the configured DynamoDB table to run the backend

### Backend

From the repository root, create and activate a virtual environment (PowerShell example):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

Configure AWS credentials using your normal AWS CLI profile or credential chain. The backend reads `AWS_DEFAULT_REGION` (default: `ap-south-1`) and `DYNAMODB_TABLE` (default: `BijliRadarReports`).

Start the API from the repository root:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

- Health check: <http://127.0.0.1:8000/health>
- Interactive API documentation: <http://127.0.0.1:8000/docs>

### Frontend

In another terminal:

```powershell
Set-Location frontend
npm install
```

The frontend uses `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000`. To set it locally, create `frontend/.env.local`:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start Vite:

```powershell
npm run dev
```

Open <http://127.0.0.1:5173>.

## Tests and checks

Run backend unit tests from the repository root:

```powershell
python -m pytest
```

Run frontend checks from `frontend`:

```powershell
npm run lint
npm run build
```

The Playwright test directly reads the configured API summary and compares it with the dashboard's B2 risk panel. It does not submit reports or modify DynamoDB. Install Chromium if needed, then run from `frontend`:

```powershell
npx playwright install chromium
$env:BIJLIRADAR_API_URL = "https://bsjr6jmkt5.execute-api.ap-south-1.amazonaws.com"
$env:VITE_API_BASE_URL = "https://bsjr6jmkt5.execute-api.ap-south-1.amazonaws.com"
npm run test:e2e
```

Keep `BIJLIRADAR_API_URL` and `VITE_API_BASE_URL` pointed at the same API. The test requires B2 to be present in the current summary; it compares current API values rather than expecting fixed risk values.

## AWS deployment

The production dashboard is hosted at [bijliradar.amplify.app](https://bijliradar.amplify.app), and the production API is exposed through API Gateway. The backend code is structured for AWS Lambda using the Python 3.12 Lambda container base image in `Dockerfile.lambda`; it uses DynamoDB for report and cooldown-lock records.

This repository does not include infrastructure-as-code or deployment automation. Verify Lambda settings, API Gateway configuration, DynamoDB table details, and Amplify environment variables in the AWS deployment before changing or reproducing the deployment.

## Limitations

- The frontend is configured for the `kadiri-central` locality and displays an illustrative 30-cell grid (A1–F5), not a geographic map.
- Reports are community submitted and are not independently verified.
- The API does not implement user authentication.
- The application does not currently integrate live DISCOM data or grid telemetry.
- Risk scores are heuristic indicators, not probabilities or validated outage forecasts.
- Confidence is based on report count only.
- The five-minute cooldown is keyed by locality and grid cell; it is not user identity verification or a complete abuse-prevention system.
- The dashboard is a prototype and is not an emergency warning service.
- SMS and email notifications are not implemented.

## Key project files

```text
BijliRadar/
├── backend/
│   ├── main.py
│   ├── report_ingest/
│   │   └── router.py
│   ├── query_reports/
│   │   ├── aggregation.py
│   │   └── risk_engine.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── tests/
│   │   └── power-risk.spec.js
│   ├── playwright.config.js
│   ├── package.json
│   └── package-lock.json
├── Dockerfile.lambda
├── .gitignore
└── README.md
```

---

*Built for Winter Hacks × AWS Builder Center.*
