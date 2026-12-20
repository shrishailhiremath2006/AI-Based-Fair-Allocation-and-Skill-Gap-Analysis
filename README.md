# AI-Based Fair Allocation and Skill Gap Analysis (SkillGap AI)

An MLOps-driven platform that analyzes resumes against job descriptions, identifies skill gaps, generates dependency-ordered learning roadmaps and interview questions, and performs fair, capacity-constrained candidate-to-role allocation with equity auditing.

---

## Key Features

- **Deterministic Skill-Gap Engine** (`backend/lib/engine.py`, `backend/lib/skills.py`):
  - Catalogue of **95 technical skills** across **7 weighted categories** (languages `0.30`, frameworks `0.25`, databases `0.15`, cloud & DevOps `0.15`, architecture `0.08`, testing `0.04`, tooling `0.03`).
  - Longest-alias-first word-boundary matching with span masking, required vs. preferred section weighting, and adjacent partial-credit scoring.
  - Readiness score combining match (`45%`), technical (`20%`), experience (`15%`), project (`10%`), and keyword coverage (`10%`).
- **Learning Roadmap & Interview Questions**: Dependency-ordered roadmap with estimated effort and tiered interview questions (`backend/lib/questions.py`, `backend/lib/resources.py`).
- **Fair Candidate Allocation** (`backend/lib/allocation.py`):
  - Capacity-constrained maximum-weight bipartite matching via the **Hungarian algorithm** (`_max_weight_bipartite_match`).
  - Blind identity masking during scoring, minimum-score filtering, and cohort parity auditing using **Jain's Fairness Index**, **Disparate Impact Ratio**, and an envy check.
- **Full-Stack Web Platform**: FastAPI backend (`backend/server.py`) with MongoDB (automatic persistent local file fallback when MongoDB is unavailable) and a React + TypeScript + Vite frontend (`frontend/`).

---

## MLOps Layer

| Tool | Purpose | Files |
| :--- | :--- | :--- |
| **DVC** | Reproducible 3-stage pipeline (`export_dataset` → `evaluate`, `drift_check`) and parameter tracking | `dvc.yaml`, `dvc.lock`, `params.yaml` |
| **MLflow** | Experiment tracking (params, metrics, tags, step-series charts, PNG plots, artifacts) and `@mlflow.trace` spans in `skillgap-engine-evaluation` | `mlops/evaluate.py`, `backend/mlflow.db` |
| **PSI Drift Monitor** | Detects skill-category distribution shift between reference and incoming job descriptions | `mlops/monitor_drift.py`, `data/cloud_heavy_batch.json` |
| **pytest & flake8** | 20 automated unit, allocation, API, and monitoring tests + static checks | `backend/tests/`, `.github/workflows/ci.yml` |
| **Prometheus & Grafana** | `/api/health` probe, `/api/metrics` Prometheus endpoint, scrape config, provisioned datasource | `backend/lib/monitoring.py`, `monitoring/` |
| **Docker & Compose** | Containerized `mongo`, `backend`, `frontend` (nginx), `mlflow`, `prometheus`, `grafana` | `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml` |
| **GitHub Actions** | CI workflow (`backend-tests`, `mlops-pipeline`, `frontend-build`, `docker-images`) + weekly drift workflow | `.github/workflows/ci.yml`, `.github/workflows/drift-monitor.yml` |

---

## Quick Start (Local Development)

### 1. Install Python dependencies
```powershell
python -m pip install -r backend/requirements.txt -r mlops/requirements.txt
```

### 2. Run the Backend API (Terminal 1)
```powershell
cd backend
uvicorn server:app --reload --host 0.0.0.0 --port 8001
```
- Health: `http://127.0.0.1:8001/api/health`
- Prometheus metrics: `http://127.0.0.1:8001/api/metrics`
- Swagger docs: `http://127.0.0.1:8001/docs`

### 3. Run the Frontend (Terminal 2)
```powershell
cd frontend
npm install
npm run dev
```
- App: `http://localhost:5173`

### 4. Run Automated Tests (Terminal 3, with backend running)
```powershell
cd backend
pytest -v
```

---

## MLOps Commands

Run from the **project root**:

```powershell
# Visualize and reproduce the DVC pipeline
dvc dag
dvc repro

# Test data drift on the simulated cloud-heavy batch
python mlops/monitor_drift.py --current data/cloud_heavy_batch.json --output reports/drift_cloud_heavy.json

# Run evaluation with quality-gate check (example: failing gate test)
cd backend
python ..\mlops\evaluate.py --fairness-mode balanced_parity --min-score 85 --no-fail
```

### Launch MLflow UI
```powershell
cd backend
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```
Open `http://127.0.0.1:5000`:
- **`GenAI` → `skillgap-engine-evaluation` → `Traces`**: 9-span pipeline execution traces.
- **`Model training` → `skillgap-engine-evaluation` → `Runs`**: run comparison, `Model metrics` line charts, and `Artifacts/plots/` PNG charts.

### Run the Full Stack with Docker Compose
*(Requires Docker Desktop)*
```powershell
docker compose up --build
```
Services: Frontend (`:3000`), Backend (`:8001`), MLflow (`:5000`), Prometheus (`:9090`), Grafana (`:3001`), MongoDB (internal).

---

## Project Structure

```text
.
├── backend/
│   ├── lib/            # engine, skills, allocation, monitoring, db, auth
│   ├── models/         # Pydantic schemas
│   ├── routers/        # auth, skillgap, allocation
│   ├── tests/          # 20 pytest tests (engine, allocation, API, monitoring)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── seed.py
│   └── server.py
├── frontend/           # React + TypeScript + Vite + Tailwind + nginx
├── mlops/              # export_dataset.py, evaluate.py, monitor_drift.py
├── monitoring/         # Prometheus config & Grafana datasource provisioning
├── .github/workflows/  # ci.yml & drift-monitor.yml
├── data/               # Exported demo dataset & cloud_heavy_batch.json
├── metrics/            # DVC-tracked metrics/metrics.json
├── reports/            # evaluation_details.json, drift reports, plots/
├── dvc.yaml
├── dvc.lock
├── params.yaml
├── docker-compose.yml
└── Makefile
```

---

## Author

**Shrishail Hiremath** (1NH25AI415) & **Jayanth M Arkachari** (1NH25AI402)  
Dept. of Artificial Intelligence & Machine Learning, New Horizon College of Engineering, Bengaluru
