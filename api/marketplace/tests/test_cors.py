import pytest
from django.test import Client, override_settings

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:8081"])
def test_allowed_origin_receives_cors_headers(client):
    response = client.get("/api/categories/", HTTP_ORIGIN="http://localhost:8081")
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == "http://localhost:8081"
    assert response["Vary"] == "Origin"


@override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:8081"])
def test_unlisted_origin_receives_no_cors_headers(client):
    response = client.get("/api/categories/", HTTP_ORIGIN="http://evil.example")
    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response


@override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:8081"])
def test_preflight_from_allowed_origin_returns_204(client):
    response = client.options(
        "/api/providers/",
        HTTP_ORIGIN="http://localhost:8081",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
    )
    assert response.status_code == 204
    assert response["Access-Control-Allow-Origin"] == "http://localhost:8081"


@override_settings(CORS_ALLOWED_ORIGINS=[])
def test_no_origin_allowed_when_list_is_empty(client):
    response = client.get("/api/categories/", HTTP_ORIGIN="http://localhost:8081")
    assert "Access-Control-Allow-Origin" not in response
