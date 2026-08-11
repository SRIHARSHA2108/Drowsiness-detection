from drowsy_app import create_app


def test_health_endpoint(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": tmp_path / "test.db"})
    response = app.test_client().get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_dashboard_renders(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": tmp_path / "test.db"})
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"DriverGuard AI" in response.data


def test_status_starts_stopped(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": tmp_path / "test.db"})
    status = app.test_client().get("/api/status").get_json()
    assert status["state"] == "STOPPED"
    assert status["running"] is False

