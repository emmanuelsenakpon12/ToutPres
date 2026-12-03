from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from marketplace.models import OneTimeCode, User

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


@patch("marketplace.serializers.send_otp")
def test_registration_stores_hashed_otp_and_returns_no_code(send_otp, client):
    response = client.post(
        "/api/auth/register/",
        {"phone_number": "+22912345678", "role": "client"},
        format="json",
    )

    assert response.status_code == 202
    challenge = OneTimeCode.objects.get(phone_number="+22912345678")
    code = send_otp.call_args.args[1]
    assert check_password(code, challenge.code_hash)
    assert code not in str(response.data)
    assert len(code) == 6


@patch("marketplace.serializers.send_otp")
def test_registration_rejects_non_benin_phone(send_otp, client):
    response = client.post(
        "/api/auth/register/",
        {"phone_number": "+33123456789", "role": "client"},
        format="json",
    )

    assert response.status_code == 400
    send_otp.assert_not_called()
    assert User.objects.count() == 0


@patch("marketplace.serializers.send_otp")
def test_valid_code_activates_user_once_and_returns_jwt(send_otp, client):
    client.post(
        "/api/auth/register/",
        {"phone_number": "+22912345678", "role": "provider"},
        format="json",
    )
    code = send_otp.call_args.args[1]

    response = client.post(
        "/api/auth/verify/",
        {"phone_number": "+22912345678", "role": "provider", "code": code},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["user"]["is_phone_verified"] is True
    assert "access" in response.data["tokens"]
    assert OneTimeCode.objects.get().consumed_at is not None
    replay = client.post(
        "/api/auth/verify/",
        {"phone_number": "+22912345678", "role": "client", "code": code},
        format="json",
    )
    assert replay.status_code == 400


def test_expired_code_is_rejected(client):
    user = User.objects.create_user(phone_number="+22912345678", role=User.Role.CLIENT)
    OneTimeCode.objects.create(
        phone_number=user.phone_number,
        code_hash="not-a-valid-code",
        expires_at=timezone.now() - timedelta(seconds=1),
    )

    response = client.post(
        "/api/auth/verify/",
        {"phone_number": user.phone_number, "role": "client", "code": "123456"},
        format="json",
    )

    assert response.status_code == 400


@patch("marketplace.serializers.send_otp")
def test_invalid_codes_consume_attempts_and_block_the_fifth_replay(send_otp, client):
    client.post(
        "/api/auth/register/",
        {"phone_number": "+22912345678", "role": "client"},
        format="json",
    )
    valid_code = send_otp.call_args.args[1]
    invalid_code = f"{(int(valid_code) + 1) % 1_000_000:06d}"

    for _ in range(5):
        response = client.post(
            "/api/auth/verify/",
            {"phone_number": "+22912345678", "role": "client", "code": invalid_code},
            format="json",
        )
        assert response.status_code == 400

    challenge = OneTimeCode.objects.get(phone_number="+22912345678")
    assert challenge.attempts == 5
    valid_replay = client.post(
        "/api/auth/verify/",
        {"phone_number": "+22912345678", "role": "client", "code": valid_code},
        format="json",
    )
    assert valid_replay.status_code == 400


def test_profile_requires_authentication(client):
    response = client.get("/api/profile/")
    assert response.status_code == 401


@patch("marketplace.serializers.send_otp")
def test_same_number_can_hold_a_client_and_a_provider_account(send_otp, client):
    cache.clear()  # limite de demandes partagée entre les tests
    for role in ("client", "provider"):
        response = client.post(
            "/api/auth/register/",
            {"phone_number": "+22912345678", "role": role},
            format="json",
        )
        assert response.status_code == 202

    assert User.objects.filter(phone_number="+22912345678").count() == 2

    # Chaque rôle a son propre code : demander le prestataire n'invalide pas celui du client.
    client_challenge = OneTimeCode.objects.get(phone_number="+22912345678", role="client")
    provider_challenge = OneTimeCode.objects.get(phone_number="+22912345678", role="provider")
    assert client_challenge.consumed_at is None
    assert provider_challenge.consumed_at is None

    provider_code = send_otp.call_args_list[-1].args[1]
    response = client.post(
        "/api/auth/verify/",
        {"phone_number": "+22912345678", "role": "provider", "code": provider_code},
        format="json",
    )
    assert response.status_code == 200
    assert response.data["user"]["role"] == "provider"
