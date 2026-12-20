"""Integration tests for /api/health and /api/metrics monitoring endpoints."""


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert isinstance(data["uptime_seconds"], (int, float))
    assert data["uptime_seconds"] >= 0


def test_prometheus_metrics_format(client):
    # Hit a route first so request counters/histograms are populated with normalized /api paths.
    r = client.get("/skills")
    assert r.status_code == 200

    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers.get("content-type", "")
    body = response.text
    assert "skillgap_http_requests_total" in body
    assert 'path="/api/skills"' in body
    assert "skillgap_http_request_duration_seconds_bucket" in body
    assert "skillgap_analyses_total" in body
    assert "skillgap_uptime_seconds" in body
