.PHONY: setup test pipeline drift mlflow up down

setup:
	python -m pip install -r backend/requirements.txt -r mlops/requirements.txt

test:
	cd backend && pytest -v

pipeline:
	dvc repro

drift:
	python mlops/monitor_drift.py --current data/cloud_heavy_batch.json --output reports/drift_cloud_heavy.json

mlflow:
	cd backend && mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000

up:
	docker compose up --build -d

down:
	docker compose down
