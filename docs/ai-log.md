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

### 2026-12-10 19:20 — F2b

- **Fecha/hora (Lima):** 2026-12-10, 17:30–19:20
- **Fase:** F2b · Formularios, formsets, servicio atómico, vistas CRUD y plantillas
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Code, crear docs/specs/F2b-crud.md e implementarla. Último commit de F2a: fcd87db.
- **Qué propuso la IA:** ContactForm con normalización (incluido ’ → '), formsets de teléfonos y correos (1–5, sin repetidos tras normalizar), servicio guardar_contacto con transaction.atomic y captura de IntegrityError, soft-delete con confirmación POST+CSRF, vistas por función con get_object_or_404 (un eliminado da 404), "/" redirige a la lista, home.html eliminado, 28 tests nuevos (incluida una carrera de DNI).
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido por el agente (hueco de mi spec): Django omite al validar el ModelForm el constraint de DNI único, porque depende de deleted_at y ese campo no está en el formulario; añadió la comprobación en clean_dni reutilizando el mensaje del constraint. La BD sigue siendo la garantía final (test 13).
  - Aceptado: campo de teléfono de 30 caracteres en el formulario para admitir formatos con espacios y paréntesis (se guarda en E.164, máx. 16).
  - Aceptado: tras un fallo de guardado se limpia la pk del objeto en memoria; mensajes de éxito sin datos personales; require_safe en lista y detalle.
  - Pendiente (MENOR, al README): intercambiar dos teléfonos en una misma edición muestra un mensaje genérico; la carrera en teléfonos/correos no tiene test propio. Sin estilos para lo nuevo hasta F4.
- **Incidentes reales:** Claude Code alcanzó el límite de uso de 5 horas a las 18:09 y se reanudó en la misma sesión tras el reinicio; a las 19:10 hubo un corte de conexión de la API y el agente continuó solo.
- **Evidencia:** check → sin problemas; makemigrations --check → No changes detected; pytest → 85 passed; git status solo con los archivos de la spec y home.html borrado; prueba manual en navegador: [6/6 ok (lista, crear con URL por id y no por DNI, error sin teléfono, DNI duplicado con mensaje, editar, eliminar con confirmación)].
- **Commit:** 5 commits: spec, formularios y servicio, vistas y plantillas, tests, ai-log.

### 2026-12-10 22:25 — F3

- **Fecha/hora (Lima):** 2026-12-10, 20:25–23:10
- **Fase:** F3 · Foto obligatoria, procesamiento seguro, almacenamiento privado y vista autenticada
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Code, crear docs/specs/F3-foto.md e implementarla. Antes borré la BD local (los contactos de prueba no tenían foto) y después volví a ejecutar seed_demo. Último commit de F2b: add9287.
- **Qué propuso la IA:** contacts/fotos.py valida por bytes con Pillow (solo JPEG/PNG/WebP), aplica el límite de 2 MB y la protección antibomba, re-codifica a JPEG ≤1024 px sin metadatos y usa nombre UUID; campo foto con CHECK contact_foto_obligatoria (migración 0002 escrita a mano); formulario sin opción de quitar la foto; borrado de la foto anterior en on_commit; vista con login, nosniff y no-store; 34 tests nuevos.
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido (hueco de mi spec): Claude Code preguntó antes de tocar test_models.py, que no estaba en la lista; con el nuevo CHECK de foto, los tests de IntegrityError de F2a habrían pasado por el motivo equivocado. Aprobé añadir foto="existente.jpg" al fixture sin cambiar ninguna aserción, y quedó anotado en la spec.
  - `makemigrations` no podía añadir un campo no nulo sin default; la 0002 se escribió a mano y `makemigrations --check` confirmó que coincide con el modelo.
  - Aceptado: storage propio (AlmacenFotosPrivado) para que la migración no guarde la ruta absoluta de mi PC y no exista URL pública; se acepta MPO (JPEG de móviles); se vacían todos los metadatos antes de re-codificar; la foto anterior se lee dentro de la transacción y se borra con on_commit(robust=True).
  - Pendiente: el límite de 2 MB se comprueba tras recibir la subida completa → rechazo temprano por tamaño en F5. Al README: la 0002 exige una BD sin contactos sin foto; las fotos de eliminados se conservan para poder restaurar.
- **Evidencia:** makemigrations --check → No changes detected; migrate → 0002 OK; sqlmigrate 0002 muestra `CHECK (NOT ("foto" = ''))`; pytest → 119 passed; los tests usan tmp_path y no escribieron en private_media; prueba manual 6/6 ok (sin foto rechazado, foto visible en detalle, URL de la foto en incógnito redirige al login, editar conserva y reemplaza, .txt renombrado a .jpg rechazado, private_media/ con nombre UUID e ignorado por git).
- **Commit:** 5 commits: spec, procesamiento y almacenamiento, integración en el CRUD, tests, ai-log.

### 2026-12-11 10:10 — F4

- **Fecha/hora (Lima):** 2026-12-11, 09:05–10:10
- **Fase:** F4 · Búsqueda normalizada, filtro por tipo, paginación y CSS
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Code, crear docs/specs/F4-busqueda.md e implementarla. Último commit de F3: 71468d5.
- **Qué propuso la IA:** campo busqueda (nombres + apellidos en minúsculas y sin tildes) calculado en save(); migración 0003 con RunPython que rellena los contactos existentes; búsqueda por palabras, prefijo de DNI, teléfono y correo; filtro Clientes/Proveedores (AMBOS cuenta en los dos); paginación de 10; búsqueda enviada por POST y guardada en la sesión para que la URL solo lleve ?page=N; CSS local sin estilos en línea; 63 tests nuevos.
- **Aceptado / Corregido / Descartado y por qué:**
  - Decidido (Claude Project): búsqueda por POST + sesión en vez de ?q= para que el DNI no quede en la URL, el historial, los logs ni el Referer (regla R1). Trade-off: no se puede compartir una búsqueda por enlace.
  - Decidido: save() sobrescrito para que busqueda se actualice por cualquier vía (formulario, servicio, consola, tests).
  - Aceptado: la migración 0003 lleva su propia copia de la normalización (no depende de código que puede cambiar) y actualiza en lotes sin tocar updated_at; la búsqueda guardada en la sesión se revalida al leerla; palabras O correo en una sola condición.
  - Descartado: que Claude Code escribiera la entrada de F4 en ai-log.md; la bitácora la escribo yo porque registra mis decisiones.
  - Al README (MENOR): busqueda no se recorta a 210 caracteres (riesgo con PostgreSQL); queryset.update() no recalcula busqueda; :has() en CSS no funciona en navegadores antiguos.
- **Evidencia:** makemigrations --check → No changes detected; migrate → 0003 OK; check → sin problemas; pytest → 182 passed; prueba manual: [5/5 ok (interfaz con estilos, "jose nunez" y "NÚÑEZ" encuentran a José Núñez, búsqueda por DNI sin DNI en la URL, filtro Proveedores, Limpiar)].
- **Commit:** 6 commits: spec, búsqueda y migración, filtro y paginación, estilos, tests, ai-log.

### 2026-12-11 11:40 — F5

- **Fecha/hora (Lima):** 2026-12-11, 10:48–11:40
- **Fase:** F5 · Endurecimiento de seguridad y restauración de contactos
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Code, crear docs/specs/F5-seguridad.md e implementarla. Último commit de F4: d30ff92.
- **Qué propuso la IA:** middleware con CSP estricta (Django 5.2 no trae CSP nativa); límite de 3 MB por Content-Length antes de leer el cuerpo (413/400); cabeceras explícitas (X-Frame-Options DENY, nosniff, Referrer-Policy, COOP); bloqueo de login tras 5 fallos por usuario + REMOTE_ADDR durante 15 min con mensaje genérico; LOGGING con eventos de seguridad sin usuario, IP ni DNI; comando restaurar_contacto (--listar sin DNI; revalida el DNI activo y captura IntegrityError); 35 tests nuevos.
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido (error de Claude Project): el pendiente "corregir Git Bash → PowerShell en CLAUDE.md" era falso; CLAUDE.md ya decía Windows PowerShell. Claude Code lo comprobó y no hizo cambios.
  - Aceptado: la CSP es el primer middleware para cubrir también las respuestas 413/400; una contraseña vacía no suma ni reinicia el contador (evita desbloquear enviándola vacía); X-Forwarded-For no salta el bloqueo (test); Content-Length negativo → 400.
  - Corregido a mano: añadí a .env.example SECURE_HSTS_SECONDS y SECURE_SSL_REDIRECT (el agente no tenía permiso para tocarlo). El agente dijo que también faltaban LOGIN_MAX_ATTEMPTS y LOGIN_LOCKOUT_MINUTES, pero lo comprobé con findstr y ya estaban desde F0.
  - check --deploy: 5 avisos esperados en local (W004 HSTS, W008 SSL, W012/W016 cookies Secure, W018 DEBUG); no se forzaron valores de producción.
  - Al README: contador en LocMemCache (por proceso; en producción, cache compartida); REMOTE_ADDR detrás de un proxy; peticiones chunked sin Content-Length; página de error de DEBUG sin estilos por la CSP; restaurar no actualiza updated_by.
- **Evidencia:** check → sin problemas; makemigrations --check → No changes detected; pytest → 217 passed; prueba manual 4/4 ok (6.º intento bloqueado aun con contraseña correcta y desbloqueo al reiniciar; restaurar_contacto --listar sin DNI y restauración visible en la lista; curl -sI /login/ muestra CSP, X-Frame-Options DENY, nosniff, Referrer-Policy y COOP).
- **Commit:** 6 commits: spec, cabeceras y límite, bloqueo de login, comando de restaurar, tests, ai-log.

### 2026-12-11 12:10 — F7

- **Fecha/hora (Lima):** 2026-12-11, 11:45–12:10
- **Fase:** F7 · README
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, PowerShell)
- **Qué pedí:** a Claude Code, redactar README.md solo con hechos del código, las specs y el ai-log, con "TODO" donde faltara un dato. Último commit de F5: a2fa0a6. F6 no se ejecutó como fase aparte: los 217 tests se escribieron fase a fase.
- **Qué propuso la IA:** README de 9 secciones (puesta en marcha, funcionalidades, reglas R1–R8 con su constraint de BD, decisiones de stack/modelo/sesión/seguridad, propuesta y descartes, trabajo con IA, pruebas por archivo, límites y mejoras, estructura). Antes de escribir verificó datos con git show, git log y pytest --collect-only.
- **Aceptado / Corregido / Descartado y por qué:**
  - Corregido por Claude Code a petición mía: el TODO del descarte de Django admin; el motivo existía (decisión de Claude Project en F1: menos superficie de ataque, porque expondría los datos personales en un segundo panel) pero no estaba en specs ni ai-log. Le di el texto exacto.
  - Corregido por Claude Code a petición mía: el comentario de .env.example usaba get_random_secret_key(); lo unifiqué a secrets.token_urlsafe(50), que no genera "$".
  - Añadido (texto mío, aplicado por Claude Code): que leí y aprobé el README antes del commit.
  - Nota de corrección (detectada por Claude Code): la entrada F1 cita un solo commit, pero después dividí F1 en 6 commits (d5c4c1e…ba8fd67; el feat principal es "feat: crea proyecto Django con login, logout y sesión persistente en BD"). La fila "Sesión" de F0-decisiones y la mención a require_safe en F2b describen el estado de su momento; el README describe el código actual.
  - Aceptado: los datos que el agente no pudo confirmar en archivos (recorte de la UI de la papelera, Ley N.º 29733, preguntas de comprensión) son reales y vienen de decisiones del chat o del contexto del proyecto.
