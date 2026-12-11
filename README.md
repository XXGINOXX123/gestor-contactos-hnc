# Gestor de contactos HNC

Aplicación web en **Django 5.2 LTS + SQLite** para registrar y consultar contactos (personas naturales) de forma segura.

**Problema que resuelve.** Los contactos se llevaban en hojas de cálculo, con tres problemas:

- **pérdida de datos:** cualquiera puede borrar o sobrescribir filas;
- **duplicados:** la misma persona aparece varias veces;
- **acceso sin control:** cualquiera que tenga el archivo ve todo.

**Qué hace el sistema:**

- Exige iniciar sesión para todo. No hay registro público: el usuario se crea con un comando.
- Registra cada contacto con nombres, apellidos, DNI único, tipo (Cliente / Proveedor / Ambos), foto obligatoria, de 1 a 5 teléfonos y de 1 a 5 correos.
- Impide duplicados de persona: no puede haber dos contactos activos con el mismo DNI. La regla se valida en el formulario y la base de datos la vuelve a garantizar.
- Busca sin importar tildes ni mayúsculas, por nombre, prefijo de DNI, teléfono o correo. Filtra por tipo y pagina de 10 en 10, y el DNI buscado nunca aparece en la URL.
- No borra de verdad: "eliminar" envía el contacto a una papelera, de donde se puede restaurar con un comando.
- Protege los datos personales. Las fotos se validan y se limpian de metadatos, y solo las sirve una vista autenticada. Hay bloqueo de login por fuerza bruta, cabeceras de seguridad (CSP) y logs sin datos personales.

---

## 1. Puesta en marcha

> **Lo único probado:** Windows con **Python 3.14.0**. Los comandos de Linux/macOS son los equivalentes habituales, pero **no se han probado**.

| # | Paso | Windows (CMD) | Linux / macOS (no probado) |
|---|------|---------------|----------------------------|
| 1 | Clonar | `git clone https://github.com/XXGINOXX123/gestor-contactos-hnc.git`<br>`cd gestor-contactos-hnc` | igual |
| 2 | Crear el entorno virtual | `python -m venv .venv` | `python3 -m venv .venv` |
| 3 | Activarlo | `.venv\Scripts\activate` | `source .venv/bin/activate` |
| 4 | Instalar dependencias | `pip install -r requirements.txt` | igual |
| 5 | Crear tu `.env` | `copy .env.example .env` | `cp .env.example .env` |
| 6 | Generar la clave secreta | `python -c "import secrets; print(secrets.token_urlsafe(50))"` | igual |
| 7 | Editar `.env` | Pega la clave en `DJANGO_SECRET_KEY=` y pon una contraseña en `DEMO_PASSWORD=` | igual |
| 8 | Crear la base de datos | `python manage.py migrate` (crea `db.sqlite3`) | igual |
| 9 | Crear el usuario de prueba | `python manage.py seed_demo` (crea el usuario `demo`) | igual |
| 10 | Arrancar | `python manage.py runserver` | igual |
| 11 | Abrir | http://127.0.0.1:8000/ (redirige al login) | igual |
| 12 | Ejecutar las pruebas | `python -m pytest` | igual |

En PowerShell, la activación es `.venv\Scripts\Activate.ps1`.

**Avisos importantes**

- ⚠️ **La `DJANGO_SECRET_KEY` no se comparte ni se sube al repositorio.** `.env` está en `.gitignore`; solo se versiona la plantilla `.env.example`. En Windows puedes copiarla al portapapeles sin que aparezca en pantalla:
  `python -c "import secrets; print(secrets.token_urlsafe(50))" | clip`
- **`DEMO_PASSWORD`:** 12 caracteres o más, sin `$` ni espacios. `seed_demo` la valida con la política de contraseñas de Django: mínimo 12, no común, no solo números y no parecida al usuario. Si está vacía o es débil, falla con un mensaje claro. Nunca imprime la contraseña.
- **Si `pip` muestra `Defaulting to user installation`, la `.venv` no está activa:** estás instalando en el Python global. Actívala y repite el paso 4.
- **Las pruebas también necesitan `.env`:** `DJANGO_SECRET_KEY` no tiene valor por defecto a propósito, así que sin él Django no arranca.
- Para entrar, usa el usuario `demo` (o el valor de `DEMO_USERNAME`) y tu `DEMO_PASSWORD`.

**Comando opcional: restaurar contactos eliminados**

```bat
python manage.py restaurar_contacto --listar
python manage.py restaurar_contacto <id>
```

- `--listar` muestra id, apellidos, nombres y fecha de eliminación, **nunca el DNI**.
- `<id>` restaura el contacto, salvo que ya exista otro contacto activo con el mismo DNI.

---

## 2. Funcionalidades

