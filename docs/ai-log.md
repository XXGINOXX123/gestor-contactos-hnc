# Bitácora de uso de IA

Solo eventos reales; nada inventado.

## Plantilla de entrada

Copia este bloque al final del archivo por cada evento real, en orden cronológico.

```markdown
### AAAA-MM-DD HH:MM — F<n>

- **Fecha/hora (Lima):**
- **Fase:**
- **Herramienta:** Claude Project | Claude Code
- **Qué pedí:** (resumen o enlace a spec)
- **Qué propuso la IA:**
- **Aceptado / Corregido / Descartado y por qué:**
- **Evidencia:** (comando + salida resumida)
- **Commit:** (hash)
```
## Entradas

### 2026-12-10 09:55 — F0

- **Fecha/hora (Lima):** 2026-12-10, 08:16–10:00
- **Fase:** F0 · Decisiones y repositorio base
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, Git Bash)
- **Qué pedí:** a Claude Project, la síntesis del enunciado, las decisiones R1–R8, sesión, extras, cronograma y un prompt; a Claude Code, crear solo .gitignore, .env.example, CLAUDE.md, docs/ai-log.md y docs/specs/F0-decisiones.md, sin código ni commits.
- **Qué propuso la IA:** Claude Project propuso foto obligatoria (A), medios mínimos estrictos (≥1 teléfono y ≥1 correo), permitir teléfonos/correos repetidos en otro contacto y los extras E1 papelera, E2 tipo Cliente/Proveedor/Ambos y E3 bloqueo por intentos fallidos; los confirmé. Claude Code creó los 5 archivos y avisó de tres cosas: redactó por su cuenta las celdas "Por qué"/"Trade-off" de varias filas (mi bloque solo traía las de ADR-01, ADR-04 y R6); añadió 3 líneas que no pedí (cabecera en .env.example, instrucción en ai-log, cabecera en F0-decisiones); y la regla `env/` del .gitignore ignora cualquier carpeta llamada env en el repo.
- **Aceptado / Corregido / Descartado y por qué:**
  - Aceptado: las celdas redactadas por el agente, tras revisar fila por fila (en especial R1, R5, Sesión y E3), y las 3 líneas extra, porque aclaran el uso.
  - Aceptado sin cambios: la regla `env/`, porque el proyecto solo usa `.venv/` y no habrá carpetas llamadas env.
  - Corregido (mi plan): yo pensaba activar `PRAGMA foreign_keys=ON` a mano; Claude Project indicó que Django ya lo hace en SQLite. Pendiente de verificar con un test en F1.
  - Corregido (error de Claude Project): su prompt esperaba `exit=1` en `git check-ignore -v .env.example`; Claude Code explicó que con `-v` el patrón negado `!.env.example` devuelve 0. Además, el prompt usaba `$LASTEXITCODE` (PowerShell) y el agente ejecuta en Git Bash, así que se usó `$?`.
- **Evidencia:** `git check-ignore -v` → 7/7 rutas sensibles ignoradas; `git status --short` → `?? .env.example`; `git check-ignore -q .env.example` → exit=1; `git ls-remote origin` → vacío.
- **Commit:** `chore: inicializa repositorio con reglas del agente, decisiones F0 y plantilla de ai-log` (el hash se anotará en la entrada F1)

### 2026-12-10 12:30 — F1

- **Fecha/hora (Lima):** 2026-12-10, 10:45–12:30
- **Fase:** F1 · Esqueleto Django, login/logout, sesión persistente y seed_demo
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code; ejecuta en PowerShell, no en Git Bash como asumía CLAUDE.md)
- **Qué pedí:** a Claude Project, mini-spec y prompt de F1; a Claude Code, crear docs/specs/F1-auth-sesion.md e implementarla. Commit de F0: 6ce86a8.
- **Qué propuso la IA:** Claude Code creó settings por .env (django-environ), LoginRequiredMiddleware, Argon2, min_length=12, sesión en BD con cookie de 14 días, SQLite con WAL e IMMEDIATE, login/logout, seed_demo y 14 tests. Además: dos `__init__.py` en management/ (necesarios para el comando), ruta de SQLite anclada a BASE_DIR, campo oculto `next` y tests extra (cookie, borrado de la sesión anónima, contraseña nunca impresa).
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido (error de Claude Project): la spec pedía `{{ form }}` y `form.non_field_errors`, lo que muestra el error dos veces; Claude Code lo detectó y renderizó los campos uno a uno.
  - Descartado: el conftest.py que sugirió Claude Code para tests sin .env; basta con documentar `copy .env.example .env` en el README.
  - Aprobé cada archivo y comando uno a uno (opción "Yes"); rechacé los permisos amplios ("allow all edits" y permiso permanente para .venv/Scripts/python) porque un script de Python podría leer .env.
  - Rechacé que la extensión de Python de VS Code inyectara .env en las terminales, para no exponer secretos a la terminal del agente.
