import copy

import pytest

RESULT = {"pod": "Anakin Skywalker", "position": {"x": -100.0, "y": 75.5}, "metrics": "590C,1MWh,110C,60%"}

# Lecturas consistentes: el pod está en (-100, 75.5).
BODIES = {
    "antena0": {"pod": "Anakin Skywalker", "distance": 485.6956, "message": ["590C", "1MWh", "110C", ""]},
    "antena1": {"pod": "Anakin Skywalker", "distance": 266.0832, "message": ["590C", "", "110C", "60%"]},
    "antena2": {"pod": "Anakin Skywalker", "distance": 600.5, "message": ["1MWh", "", "60%", ""]},
}

# El mismo pod en el formato del Nivel 2.
PAYLOAD = {
    "antenas": [
        {"name": name, "pod": body["pod"], "distance": body["distance"], "metrics": body["message"]}
        for name, body in BODIES.items()
    ]
}


def payload_with(index: int, **changes) -> dict:
    payload = copy.deepcopy(PAYLOAD)
    payload["antenas"][index].update(changes)
    return payload


def post_all(client, bodies=BODIES):
    for antenna, body in bodies.items():
        assert client.post(f"/podhealth_split/{antenna}", json=body).status_code == 201


# --- Nivel 2: POST /podhealth/ -----------------------------------------------


def test_podhealth_returns_position_and_metrics(client):
    response = client.post("/podhealth/", json=PAYLOAD)

    assert response.status_code == 200
    assert response.json() == RESULT


def test_statement_example_returns_404(client):
    # Las distancias del ejemplo de la consigna (210, 225.5, 252.7) no se cruzan en ningún punto.
    payload = payload_with(0, distance=210.0)
    payload["antenas"][1]["distance"] = 225.5
    payload["antenas"][2]["distance"] = 252.7

    assert client.post("/podhealth/", json=payload).status_code == 404


def test_podhealth_missing_antenna_returns_404(client):
    response = client.post("/podhealth/", json={"antenas": PAYLOAD["antenas"][:2]})

    assert response.status_code == 404
    assert "No hay suficiente información" in response.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [payload_with(2, name="antena9"), payload_with(2, name="antena0"), payload_with(2, pod="Sebulba")],
    ids=["antena desconocida", "antena repetida", "pods distintos"],
)
def test_inconsistent_readings_return_400(client, payload):
    assert client.post("/podhealth/", json=payload).status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"antenas": []},
        payload_with(0, distance=-1),
        payload_with(0, metrics=["5,90C", "", "", ""]),
        payload_with(0, metrics=[""] * 21),
    ],
    ids=["sin antenas", "distancia negativa", "coma en una métrica", "demasiadas métricas"],
)
def test_malformed_payload_returns_422(client, payload):
    assert client.post("/podhealth/", json=payload).status_code == 422


# --- Nivel 3: /podhealth_split/ ----------------------------------------------


def test_split_post_stores_reading_with_normalized_antenna(client):
    response = client.post("/podhealth_split/Antena0", json=BODIES["antena0"])

    assert response.status_code == 201
    assert response.json() == {"antena": "antena0", **BODIES["antena0"]}


def test_split_get_returns_result_once_every_antenna_reported(client):
    post_all(client)

    response = client.get("/podhealth_split/")

    assert response.status_code == 200
    assert response.json() == RESULT


def test_split_get_without_enough_information_returns_404(client):
    assert client.get("/podhealth_split/").status_code == 404

    client.post("/podhealth_split/antena0", json=BODIES["antena0"])
    client.post("/podhealth_split/antena1", json=BODIES["antena1"])
    response = client.get("/podhealth_split/")

    assert response.status_code == 404
    assert "faltan lecturas de antena2" in response.json()["detail"]


def test_split_new_reading_replaces_previous_one(client):
    client.post("/podhealth_split/antena0", json={**BODIES["antena0"], "distance": 1.0})  # lectura errónea
    post_all(client)  # la corrige

    assert client.get("/podhealth_split/").status_code == 200


def test_split_get_defaults_to_latest_pod_or_uses_query(client):
    post_all(client)
    client.post("/podhealth_split/antena0", json={**BODIES["antena0"], "pod": "Sebulba"})

    # Sebulba fue el último en reportar y solo tiene una antena.
    assert client.get("/podhealth_split/").status_code == 404
    assert client.get("/podhealth_split/", params={"pod": "Anakin Skywalker"}).json() == RESULT


def test_split_unknown_antenna_returns_400(client):
    assert client.post("/podhealth_split/antena9", json=BODIES["antena0"]).status_code == 400


# --- Autenticación (X-API-Key) -------------------------------------------------


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "clave-incorrecta"}], ids=["sin clave", "clave incorrecta"])
@pytest.mark.parametrize(
    "method, url, body",
    [
        ("POST", "/podhealth/", PAYLOAD),
        ("POST", "/podhealth_split/antena0", BODIES["antena0"]),
        ("GET", "/podhealth_split/", None),
    ],
)
def test_endpoints_without_valid_api_key_return_401(anonymous_client, headers, method, url, body):
    response = anonymous_client.request(method, url, json=body, headers=headers)

    assert response.status_code == 401
    assert response.json() == {"detail": "API key inválida o ausente"}


def test_health_does_not_require_api_key(anonymous_client):
    assert anonymous_client.get("/health").status_code == 200
