# CLAUDE.md — Gestor de contactos HNC

Instrucciones para Claude Code en este repositorio. Léelas completas antes de cada tarea.

## Propósito y fuente de verdad

- Ejercicio HNC "Gestor de contactos": aplicación web Django + SQLite.
- La fuente de verdad es el **enunciado oficial HNC**. Las decisiones derivadas viven en `docs/specs/` (base: `docs/specs/F0-decisiones.md`).
- Si una instrucción entra en conflicto con el enunciado o con `docs/specs/`, **DETENTE y pregunta**. No resuelvas el conflicto por tu cuenta.

## Stack fijo

- Python 3.14 en `.venv` (fallback: Python 3.13).
- Django `>=5.2.8,<5.3` (LTS).
- SQLite.
- Tests con pytest + pytest-django.
- Dependencias permitidas: `django-environ`, `argon2-cffi`, `phonenumbers`, `Pillow`, `pytest`, `pytest-django`.
- Cualquier otra dependencia requiere **aprobación explícita de Gino** antes de añadirla.

## Estructura objetivo

```text
config/          settings, urls
accounts/
contacts/        models, forms, services, validators, views, urls, tests/
templates/
static/css/
```

- Modelos en inglés: `Contact`, `ContactPhone`, `ContactEmail`.
- Campos de dominio en español: `nombres`, `apellidos`, `dni`, `numero_e164`, `es_principal`.
- Mensajes al usuario en español.

## Flujo de trabajo

- Trabaja **solo** la spec vigente en `docs/specs/F<n>-*.md` y **solo** los archivos que esa spec lista.
- Cada cambio va con sus tests.
- Al terminar, reporta:
  1. Archivos tocados.
  2. Comandos ejecutados, con su salida literal.
  3. Riesgos y dudas.
- Nunca hagas commits ni push.
- Nunca leas ni edites `.env` (la referencia es `.env.example`).
- Nunca modifiques migraciones ya commiteadas: crea migraciones nuevas.

## Seguridad innegociable

- 100% ORM: prohibido `raw()`, `extra()` y SQL concatenado.
- Prohibido `|safe` y `mark_safe`.
- `{% csrf_token %}` en todo formulario POST.
- Logout solo por POST.
- `LoginRequiredMiddleware` activo; las excepciones se declaran explícitamente con `login_not_required`.
- `Argon2PasswordHasher` primero en `PASSWORD_HASHERS`.
- Secretos solo desde `.env`; nunca en código ni en el repositorio.
- El DNI nunca aparece en URLs, logs ni mensajes de log; las URLs usan la PK entera.
- Fotos fuera de `static/`, servidas solo por una vista autenticada.
- No confíes en la extensión ni en el `Content-Type` de un archivo subido.

## Reglas de datos

- Toda regla crítica en doble capa: form/service **y** constraint en BD.
- `CheckConstraint` usa `condition=` (no `check=`).
- Escrituras multi-tabla dentro de `transaction.atomic`.
- Captura `IntegrityError` y conviértelo en error de formulario.
- Borra archivos solo en `transaction.on_commit`.
- No escribas PRAGMAs a mano para claves foráneas: Django ya las activa en SQLite.

## Comandos (Windows PowerShell)

```powershell
.venv\Scripts\Activate.ps1
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
pytest -q
```

## Git (lo ejecuta Gino)

- Conventional Commits en español: `feat`, `fix`, `test`, `docs`, `chore`, `security`, `refactor`.
- Commits pequeños.
- Nunca squash, amend, rebase ni force-push.
