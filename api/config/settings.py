import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "unsafe-local-development-key-not-for-production-12345",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "marketplace",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.cors.SimpleCorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": dj_database_url.config(
        default="postgis://toutpres:local-only-change-me@db:5432/toutpres",
        conn_max_age=60,
    )
}
AUTH_USER_MODEL = "marketplace.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Porto-Novo"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "otp_register": "5/hour",
        "otp_verify": "10/hour",
    },
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "ToutPrès API",
    "DESCRIPTION": "API de services de proximité au Bénin.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
OTP_EXPIRY_SECONDS = 300
OTP_MAX_ATTEMPTS = 5
FREE_RESPONSES_PER_MONTH = int(os.environ.get("FREE_RESPONSES_PER_MONTH", "4"))
SMS_BACKEND = os.environ.get("SMS_BACKEND", "console")
PAYMENT_BACKEND = os.environ.get("PAYMENT_BACKEND", "mock")
PAYMENT_WEBHOOK_SECRET = os.environ.get(
    "PAYMENT_WEBHOOK_SECRET",
    "local-only-mock-webhook-key-change-me",
)
PLATFORM_COMMISSION_PERCENT = int(os.environ.get("PLATFORM_COMMISSION_PERCENT", "10"))
CLIENT_CANCELLATION_FEE_PERCENT = int(os.environ.get("CLIENT_CANCELLATION_FEE_PERCENT", "10"))
PAYMENT_LINK_EXPIRY_MINUTES = int(os.environ.get("PAYMENT_LINK_EXPIRY_MINUTES", "60"))
AUTO_CONFIRMATION_HOURS = int(os.environ.get("AUTO_CONFIRMATION_HOURS", "72"))
START_CODE_MAX_FAILURES = int(os.environ.get("START_CODE_MAX_FAILURES", "3"))
NO_SHOW_CONTEST_HOURS = int(os.environ.get("NO_SHOW_CONTEST_HOURS", "24"))
NO_SHOW_DEFAULT_DELAY_HOURS = int(os.environ.get("NO_SHOW_DEFAULT_DELAY_HOURS", "24"))
NEW_PROVIDER_CAP_XOF = int(os.environ.get("NEW_PROVIDER_CAP_XOF", "25000"))
NEW_PROVIDER_MIN_SETTLED_JOBS = int(os.environ.get("NEW_PROVIDER_MIN_SETTLED_JOBS", "3"))
PUSH_BACKEND = os.environ.get("PUSH_BACKEND", "console")
NOTIFICATION_SMS_FALLBACK_MINUTES = int(os.environ.get("NOTIFICATION_SMS_FALLBACK_MINUTES", "10"))
ACTIVE_SCREEN_SECONDS = int(os.environ.get("ACTIVE_SCREEN_SECONDS", "60"))
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "toutpres-local-cache",
    }
}
