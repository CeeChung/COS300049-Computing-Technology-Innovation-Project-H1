# API contract, error format and model integration

AI_TEXT = ("Artificial intelligence has transformed how organisations make decisions. "
           "By analysing large volumes of data it enables more accurate predictions. "
           "However, it is important to use these systems responsibly and transparently.")


def test_health_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["model_loaded"] is True


def test_detect_returns_full_response(client):
    r = client.post("/api/v1/detect", json={"text": AI_TEXT})
    assert r.status_code == 200
    d = r.json()
    for k in ("verdict", "probability", "ci_low", "ci_high", "sentences", "features", "input", "warnings", "model_version"):
        assert k in d
    assert d["verdict"] in ("ai", "human", "uncertain")
    assert 0 <= d["probability"] <= 1
    assert len(d["features"]) == 20


def test_blank_text_is_422(client):
    r = client.post("/api/v1/detect", json={"text": "   "})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_extra_field_rejected(client):
    r = client.post("/api/v1/detect", json={"text": "hello there friend", "sneaky": 1})
    assert r.status_code == 422


def test_text_too_long_is_413(client):
    r = client.post("/api/v1/detect", json={"text": "word " * 6000})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "TEXT_TOO_LONG"


def test_short_text_warns(client):
    r = client.post("/api/v1/detect", json={"text": "This is quite short indeed."})
    assert r.status_code == 200
    assert any("fewer than 25 words" in w for w in r.json()["warnings"])


def test_error_shape_is_consistent(client):
    for path, method in [("/api/v1/missing", "get"), ("/api/v1/detect", "get")]:
        r = getattr(client, method)(path)
        body = r.json()
        assert set(body["error"]) >= {"code", "message", "request_id"}
        assert r.headers.get("x-request-id")


def test_security_headers(client):
    r = client.get("/api/v1/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "no-store" in r.headers["cache-control"]


def test_html_input_not_executed_just_scored(client):
    # the API returns the payload as plain JSON text, never rendered markup
    r = client.post("/api/v1/detect", json={"text": "<img src=x onerror=alert(1)> " * 5})
    assert r.status_code == 200
    assert "<script" not in r.text.lower()
