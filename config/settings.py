"""Configuración de Django para el Gestor de contactos HNC.

Todos los valores sensibles o dependientes del entorno se leen de variables de
entorno (o de BASE_DIR/.env si existe). La plantilla es .env.example.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    environ.Env.read_env(_env_file)

# --- Núcleo -----------------------------------------------------------------

# Sin valor por defecto: si falta, Django no arranca (ImproperlyConfigured).
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "contacts",
]

MIDDLEWARE = [
    # Primero, para que la CSP llegue a TODAS las respuestas (también 413/400).
    "config.middleware.CabecerasSeguridadMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Antes de Session y CSRF, que podrían leer el cuerpo de la petición.
    "config.middleware.LimiteTamanoPeticionMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

# --- Base de datos ----------------------------------------------------------

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}",
    ),
}

if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    # Una ruta SQLite relativa (p. ej. sqlite:///db.sqlite3) se ancla a BASE_DIR
    # para no depender del directorio desde el que se ejecute el comando.
    _sqlite_name = str(DATABASES["default"]["NAME"])
    if _sqlite_name != ":memory:" and not Path(_sqlite_name).is_absolute():
        DATABASES["default"]["NAME"] = BASE_DIR / _sqlite_name
    # foreign_keys NO se escribe aquí: Django ya lo activa en cada conexión SQLite.
    DATABASES["default"].setdefault("OPTIONS", {}).update(
        {
            "init_command": "PRAGMA journal_mode=WAL;",
            "transaction_mode": "IMMEDIATE",
        }
    )

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Contraseñas ------------------------------------------------------------

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Sesión y autenticación -------------------------------------------------

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=1209600)  # 14 días
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = True  # expiración deslizante
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=False)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=False)

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

# Bloqueo por fuerza bruta (accounts.forms.LoginForm): por usuario + IP, en la
# cache por defecto (LocMemCache: memoria de cada proceso, se pierde al reiniciar).
LOGIN_MAX_ATTEMPTS = env.int("LOGIN_MAX_ATTEMPTS", default=5)
LOGIN_LOCKOUT_MINUTES = env.int("LOGIN_LOCKOUT_MINUTES", default=15)

# --- Cabeceras y transporte -------------------------------------------------
# Explícitos aunque coincidan con los valores por defecto de Django 5.2.

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

# Desactivados en local (sin HTTPS). En producción con HTTPS se activan desde
# .env: SECURE_HSTS_SECONDS (p. ej. 31536000), SECURE_SSL_REDIRECT=True y las
# cookies SESSION_COOKIE_SECURE / CSRF_COOKIE_SECURE de arriba.
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=False)

# Tamaño máximo de una petición (LimiteTamanoPeticionMiddleware): la foto
# admite 2 MB; el resto es margen para los campos del formulario.
MAX_REQUEST_BYTES = 3 * 1024 * 1024

# --- Internacionalización ---------------------------------------------------

LANGUAGE_CODE = "es"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

# --- Estáticos --------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

# --- Fotos de contactos (privadas) ------------------------------------------
# Fuera de static/ y sin MEDIA_URL: solo se sirven por la vista autenticada
# contacts:foto. Una ruta absoluta en .env sustituye a BASE_DIR (pathlib).

PRIVATE_MEDIA_ROOT = BASE_DIR / env("PRIVATE_MEDIA_ROOT", default="private_media")
FOTO_MAX_BYTES = 2 * 1024 * 1024
FOTO_MAX_LADO = 1024
FOTO_MAX_PIXELES = 20_000_000

# --- Logging ----------------------------------------------------------------
# El formato solo lleva fecha, nivel y mensaje. Los mensajes del logger
# "seguridad" nunca incluyen usuario, DNI, IP ni nombres.

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "{asctime} {levelname} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "consola": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "loggers": {
        "seguridad": {
            "handlers": ["consola"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

# --- Usuario demo (comando seed_demo) ---------------------------------------

DEMO_USERNAME = env("DEMO_USERNAME", default="demo")
DEMO_PASSWORD = env("DEMO_PASSWORD", default="")