| Funcionalidad | Detalle | Ruta |
|---------------|---------|------|
| Login / logout | Mensaje de error genérico. Logout solo por POST. Bloqueo tras 5 fallos por usuario + IP. | `/login/`, `/logout/` |
| Listado | Búsqueda sin tildes, filtro Todos / Clientes / Proveedores, paginación de 10 y "N resultados". | `/contactos/` |
| Alta | Formulario con foto y formsets de teléfonos y correos. Se guarda todo junto, en una sola transacción. | `/contactos/nuevo/` |
| Detalle | Todos los datos, la foto y quién creó y modificó el contacto, con fecha. | `/contactos/<id>/` |
| Edición | Conserva la foto si no se sube otra. Una foto nueva reemplaza a la anterior. | `/contactos/<id>/editar/` |
| Eliminación | Pide confirmación y se envía por POST con CSRF. Es un borrado lógico (`deleted_at`). | `/contactos/<id>/eliminar/` |
| Foto | Solo con sesión iniciada. Un contacto eliminado devuelve 404. | `/contactos/<id>/foto/` |
| Usuario demo | Crea o actualiza el usuario; se puede ejecutar varias veces sin efectos extra. | `manage.py seed_demo` |
| Papelera | Lista y restaura contactos eliminados. | `manage.py restaurar_contacto` |

Las URLs identifican al contacto **solo por su id entero, nunca por el DNI**.

---

## 3. Reglas de negocio

| Regla | Qué exige | Por qué | Formulario / servicio | Constraint de BD |
|-------|-----------|---------|-----------------------|------------------|
| **R1 DNI** | 8 dígitos, guardado como texto, único entre contactos **activos**. Nunca en URLs ni logs. | El texto conserva los ceros a la izquierda. La unicidad parcial detecta la persona duplicada sin bloquear el DNI de un contacto eliminado. | `validar_dni` (usa `[0-9]`, no `\d`) y `ContactForm.clean_dni`, que comprueba el duplicado activo | `contact_dni_8_digitos` (CHECK con REGEXP) y `contact_dni_unico_activo` (UNIQUE parcial `WHERE deleted_at IS NULL`) |
| **R2 Nombres** | Obligatorios. Se aplica strip, colapso de espacios y NFC. Entre 2 y 100 caracteres. Solo letras (tildes y ñ incluidas), apóstrofo y guion. `’` se convierte en `'`. | Datos limpios y comparables, que admiten nombres reales como Peña, D'Ángelo o Pérez-Rojas. | `normalizar_nombre` y `ContactForm.clean_nombres` / `clean_apellidos` | `contact_nombres_no_vacios` |
| **R3 Teléfonos** | De 1 a 5. Solo números peruanos válidos (`phonenumbers`, región PE). Se guardan en E.164 y no se repiten dentro del contacto. | E.164 es un formato único que permite comparar números y evitar repetidos. | `normalizar_telefono_pe`, `TelefonoFormSet` y `BaseMediosFormSet.clean`, que detecta repetidos ya normalizados | `phone_formato_e164_pe` (`^\+51[0-9]{8,9}$`) y `phone_unico_por_contacto` |
| **R4 Correos** | De 1 a 5. Se aplica strip y minúsculas, con formato válido y como máximo 254 caracteres. No se repiten dentro del contacto. | Al estar en minúsculas, la unicidad se puede comparar. | `normalizar_email`, `CorreoFormSet` y `BaseMediosFormSet.clean` | `email_minusculas` (`email = lower(email)` y no vacío) y `email_unico_por_contacto` |
| **R5 Foto** | Obligatoria al crear. Al editar se conserva si no se reemplaza, y no se puede quitar. | Ver §4.4: validar los bytes y volver a codificar la imagen neutraliza archivos maliciosos y metadatos. | `procesar_foto`, `ContactForm.clean_foto` y `guardar_contacto`, que borra la foto anterior solo después del commit | `contact_foto_obligatoria` (`NOT foto = ''`) |
| **R6 Medios mínimos** | Al menos 1 teléfono **y** al menos 1 correo, también al editar. | El enunciado lo exige. | Formsets con `min_num=1` y `validate_min`, guardados dentro de `transaction.atomic` | **Ninguno** (ver abajo) |
| **R7 Eliminación** | Borrado lógico con `deleted_at`, con confirmación por POST y CSRF. | Permite restaurar y evita borrados accidentales o por un enlace forjado. | `eliminar_contacto`. `Contact.objects` solo devuelve activos, así que un eliminado da 404. | El UNIQUE parcial de R1 permite reutilizar el DNI de un contacto eliminado |
| **R8 Acceso** | Sin registro público. El usuario lo crea `seed_demo`. Directorio compartido, con trazabilidad mediante `created_by` / `updated_by`. | Nadie anónimo ve datos, y queda constancia de quién crea y modifica cada contacto. | `LoginRequiredMiddleware`; el servicio rellena la autoría | FK `created_by` / `updated_by` con `on_delete=PROTECT` |

**Doble capa.** Cada regla crítica se aplica dos veces, por motivos distintos:

1. **Formulario o servicio:** da al usuario un mensaje claro en español.
2. **Constraint en la BD:** es la garantía final. Cubre las carreras (dos usuarios que guardan el mismo DNI a la vez) y las escrituras que no pasan por formularios.

Si la BD rechaza una escritura, `guardar_contacto` captura el `IntegrityError` **fuera** del `atomic`. Entonces muestra *"No se pudo guardar: ya existe un contacto activo con este DNI o hay datos duplicados."* y no quedan filas a medias. Esto está cubierto por un test de carrera.

