# F1 — Autenticación y sesión

Objetivo: esqueleto Django 5.2 configurado por .env, login/logout, sesión persistente en BD y comando seed_demo.

Archivos permitidos:
- .gitattributes: "* text=auto eol=lf" y binarios *.png *.jpg *.jpeg *.webp
- requirements.txt: SOLO dependencias directas con versión exacta tomada de `.venv/Scripts/python -m pip freeze`: Django, django-environ, argon2-cffi, phonenumbers, Pillow, pytest, pytest-django
- pytest.ini: DJANGO_SETTINGS_MODULE = config.settings ; python_files = tests.py test_*.py ; addopts = -q
- manage.py y config/ (__init__, settings, urls, wsgi, asgi)
- accounts/ (__init__, apps, management/commands/seed_demo.py, tests/__init__.py, tests/test_auth.py, tests/test_seed_demo.py)
- templates/base.html, templates/registration/login.html, templates/home.html
- static/css/app.css (mínimo, < 40 líneas)

config/settings.py:
- django-environ: leer BASE_DIR/".env" solo si existe. DJANGO_SECRET_KEY SIN default (si falta, que falle). DEBUG = env.bool(default=False). ALLOWED_HOSTS = env.list.
- INSTALLED_APPS: auth, contenttypes, sessions, messages, staticfiles, accounts. SIN admin.
- MIDDLEWARE estándar (sin admin) + "django.contrib.auth.middleware.LoginRequiredMiddleware" justo después de AuthenticationMiddleware.
- DATABASES default = env.db("DATABASE_URL", default=sqlite en BASE_DIR/db.sqlite3). Si el ENGINE es sqlite3, añadir OPTIONS {"init_command": "PRAGMA journal_mode=WAL;", "transaction_mode": "IMMEDIATE"}. NO escribir PRAGMA foreign_keys (Django ya lo activa).
- PASSWORD_HASHERS: Argon2PasswordHasher primero, después PBKDF2PasswordHasher, PBKDF2SHA1PasswordHasher, ScryptPasswordHasher.
- AUTH_PASSWORD_VALIDATORS: los 4 por defecto; MinimumLengthValidator con min_length=12.
- Sesión: SESSION_ENGINE backends.db; SESSION_COOKIE_AGE = env.int(default=1209600); SESSION_EXPIRE_AT_BROWSER_CLOSE=False; SESSION_SAVE_EVERY_REQUEST=True; SESSION_COOKIE_HTTPONLY=True y SESSION_COOKIE_SAMESITE="Lax" FIJOS (no por env); SESSION_COOKIE_SECURE y CSRF_COOKIE_SECURE = env.bool(default=False).
- LOGIN_URL="login", LOGIN_REDIRECT_URL="home", LOGOUT_REDIRECT_URL="login".
- LANGUAGE_CODE="es", TIME_ZONE="America/Lima", USE_TZ=True, TEMPLATES DIRS=[BASE_DIR/"templates"], STATIC_URL="static/", STATICFILES_DIRS=[BASE_DIR/"static"], DEFAULT_AUTO_FIELD BigAutoField.
- DEMO_USERNAME = env(default="demo"), DEMO_PASSWORD = env(default="").

config/urls.py (solo esto):
- ""        → TemplateView home.html, name="home"
- "login/"  → auth_views.LoginView(redirect_authenticated_user=True), name="login"
- "logout/" → auth_views.LogoutView, name="logout"

Templates: base.html con bloques, link al css; si el usuario está autenticado, muestra su username y un <form method="post" action="{% url 'logout' %}"> con {% csrf_token %}. login.html: {% csrf_token %}, {{ form }} y form.non_field_errors. home.html: bienvenida + "Contactos: disponible en F2". Sin |safe, sin JS, sin CDN.

seed_demo: usa settings.DEMO_USERNAME/DEMO_PASSWORD. Si la contraseña está vacía → CommandError claro. Ejecuta validate_password (si falla → CommandError con los motivos). Crea o actualiza el usuario (set_password, is_staff=False, is_superuser=False). Idempotente. Imprime "creado"/"actualizado" + username; NUNCA imprime la contraseña.

Tests (pytest-django, usar settings/override_settings, sin leer .env):
test_auth.py:
 1. Anónimo GET "/" → 302 a /login/?next=/
 2. GET /login/ sin sesión → 200
 3. Login correcto → 302 a "/" y existe 1 fila en django_session
 4. Login con contraseña errónea y con usuario inexistente → 200 con el MISMO mensaje de error (no enumeración) y sin usuario autenticado
 5. La clave de sesión cambia al hacer login (session fixation): crear sesión anónima antes y comparar
 6. Cookie sessionid: max-age == SESSION_COOKIE_AGE, httponly y samesite Lax
 7. GET /logout/ → 405; POST /logout/ → 302 a /login/, se borra la fila de sesión y luego GET "/" → 302 a login
 8. user.password empieza con "argon2"
 9. PRAGMA foreign_keys == 1 en la conexión
test_seed_demo.py: crea el usuario; dos ejecuciones → 1 usuario; contraseña vacía → CommandError; contraseña débil ("12345678") → CommandError.