- **Incidentes reales y cómo los resolví:**
  - El primer `pip install` se ejecutó con la .venv desactivada y se instaló en el Python global ("Defaulting to user installation"); lo repetí dentro de la .venv.
  - La SECRET_KEY quedó visible dos veces en capturas (y la primera contenía `$`); la regeneré con `secrets.token_urlsafe(50) | clip` para que no aparezca en pantalla.
  - Pegué por error la clave en .env.example; `git status` mostró `M .env.example` y lo revertí con `git restore` antes de cualquier commit.
- **Evidencia:** Python 3.14.0 compatible (wheels cp314 de Pillow y cffi). `check` → sin problemas; `makemigrations --check` → No changes detected; `pytest` → 14 passed; `PRAGMA foreign_keys` → 1; `journal_mode` → wal; findstr confirma middleware, Argon2, min_length 12 y cookies fijas, sin `|safe` ni admin; sin BOM; `git status --ignored` → .env, db.sqlite3 y .venv ignorados; seed_demo → "Usuario demo creado: demo"; prueba manual 5/5 (redirección al login, login, la sesión sobrevive al reinicio de runserver, logout POST, error genérico).
- **Commit:** `feat: agrega esqueleto Django con login, logout y sesión persistente en BD`

### 2026-12-10 16:40 — F2a

- **Fecha/hora (Lima):** 2026-12-10, 16:05–16:40
- **Fase:** F2a · Modelos Contact/ContactPhone/ContactEmail, constraints en BD y validadores
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Project, dividir F2 en F2a (modelos) y F2b (CRUD), y la spec F2a; a Claude Code, crear docs/specs/F2a-modelos.md e implementarla. Último commit de F1: ba8fd67.
- **Qué propuso la IA:** Claude Code creó 3 modelos, 8 constraints (CHECK de DNI, unique parcial de DNI activo, tipo válido, nombres no vacíos, teléfono E.164 +51, email en minúsculas, unicidad de teléfono y correo por contacto), manager por defecto solo con activos, validadores en contacts/validators.py y 43 tests nuevos.
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido por el agente: el primer `makemigrations` falló con `NameError: name 'Tipo' is not defined` (Meta no ve una clase anidada); movió las opciones a `TipoContacto` a nivel de módulo y repitió todo.
  - Aceptado: los validadores no se enganchan a los campos del modelo, porque un validador de campo de Django descarta el valor normalizado; los usarán los formularios de F2b.
  - Aceptado con nota: el CHECK con REGEXP depende de la función que registra Django en SQLite; desde una herramienta externa la escritura falla cerrando. Se documentará en el README.
  - Decidido para F2b: normalizar el apóstrofo tipográfico (’) a ' antes de validar nombres.
  - Aprobé el cambio en config/settings.py tras comprobar en el diff que solo añadía "contacts" a INSTALLED_APPS.
- **Evidencia:** `makemigrations` creó 0001 con los 8 constraints; `makemigrations --check` → No changes detected; `migrate` → OK; `sqlmigrate` muestra `CHECK ("dni" REGEXP '^[0-9]{8}$')`, `CREATE UNIQUE INDEX ... WHERE "deleted_at" IS NULL` y `CHECK ("numero" REGEXP '^\+51[0-9]{8,9}$')`; `pytest` → 57 passed; los tests insertan directo con el ORM y verifican IntegrityError.
- **Commit:** 4 commits: spec, modelos y validadores, tests, ai-log.