**Por qué R6 no es un constraint.** Un `CHECK` solo ve los valores de su propia fila. "Tener al menos un teléfono" depende de cuántas filas hay en *otra* tabla (`ContactPhone`), y la BD no puede expresar ese mínimo con un constraint. La regla vive en la aplicación: formsets y transacción.
*Trade-off:* una escritura hecha fuera de los formularios y servicios (shell, scripts) podría saltársela.

**ADR-04: teléfono o correo repetido en *otro* contacto, permitido sin aviso.** Una centralita telefónica o un correo compartido son legítimos, y el duplicado de persona ya lo detecta el DNI.
*Trade-off:* no se avisa de posibles duplicados por teléfono o correo.

---

## 4. Decisiones principales

Todas las decisiones están en [`docs/specs/F0-decisiones.md`](docs/specs/F0-decisiones.md). Cada fase tiene su spec en [`docs/specs/`](docs/specs/).

### 4.1 Stack

| Elección | Por qué | Trade-off |
|----------|---------|-----------|
| **Django 5.2 LTS** (`Django==5.2.20`), monolito con templates y CSS local | Versión LTS con soporte extendido. Un monolito con templates cubre el alcance sin piezas extra. | Sin SPA ni API. |
| **SQLite**, sin Docker | Se levanta rápido en Windows y no necesita servidor de BD. | El entorno depende de la instalación local de Python. |
| **PostgreSQL** vía `DATABASE_URL` (django-environ) | Es posible cambiando una variable. | **No probado.** |

Dependencias (ver [`requirements.txt`](requirements.txt)): `Django`, `django-environ`, `argon2-cffi`, `phonenumbers`, `Pillow`, `pytest`, `pytest-django`.

Detalles de SQLite en [`config/settings.py`](config/settings.py):

- usa `journal_mode=WAL` y `transaction_mode=IMMEDIATE`;
- la ruta relativa se ancla a la carpeta del proyecto;
- las claves foráneas las activa Django: no hay `PRAGMA` escrito a mano, y un test verifica `PRAGMA foreign_keys = 1`.

### 4.2 Modelo de datos

```text
Contact 1 ──< ContactPhone   (related_name="telefonos")
        1 ──< ContactEmail   (related_name="correos")
```

| Modelo | Campos clave |
|--------|--------------|
| `Contact` | `nombres`, `apellidos`, `dni` (texto, 8), `tipo` (CLIENTE / PROVEEDOR / AMBOS), `foto`, `busqueda` (no editable), `created_by`, `updated_by`, `created_at`, `updated_at`, `deleted_at` |
| `ContactPhone` | `contact` (FK CASCADE), `numero` (E.164, máx. 16) |
| `ContactEmail` | `contact` (FK CASCADE), `email` (máx. 254) |

**Constraints (9):** `contact_dni_8_digitos`, `contact_dni_unico_activo`, `contact_tipo_valido`, `contact_nombres_no_vacios`, `contact_foto_obligatoria`, `phone_formato_e164_pe`, `phone_unico_por_contacto`, `email_minusculas` y `email_unico_por_contacto`. Todos usan `condition=` y llevan su mensaje en español.

**Soft-delete.** Hay dos managers:

- `Contact.objects`, el manager por defecto, solo devuelve los contactos activos (`deleted_at IS NULL`);
- `Contact.todos` devuelve todos.

Así, olvidar el filtro nunca expone un contacto eliminado. `__str__` devuelve "apellidos, nombres", nunca el DNI.

**Migraciones:**

| Migración | Contenido |
|-----------|-----------|
| `0001_initial` | Generada con `makemigrations`: 3 modelos y 8 constraints. |
| `0002_contact_foto` | **Escrita a mano**: `makemigrations` no podía añadir un campo no nulo sin default. Usa `AddField(default="", preserve_default=False)` + `AddConstraint`, y `makemigrations --check` confirmó que coincide con el modelo. ⚠️ Exige una BD **sin contactos sin foto**: en desarrollo borré la BD local antes de aplicarla. |
| `0003_contact_busqueda` | `AddField` + **migración de datos** (`RunPython`) que rellena `busqueda` en todos los contactos, también los eliminados. Lleva su propia copia de la normalización, actualiza en lotes sin tocar `updated_at`, y su vuelta atrás no hace nada (`noop`). |

`busqueda` contiene "nombres apellidos" en minúsculas y sin tildes, y lo recalcula `Contact.save()`.

### 4.3 Sesión persistente

