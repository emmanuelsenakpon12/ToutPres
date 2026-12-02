import secrets

from django.conf import settings


def generate_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def send_otp(phone_number, code):
    backend = settings.SMS_BACKEND
    if backend != "console":
        raise RuntimeError(f"SMS backend non pris en charge : {backend}")
    if not settings.DEBUG:
        raise RuntimeError("Le backend SMS console est interdit hors développement.")
    # Le backend console est strictement réservé aux tests et au développement local.
    print(f"Code ToutPrès : {code}")