- **Evidencia:** pytest → 217 tests (pytest --collect-only cuenta 217; con -q doble no se ve el resumen); Select-String -CaseSensitive "TODO" → 0 coincidencias; .env.example con secrets.token_urlsafe en la línea 3; git status solo con README.md y .env.example; revisé que el README no contiene secretos.
- **Commit:** 3 commits: README, .env.example, ai-log.

### 2026-12-11 18:15 — F8

- **Fecha/hora (Lima):** 2026-12-11, 17:25–18:15
- **Fase:** F8 · Prueba en limpio, revisión de secretos y ZIP de entrega
- **Herramienta:** Claude Project (Opus) para el checklist; la prueba la ejecuté yo sin Claude Code.
- **Qué hice:** cloné el repositorio en C:\Temp y lo levanté siguiendo solo la sección 1 del README (venv, pip install -r requirements.txt, copy .env.example .env, SECRET_KEY con secrets.token_urlsafe(50) | clip, DEMO_PASSWORD, migrate, seed_demo, pytest, runserver). No necesité ningún paso fuera del README.
- **Resultado:** migrate aplicó contacts 0001, 0002 y 0003; seed_demo → "Usuario demo creado: demo"; pytest → 217 passed in 18.96s; en el navegador: redirección al login, un login fallido y uno correcto, tres contactos creados con foto (uno tras corregir errores del formulario), búsquedas por POST (el log del servidor solo muestra /contactos/, sin el término buscado) y una eliminación con confirmación.
- **Revisión de secretos:** git log --all --oneline -- .env db.sqlite3 → vacío (nunca se versionaron).
- **Observación (MENOR):** el navegador pide /favicon.ico y recibe 404; no afecta al funcionamiento.
- **Commit:** docs: registra F8 en ai-log. El ZIP se genera después con git archive desde ese commit.