| Aspecto | Configuración |
|---------|---------------|
| Almacenamiento | Sesiones en BD (`SESSION_ENGINE = backends.db`): se pueden revocar desde el servidor. |
| Duración | Cookie de **14 días** (`SESSION_COOKIE_AGE = 1209600`, configurable en `.env`). Es **deslizante** (`SESSION_SAVE_EVERY_REQUEST = True`) y no se borra al cerrar el navegador. |
| Cookie | `HttpOnly` y `SameSite=Lax` **fijos en el código**. `Secure` se configura en `.env` (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`). |
| Fijación de sesión | El id de sesión **rota al hacer login**; hay un test que lo comprueba. |
| Logout | **Solo por POST** con CSRF. Un GET devuelve 405. |

**Prueba manual (hecha en F1):**

1. Inicia sesión.
2. Detén `runserver` (Ctrl+C) y vuelve a arrancarlo.
3. Recarga la página: la sesión sigue activa, porque vive en la BD y no en la memoria del proceso.

### 4.4 Seguridad

Los contactos contienen **datos personales** (DNI, teléfonos, correos y foto), protegidos en Perú por la **Ley N.º 29733, de Protección de Datos Personales**. Por eso las medidas de abajo dan prioridad a no exponer esos datos: no aparecen en URLs ni en logs, el acceso exige sesión y las fotos están en un almacén privado. Esto es una medida técnica y **no sustituye** una revisión legal de cumplimiento.

| Riesgo | Protección |
|--------|------------|
| Contraseñas robadas de la BD | `Argon2PasswordHasher` es el primero en `PASSWORD_HASHERS`. Mínimo 12 caracteres, más los validadores de contraseña común, solo numérica y parecida al usuario. |
| Acceso anónimo | `LoginRequiredMiddleware` protege **todo** por defecto, incluidas las vistas nuevas. La única página pública es el login. |
| CSRF | `CsrfViewMiddleware` y `{% csrf_token %}` en todo formulario POST. Logout y eliminación solo por POST. |
| XSS | Los validadores solo admiten letras en los nombres. El autoescape de Django está siempre activo: no hay `\|safe` ni `mark_safe`. Una **CSP** estricta, sin `'unsafe-inline'`, bloquea scripts y estilos en línea, y un test comprueba que ninguna plantilla tiene `<script` ni `style=`. |
| Clickjacking | `X-Frame-Options: DENY` y `frame-ancestors 'none'` en la CSP. |
| Otras cabeceras | `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` y `Cross-Origin-Opener-Policy: same-origin`. |
| Fuerza bruta en el login | Tras **5 fallos** por **usuario + IP** se bloquea durante **15 minutos**, aunque luego se escriba la contraseña correcta. La IP es `REMOTE_ADDR`, nunca `X-Forwarded-For`, que el cliente puede falsificar. La clave de cache es un hash SHA-256. Un login correcto reinicia el contador. |
| Enumeración de usuarios | Un usuario inexistente y una contraseña errónea dan **el mismo** mensaje. |
| Fotos maliciosas | Se validan **por sus bytes** con Pillow, nunca por la extensión ni el `Content-Type`:<br>• solo JPEG, PNG o WebP, de 2 MB como máximo;<br>• protección antibomba: 20 MP como máximo, y el aviso de bomba de Pillow se trata como error;<br>• se vuelven a codificar a JPEG de 1024 px como máximo, **sin EXIF ni GPS**, con nombre UUID. |
| Fotos accesibles por URL pública | Almacén privado en `private_media/`, fuera de `static/` y sin `MEDIA_URL`. Solo las sirve una vista autenticada, con `nosniff` y `Cache-Control: private, no-store`. |
| DNI expuesto | Las URLs usan el id entero. La **búsqueda viaja por POST y se guarda en la sesión**, así que la URL solo lleva `?page=N` y el DNI buscado no queda en el historial, los logs ni el Referer. `__str__` y `restaurar_contacto` no muestran el DNI. |
| Inyección SQL | Todo pasa por el ORM, sin `raw()`, `extra()` ni SQL concatenado. Django escapa los comodines `%` y `_` en las búsquedas. |
| Peticiones gigantes | `LimiteTamanoPeticionMiddleware` responde **413** si `Content-Length` supera 3 MB, **sin leer el cuerpo**. Va antes de los middlewares de sesión y CSRF. Un `Content-Length` no numérico o negativo da **400**. |
| Datos personales en logs | El formato del log solo lleva fecha, nivel y mensaje. El logger `seguridad` escribe *"Login bloqueado por demasiados intentos"* sin usuario ni IP. Los servicios no registran nada en el log. |
| Secretos en el repositorio | Los secretos solo viven en `.env`, que está en `.gitignore`. `DJANGO_SECRET_KEY` **no tiene valor por defecto**: si falta, Django no arranca. |

Django 5.2 no trae CSP nativa (llega en Django 6.0), así que la añade [`config/middleware.py`](config/middleware.py).

**`python manage.py check --deploy` en local: 5 avisos esperados**

En local no hay HTTPS y `DEBUG=True`. No se forzaron valores de producción.

| Aviso | Motivo en local | Valor en producción con HTTPS (en `.env`) |
|-------|-----------------|--------------------------------------------|
| `security.W004` | `SECURE_HSTS_SECONDS=0` | `SECURE_HSTS_SECONDS=31536000`. Actívalo con cuidado: Django advierte que un HSTS mal configurado puede causar problemas irreversibles. |
| `security.W008` | `SECURE_SSL_REDIRECT=False` | `SECURE_SSL_REDIRECT=True`, o que la redirección la haga el proxy |
| `security.W012` | `SESSION_COOKIE_SECURE=False` | `SESSION_COOKIE_SECURE=True` |
| `security.W016` | `CSRF_COOKIE_SECURE=False` | `CSRF_COOKIE_SECURE=True` |
| `security.W018` | `DJANGO_DEBUG=True` | `DJANGO_DEBUG=False` |

En producción también hay que poner el dominio real en `DJANGO_ALLOWED_HOSTS`.

### 4.5 Organización del código

| Ubicación | Responsabilidad |
|-----------|-----------------|
| `config/settings.py` | Configuración leída de `.env`: BD, sesión, contraseñas, cabeceras, límites, logging y fotos. |
| `config/urls.py` | `/` (redirige a la lista), `/login/` (con `LoginForm`), `/logout/` y `/contactos/`. |
| `config/middleware.py` | `CabecerasSeguridadMiddleware` (CSP) y `LimiteTamanoPeticionMiddleware` (413/400). |
| `accounts/forms.py` | `LoginForm`: bloqueo por fuerza bruta. |
| `accounts/management/commands/seed_demo.py` | Crea o actualiza el usuario demo. |
| `contacts/models.py` | Modelos, constraints, managers de activos y todos, y `save()` que calcula `busqueda`. |
| `contacts/validators.py` | Funciones puras de normalización y validación (nombre, DNI, teléfono, correo). |
| `contacts/forms.py` | `ContactForm`, formsets de teléfonos y correos, y `BusquedaForm`. |
| `contacts/services.py` | `guardar_contacto` (transacción, `IntegrityError` y foto con `on_commit`) y `eliminar_contacto`. |
| `contacts/busqueda.py` | `normalizar_busqueda` y `buscar_contactos`. |
| `contacts/fotos.py` | `AlmacenFotosPrivado` y `procesar_foto`. |
| `contacts/views.py` | Vistas `lista`, `detalle`, `crear`, `editar`, `eliminar` y `foto`. |
| `contacts/management/commands/restaurar_contacto.py` | Papelera: listar y restaurar. |
| `templates/`, `static/css/app.css` | Interfaz sin JavaScript, sin CDN y sin estilos en línea. |

---

## 5. Propuesta propia y descartes

### Extras implementados

| Extra | Qué se hizo | Estado |
|-------|-------------|--------|
| **E1 Papelera** | El borrado lógico conserva el contacto y su foto. `restaurar_contacto` lista los eliminados y restaura por id; **al restaurar se revalida el DNI**, con captura de `IntegrityError` ante carreras. | Solo por comando. **La interfaz web de la papelera se recortó por falta de tiempo.** |
| **E2 Tipo de contacto** | Cliente, Proveedor o Ambos, con su CHECK en la BD. En el listado, "Clientes" incluye a AMBOS, y "Proveedores" también. | Completo |
| **E3 Bloqueo de login** | 5 fallos por usuario + IP dan 15 minutos de bloqueo, con mensaje genérico y log sin datos personales. | Completo |

### Añadidos de seguridad y usabilidad

- **Búsqueda sin tildes ni mayúsculas:** "jose nunez" encuentra a "José Núñez". Usa el campo normalizado `busqueda`, porque SQLite no ignora tildes por sí mismo.
- **DNI fuera de la URL:** la búsqueda va por POST y se guarda en la sesión.
  *Trade-off:* una búsqueda no se puede compartir por enlace.
- **CSP estricta** y límite de tamaño de petición (413).

### Descartes

**Motivo común (F0):** priorizar el núcleo pedido, seguro y probado, porque cada descarte añade dependencias, infraestructura o superficie de ataque. *Trade-off:* quedan fuera funcionalidades que un usuario real podría esperar.

| Descartado | Motivo específico, si lo hay |
|------------|------------------------------|
| Verificación con RENIEC | R1: se valida el formato del DNI, no que exista. Motivo común. |
| SPA / API REST | ADR-01: un monolito con templates cubre el alcance sin piezas extra. |
| Roles y permisos | R8: directorio compartido. *Trade-off:* todo usuario autenticado ve y edita todo. |
| Importar / exportar CSV | Motivo común. |
| Docker / PostgreSQL en la entrega | ADR-01: levantar rápido en Windows. PostgreSQL vía `DATABASE_URL` es posible, pero no está probado. |
| 2FA | Motivo común. |
| Recuperación de contraseña por correo | Motivo común. |
| Aviso de teléfonos o correos duplicados | ADR-04: un teléfono o correo compartido entre contactos es legítimo. |
| Django admin | Expondría todos los datos personales en un segundo panel que habría que proteger y auditar; sin él hay menos superficie de ataque. La restauración se hace con un comando (E1). Decisión de Claude Project en F1 que acepté. |

---

## 6. Cómo trabajé con la IA

El detalle de cada fase, con fechas, decisiones, incidentes y evidencias, está en [`docs/ai-log.md`](docs/ai-log.md). Ahí solo hay eventos reales.

### Herramientas y roles

| Quién | Rol |
|-------|-----|
| **Claude Project (Opus)** | Tech lead y auditor: sintetizó el enunciado, propuso las decisiones (R1–R8, extras), redactó las specs y los prompts de cada fase y revisó los resultados. |
| **Claude Code (extensión de VS Code)** | Agente ejecutor: implementa **solo** la spec vigente y **solo** los archivos que esa spec lista, y reporta archivos tocados, comandos con su salida literal, riesgos y dudas. Ejecuta en PowerShell. |
| **Yo** | Decido, apruebo cada permiso, reviso el diff, pruebo a mano, hago los commits y escribo el ai-log. |

Este README (fase F7) lo redactó Claude Code a partir de las specs, el código y el ai-log; lo leí completo, corregí lo necesario y lo aprobé antes del commit.

### Flujo de cada fase

1. Spec en `docs/specs/F<n>-*.md`, que es la fuente de verdad de la fase.
2. Prompt para Claude Code.
3. Revisión del reporte del agente y del diff.
4. `pytest` y comandos de verificación (`check`, `makemigrations --check`…).
5. Prueba manual en el navegador.
6. Preguntas de comprensión sobre lo implementado.
7. Commits pequeños, en Conventional Commits y en español: spec → código → tests → ai-log.
8. Entrada en `docs/ai-log.md`.

### Controles

- [`CLAUDE.md`](CLAUDE.md) fija las reglas del agente:
  - stack y dependencias cerrados;
  - ante un conflicto con la spec, se detiene y pregunta;
  - nunca hace commits ni push;
  - nunca lee ni edita `.env`;
  - nunca modifica migraciones ya commiteadas;
  - reglas de seguridad y de datos.
- Aprobé cada archivo y cada comando uno a uno. **Rechacé los permisos amplios** ("allow all edits" y un permiso permanente para `.venv/Scripts/python`), porque un script de Python podría leer `.env`.
- Rechacé que la extensión de Python de VS Code inyectara `.env` en las terminales, para no exponer secretos a la terminal del agente.
- La bitácora la escribo yo: en F4 descarté que Claude Code redactara la entrada, porque registra **mis** decisiones.

### Qué propuso la IA → qué hice

| Fase | Qué propuso la IA | Qué hice / resultado |
|------|-------------------|----------------------|
| F0 | **Error de Claude Project:** su prompt esperaba `exit=1` en `git check-ignore -v .env.example` y usaba `$LASTEXITCODE` (de PowerShell). | Claude Code explicó que, con `-v`, el patrón negado `!.env.example` devuelve 0, y que él ejecutaba en Git Bash, así que se usó `$?`. Corregido. |
| F0 | Yo pensaba activar `PRAGMA foreign_keys=ON` a mano; Claude Project indicó que Django ya lo hace en SQLite. | Lo verifiqué con un test en F1 (`PRAGMA foreign_keys` → 1). |
| F1 | **Error de Claude Project:** la spec pedía `{{ form }}` y además `form.non_field_errors`, lo que muestra el error dos veces. | Claude Code lo detectó y pintó los campos uno a uno. |
| F1 | Claude Code sugirió un `conftest.py` para ejecutar los tests sin `.env`. | **Descartado:** basta con documentar `copy .env.example .env`. |
| F2a | **Error del agente:** el primer `makemigrations` falló con `NameError: name 'Tipo' is not defined`, porque Meta no ve una clase anidada. | El propio agente lo corrigió con `TipoContacto` a nivel de módulo y repitió todo. |
| F2b | **Hueco de mi spec:** Django omite el constraint de DNI único al validar el ModelForm, porque depende de `deleted_at` y ese campo no está en el formulario. | Claude Code añadió la comprobación en `clean_dni` reutilizando el mensaje del constraint. La BD sigue siendo la garantía final (test de carrera). |
| F3 | **Hueco de mi spec:** con el nuevo CHECK de foto, los tests de F2a habrían pasado por el motivo equivocado. | Claude Code **preguntó** antes de tocar `test_models.py`, que no estaba en la lista. Aprobé añadir `foto="existente.jpg"` al fixture sin cambiar ninguna aserción, y quedó anotado en la spec. |
| F4 | Claude Project decidió que la búsqueda fuera por POST + sesión en vez de `?q=`. | Aceptado, para que el DNI no quede en URL, historial, logs ni Referer. Trade-off: no se puede compartir una búsqueda por enlace. |
| F5 | **Error de Claude Project:** daba como pendiente "corregir Git Bash → PowerShell en CLAUDE.md". | Era falso: CLAUDE.md ya decía PowerShell. Claude Code lo comprobó y no hizo cambios. |
| F5 | **Error del agente:** Claude Code dijo que a `.env.example` le faltaban `LOGIN_MAX_ATTEMPTS` y `LOGIN_LOCKOUT_MINUTES`. | Lo comprobé con `findstr`: estaban desde F0. Lo que sí faltaba (`SECURE_HSTS_SECONDS`, `SECURE_SSL_REDIRECT`) lo añadí yo a mano, porque el agente no tenía permiso para tocar ese archivo. |

### Cómo verifiqué

**Evolución de los tests por fase:**

| Fase | F1 | F2a | F2b | F3 | F4 | F5 |
|------|----|-----|-----|----|----|----|
| Tests en verde | 14 | 57 | 85 | 119 | 182 | 217 |

**Comandos en cada fase:**

- `python manage.py check`: sin problemas;
- `python manage.py makemigrations --check --dry-run`: `No changes detected`;
- `python -m pytest`.

**Verificaciones puntuales:**

- `sqlmigrate` (F2a, F3): muestra `CHECK ("dni" REGEXP '^[0-9]{8}$')`, `CREATE UNIQUE INDEX ... WHERE "deleted_at" IS NULL`, `CHECK ("numero" REGEXP '^\+51[0-9]{8,9}$')` y `CHECK (NOT ("foto" = ''))`.
- `PRAGMA foreign_keys` → 1 y `journal_mode` → wal (F1).
- `git status --ignored`: `.env`, `db.sqlite3` y `.venv` están ignorados (F1).
- `curl -sI` sobre `/login/` (F5): muestra CSP, `X-Frame-Options DENY`, `nosniff`, `Referrer-Policy` y COOP.

**Pruebas manuales en el navegador:**

| Fase | Resultado | Qué se probó |
|------|-----------|--------------|
| F1 | 5/5 | Redirección al login, login, la sesión sobrevive al reinicio, logout por POST y error genérico. |
| F2b | 6/6 | Lista, crear (URL por id y no por DNI), error sin teléfono, DNI duplicado, editar y eliminar con confirmación. |
| F3 | 6/6 | Sin foto rechazado, foto en el detalle, URL de la foto en incógnito redirige al login, editar conserva y reemplaza, `.txt` renombrado a `.jpg` rechazado, nombre UUID en `private_media/`. |
| F4 | 5/5 | Estilos, "jose nunez" y "NÚÑEZ" encuentran a José Núñez, búsqueda por DNI sin DNI en la URL, filtro Proveedores y Limpiar. |
| F5 | 4/4 | 6.º intento bloqueado aun con la contraseña correcta, desbloqueo al reiniciar, `--listar` sin DNI y restauración visible en la lista. |

### Incidentes reales

| Fase | Incidente | Cómo lo resolví |
|------|-----------|-----------------|
| F1 | El primer `pip install` se ejecutó con la `.venv` desactivada ("Defaulting to user installation"). | Lo repetí dentro de la `.venv`. |
| F1 | La `SECRET_KEY` quedó visible **dos veces en capturas de pantalla**, y la primera contenía `$`. | La regeneré con `secrets.token_urlsafe(50) \| clip` para que no aparezca en pantalla. |
| F1 | Pegué por error la clave en `.env.example`. | `git status` mostró `M .env.example`; lo revertí con `git restore` **antes de cualquier commit**. |
| F2b | Claude Code alcanzó el **límite de uso de 5 horas** (18:09). | Se reanudó en la misma sesión tras el reinicio del límite. |
| F2b | **Corte de conexión** con la API (19:10). | El agente continuó solo. |

---

## 7. Pruebas

```bat
python -m pytest
```

Necesita `.env` con `DJANGO_SECRET_KEY` (ver §1). Las pruebas de fotos escriben en un directorio temporal (`tmp_path`), nunca en `private_media/`. Las imágenes se generan en memoria con Pillow.

| Archivo | Tests | Qué cubre |
|---------|------:|-----------|
| `accounts/tests/test_auth.py` | 10 | Redirección del anónimo al login, login y sesión en BD, mismo mensaje para usuario inexistente y contraseña errónea, rotación del id de sesión, cookie (max-age, HttpOnly, Lax), logout solo por POST, Argon2 y `PRAGMA foreign_keys`. |
| `accounts/tests/test_seed_demo.py` | 4 | Crea el usuario, se puede repetir sin efectos extra, y falla con contraseña vacía o débil. |
| `accounts/tests/test_seguridad.py` | 25 | Cabeceras (CSP, X-Frame-Options, nosniff, Referrer-Policy, COOP).<br>Bloqueo: el 6.º intento, por usuario + IP, `X-Forwarded-For` ignorado, reinicio del contador, contraseña vacía.<br>Log sin usuario ni IP, 413 y 400, y plantillas sin `<script` ni `style=`. |
| `contacts/tests/test_validators.py` | 28 | Nombres (NFC, apóstrofo, guion), DNI (cero inicial, dígitos arábigos rechazados), teléfonos (E.164, fijo de Lima, extranjero rechazado) y correos. |
| `contacts/tests/test_models.py` | 15 | Inserción directa con el ORM: cada constraint lanza `IntegrityError`. Unicidad parcial del DNI, managers, `PROTECT` y `__str__` sin DNI. |
| `contacts/tests/test_views.py` | 25 | CRUD completo.<br>Formsets: mínimo, máximo y repetidos tras normalizar. DNI duplicado activo o eliminado, apóstrofo curvo, borrar el único teléfono.<br>`updated_by`, soft-delete con 404, 404 y 405. |
| `contacts/tests/test_services.py` | 3 | Guardado con autoría, carrera de DNI sin filas a medias y soft-delete. |
| `contacts/tests/test_fotos.py` | 34 | Formatos validados por bytes, 2 MB, SVG, GIF, BMP y texto disfrazados, EXIF y GPS eliminados, transparencia, redimensionado, bomba de descompresión.<br>Reemplazo con `on_commit`, sin archivos huérfanos tras un `IntegrityError`, vista autenticada, sin casilla para quitar la foto, y CHECK en la BD. |
| `contacts/tests/test_busqueda.py` | 63 | Normalización y campo `busqueda` (alta, edición, `update_fields`, migración 0003).<br>Tildes, mayúsculas, varias palabras, prefijo de DNI, teléfono, correo, comodines SQL, eliminados excluidos, filtro por tipo y paginación (página fuera de rango o inválida).<br>URL sin q, tipo ni DNI, Limpiar, q de más de 100 caracteres, sesión corrupta, anónimo, y plantillas sin estilos en línea. |
| `contacts/tests/test_restaurar.py` | 10 | Restaurar, conflicto de DNI activo, carrera con `IntegrityError`, id activo o inexistente, argumentos inválidos, y `--listar` y restauración sin DNI. |
| **Total** | **217** | |

---

## 8. Límites conocidos y qué mejoraría

Están recogidos de los apartados "Al README" y "Pendiente" del ai-log y de los trade-offs de F0.

### Datos y base de datos

- **El CHECK con REGEXP depende de SQLite + Django.** La función `REGEXP` la registra Django en cada conexión; si se escribe en la BD desde una herramienta externa, esa escritura falla (falla cerrando).
- **La migración `0002` exige una BD sin contactos sin foto.** Un contacto previo sin foto haría fallar el `AddConstraint`.
- **`busqueda` no se recorta a 210 caracteres.** SQLite no aplica la longitud; con PostgreSQL, un nombre muy largo tras normalizar podría fallar.
- **`queryset.update()` no recalcula `busqueda`**, porque no pasa por `save()`. Hoy ningún código lo usa.
- **R6 (medios mínimos) vive solo en la aplicación:** una escritura por shell o script podría saltársela.
- **Las fotos de los contactos eliminados se conservan en disco**, para poder restaurarlos.
- **La foto siempre pasa a JPEG** (sin transparencia), y no se puede quitar, solo reemplazar.

### Seguridad y despliegue

- **El contador de bloqueo está en `LocMemCache`:** es memoria de cada proceso, así que con varios workers no se comparte y se reinicia al reiniciar el servidor. **Mejora:** una cache compartida en producción.
- **Detrás de un proxy inverso, `REMOTE_ADDR` es la IP del proxy:** el bloqueo pasaría a ser solo por usuario, y un tercero podría bloquear a otra persona. Un atacante que rote IPs obtiene 5 intentos por IP.
- **El límite de 413 solo mira `Content-Length`.** Una petición *chunked* sin esa cabecera no se corta en el middleware.
- **Con la CSP, la página de error de Django en modo DEBUG se ve sin estilos**, porque usa estilos y scripts en línea. Solo afecta al desarrollo.
- **PostgreSQL** (vía `DATABASE_URL`) no está probado.

### Funcionalidad e interfaz

- **La papelera (E1) solo existe como comando.** **Mejora:** una interfaz web para listar y restaurar.
- **`restaurar_contacto` no actualiza `updated_by`**, porque el comando no tiene usuario; sí actualiza `updated_at`.
- **Intercambiar dos teléfonos en una misma edición** muestra un mensaje genérico.
- **Una búsqueda no se puede compartir por enlace**, consecuencia de usar POST + sesión.
- **`:has()` en el CSS** (marca de campos con error) no funciona en navegadores antiguos.
- **Sin roles:** todo usuario autenticado ve y edita todo. El alta de usuarios es manual (`seed_demo`).

### Pruebas

- **La carrera de guardado en teléfonos y correos no tiene test propio**; la de DNI sí.

### Pendientes del ai-log ya resueltos

- Verificar que Django activa las claves foráneas en SQLite (F0): **resuelto en F1** con un test.
- Rechazo temprano por tamaño (F3): **resuelto en F5** con el límite de 413 por `Content-Length`. Sigue el límite de *chunked* indicado arriba.
- Estilos de las pantallas del CRUD (F2b): **resuelto en F4**.

---

## 9. Estructura del repositorio

```text
gestor-contactos-hnc/
├── config/                  # settings, urls, middleware (CSP y 413), wsgi/asgi
├── accounts/
│   ├── forms.py             # LoginForm con bloqueo por fuerza bruta
│   ├── management/commands/seed_demo.py
│   └── tests/               # test_auth, test_seed_demo, test_seguridad
├── contacts/
│   ├── models.py            # Contact, ContactPhone, ContactEmail + constraints
│   ├── validators.py  forms.py  services.py  busqueda.py  fotos.py  views.py  urls.py
│   ├── management/commands/restaurar_contacto.py
│   ├── migrations/          # 0001_initial, 0002_contact_foto, 0003_contact_busqueda
│   └── tests/               # validators, models, views, services, fotos, busqueda, restaurar
├── templates/               # base.html, registration/login.html, contacts/*.html
├── static/css/app.css
├── docs/
│   ├── specs/               # F0-decisiones … F5-seguridad
│   └── ai-log.md            # bitácora de uso de IA
├── .env.example             # plantilla (el .env real nunca se versiona)
├── CLAUDE.md                # reglas para el agente
├── requirements.txt
├── pytest.ini
└── manage.py
```

No se versionan: `.env`, `db.sqlite3`, `private_media/` ni `.venv/`.
