"""
Django settings for the EUnited project.

Development defaults: a local PostgreSQL database (see docker-compose.yml) and emails
printed to the console. For production, set the environment variables listed in README.md.
"""
import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# Production is recognised by DJANGO_SECRET_KEY being set. Without it the project runs in
# development mode (debug on, insecure key). With it, debug is off unless DJANGO_DEBUG=1,
# so forgetting DJANGO_DEBUG on the server can't leave debug pages switched on.
_secret_key_from_env = os.environ.get("DJANGO_SECRET_KEY", "")
SECRET_KEY = _secret_key_from_env or "dev-only-insecure-key-change-me-before-deploying"
DEBUG = os.environ.get("DJANGO_DEBUG", "0" if _secret_key_from_env else "1") == "1"
if not DEBUG and not _secret_key_from_env:
    raise ImproperlyConfigured("DJANGO_DEBUG=0 needs DJANGO_SECRET_KEY to be set (see README).")
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # EUnited apps
    "accounts",
    "pulse",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "eunited.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "pulse.context_processors.notifications",
                "pulse.context_processors.posts_language",
            ],
        },
    },
]

WSGI_APPLICATION = "eunited.wsgi.application"

# PostgreSQL in development too, so nothing behaves differently once the site is live.
# Without DATABASE_URL it connects to the local database from docker-compose.yml.
DATABASES = {
    "default": dj_database_url.config(
        default="postgres://eunited:eunited@localhost:5432/eunited",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "pulse:feed"
LOGOUT_REDIRECT_URL = "pulse:feed"

# The site speaks English, Croatian and Italian. The language comes from the picker in the
# header (a cookie), otherwise from the browser's language. Texts are in locale/; posts are
# translated when they are imported (see pulse/translation.py).
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("hr", "Hrvatski"), ("it", "Italiano")]
LOCALE_PATHS = [BASE_DIR / "locale"]
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Emails (account confirmation, reminders) are printed in the terminal during development.
EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "EUnited <no-reply@eunited.local>")

# Public address of the site, used for links in emails sent outside a web request (reminders).
SITE_URL = os.environ.get("DJANGO_SITE_URL", "http://localhost:8000")

# --- EUnited settings ---------------------------------------------------------
# How many days ahead the "Closing soon" strip looks.
PULSE_CLOSING_SOON_DAYS = 7
# Reminders are sent this many days before a deadline or event start.
PULSE_REMINDER_DAYS = [3, 1]
# Posts per page in the feed.
PULSE_PAGE_SIZE = 12
# Most posts the importer takes from one source in one run.
PULSE_IMPORT_LIMIT = 20

# Posts are machine-translated into the other site languages when they are imported (and by
# "python manage.py translate_posts"). With DEEPL_API_KEY set, DeepL translates; without it,
# Google Translate's public endpoint does (fine for development). See pulse/translation.py.
DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY", "")
# Tests never call a translation service.
PULSE_AUTO_TRANSLATE = os.environ.get("PULSE_AUTO_TRANSLATE", "1") == "1" and "test" not in sys.argv[1:2]

# --- Comments -------------------------------------------------------------------
# Date of the current community rules (pulse/templates/pulse/rules.html). Change it whenever
# the rules change: every student then has to accept them again before their next comment.
PULSE_RULES_VERSION = "2026-12-08"
# A student has to wait this many seconds between two comments.
PULSE_COMMENT_MIN_SECONDS = 30
# A comment with more links than this is refused.
PULSE_COMMENT_MAX_LINKS = 2
# A visible comment is taken down until a moderator checks it once this many students report it.
PULSE_COMMENT_REPORTS_TO_HOLD = 3
# Optional automatic check of every comment by an outside service. Off when empty.
# "pulse.moderation.openai_classifier" sends the text of each comment to OpenAI's free
# Moderation API and needs OPENAI_API_KEY. Read "Comments" in README.md before switching it on:
# comments leave this server, so the privacy policy has to say so.
PULSE_COMMENT_CLASSIFIER = os.environ.get("PULSE_COMMENT_CLASSIFIER", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
