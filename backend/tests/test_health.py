from fastapi.testclient import TestClient

from app.main import app


def test_health_responde_ok_con_base_conectada():
    client = TestClient(app)
    respuesta = client.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok", "base": "ok"}
