def test_health_reports_ok_when_database_is_up(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "reachable"}


def test_unknown_route_returns_404_in_error_format(client):
    response = client.get("/unknown-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
