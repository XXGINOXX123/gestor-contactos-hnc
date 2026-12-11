# F5 — Seguridad y restauración

Objetivo: endurecer la seguridad (cabeceras, fuerza bruta, tamaño de petición, logs sin datos personales) y añadir la restauración de contactos eliminados.

Archivos permitidos: config/middleware.py (nuevo), config/settings.py, config/urls.py (solo para usar el nuevo formulario de login), accounts/forms.py (nuevo), accounts/tests/test_seguridad.py (nuevo), contacts/management/__init__.py, contacts/management/commands/__init__.py, contacts/management/commands/restaurar_contacto.py (nuevos), contacts/tests/test_restaurar.py (nuevo), CLAUDE.md (SOLO para sustituir las referencias a Git Bash por PowerShell).

1) config/middleware.py:
- LimiteTamanoPeticionMiddleware: si CONTENT_LENGTH > settings.MAX_REQUEST_BYTES (3 * 1024 * 1024) → HttpResponse 413 "La petición es demasiado grande." SIN leer el cuerpo. Debe ir en MIDDLEWARE justo después de SecurityMiddleware (antes de Session y CSRF, que podrían leer el cuerpo). Un CONTENT_LENGTH no numérico → 400.
- CabecerasSeguridadMiddleware: añade Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" a todas las respuestas (sin sobrescribir una CSP ya puesta). Comentario: Django 5.2 no trae CSP nativa (llega en 6.0).

2) config/settings.py: registrar ambos middlewares; dejar EXPLÍCITOS X_FRAME_OPTIONS = "DENY", SECURE_CONTENT_TYPE_NOSNIFF = True, SECURE_REFERRER_POLICY = "same-origin", SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"; MAX_REQUEST_BYTES = 3 * 1024 * 1024; LOGIN_MAX_ATTEMPTS = env.int("LOGIN_MAX_ATTEMPTS", default=5); LOGIN_LOCKOUT_MINUTES = env.int("LOGIN_LOCKOUT_MINUTES", default=15); SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0) y SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=False), con un comentario de que en producción con HTTPS se activan; LOGGING explícito: handler de consola, logger "seguridad" en nivel INFO, formato con fecha, nivel y mensaje (nunca usuario, DNI, IP ni nombres).

3) accounts/forms.py: LoginForm(AuthenticationForm) con bloqueo por fuerza bruta usando django.core.cache:
- clave = "login:" + sha256(f"{username.strip().lower()}|{REMOTE_ADDR}") (no confiar en X-Forwarded-For).
- Si los fallos acumulados >= LOGIN_MAX_ATTEMPTS → ValidationError "Demasiados intentos fallidos. Inténtalo de nuevo en unos minutos." ANTES de autenticar (aunque la contraseña sea correcta).
- Cada fallo incrementa el contador con timeout LOGIN_LOCKOUT_MINUTES; un login correcto lo borra.
- El mensaje de credenciales incorrectas sigue siendo el genérico (no enumerar usuarios).
- Al bloquear, logger "seguridad".warning("Login bloqueado por demasiados intentos") SIN usuario ni IP.
config/urls.py: LoginView con authentication_form=LoginForm (resto igual).

4) contacts/management/commands/restaurar_contacto.py:
- restaurar_contacto --listar → lista los eliminados: id, apellidos, nombres, fecha de eliminación (NUNCA el DNI).
- restaurar_contacto <id> → busca en Contact.todos; si no existe o no está eliminado → CommandError; si existe un contacto ACTIVO con el mismo DNI → CommandError "Ya existe un contacto activo con ese DNI; no se puede restaurar."; si no, deleted_at = None dentro de transaction.atomic y captura IntegrityError (carrera) con el mismo mensaje. Imprime "Contacto <id> restaurado." sin datos personales.

5) Ejecutar `manage.py check --deploy` y reportar los avisos tal cual (los esperados en local por DEBUG, HSTS, SSL y cookies Secure se documentarán en el README; no los "arregles" forzando valores de producción).

Tests:
accounts/tests/test_seguridad.py (limpiar la cache en un fixture autouse):
 1. Cabeceras en la página de login y en una página autenticada: CSP con default-src 'self' y frame-ancestors 'none', X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy same-origin
 2. 5 logins fallidos → el 6.º, AUN con la contraseña correcta, muestra el mensaje de bloqueo y no autentica
 3. El bloqueo es por usuario + IP: otra REMOTE_ADDR sí puede entrar
 4. Un login correcto antes del límite reinicia el contador
 5. Usuario inexistente y contraseña errónea dan el mismo mensaje
 6. El bloqueo escribe en el logger "seguridad" y el mensaje no contiene el usuario (caplog)
 7. POST con CONTENT_LENGTH mayor que MAX_REQUEST_BYTES → 413 (también siendo anónimo); CONTENT_LENGTH "abc" → 400
 8. Ninguna plantilla contiene "<script" ni "style=" (compatibilidad con la CSP)
contacts/tests/test_restaurar.py:
 9. Restaurar un eliminado → vuelve a la lista
10. Restaurar con un contacto activo con el mismo DNI → CommandError y sigue eliminado
11. Restaurar un id activo o inexistente → CommandError
12. --listar y la restauración no imprimen el DNI
