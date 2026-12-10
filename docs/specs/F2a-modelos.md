# F2a — Modelos de contactos

Objetivo: app contacts con modelos Contact, ContactPhone y ContactEmail; reglas respaldadas en BD con constraints y en Python con validadores reutilizables.

Archivos permitidos: config/settings.py (SOLO añadir "contacts" a INSTALLED_APPS); contacts/__init__.py, apps.py, models.py, validators.py, migrations/ (generada con makemigrations), tests/__init__.py, tests/test_validators.py, tests/test_models.py.

contacts/validators.py (funciones puras que devuelven el valor normalizado o lanzan django.core.exceptions.ValidationError con mensaje en español):
- normalizar_nombre(v): unicodedata NFC, strip, colapsar espacios múltiples; válido si 2–100 caracteres y cumple ^[^\W\d_]+([ '\-][^\W\d_]+)*$ (solo letras, incluidas tildes y ñ; palabras separadas por un espacio, apóstrofo o guion).
- validar_dni(v): strip; válido solo si ^[0-9]{8}$ (usar [0-9], NO \d, porque \d acepta dígitos Unicode). Devuelve el DNI como texto.
- normalizar_telefono_pe(v): phonenumbers.parse(v, "PE"); válido solo si is_valid_number y region_code_for_number == "PE"; devuelve formato E164 (+51...). Cualquier NumberParseException → ValidationError.
- normalizar_email(v): strip + lower; django.core.validators.validate_email; máximo 254.

contacts/models.py:
- Contact: nombres CharField(100), apellidos CharField(100), dni CharField(8), tipo CharField(10) con choices CLIENTE/PROVEEDOR/AMBOS y default CLIENTE, created_by y updated_by FK a settings.AUTH_USER_MODEL con on_delete=PROTECT y related_name distintos, created_at auto_now_add, updated_at auto_now, deleted_at DateTimeField(null=True, blank=True).
  Managers: objects = manager que SOLO devuelve activos (deleted_at isnull); todos = models.Manager(). Meta.ordering = ["apellidos", "nombres"].
  __str__ devuelve "apellidos, nombres" (NUNCA el DNI).
  Constraints (usar condition=, no check=; todos con violation_error_message en español):
   * CheckConstraint dni ^[0-9]{8}$ (dni__regex) → name contact_dni_8_digitos
   * UniqueConstraint(fields=["dni"], condition=Q(deleted_at__isnull=True)) → contact_dni_unico_activo, mensaje "Ya existe un contacto activo con este DNI."
   * CheckConstraint tipo en los 3 valores → contact_tipo_valido
   * CheckConstraint nombres y apellidos no vacíos → contact_nombres_no_vacios
- ContactPhone: contact FK CASCADE related_name="telefonos", numero CharField(16).
   * UniqueConstraint(contact, numero) → phone_unico_por_contacto, mensaje "Este teléfono ya está registrado en el contacto."
   * CheckConstraint numero ^\+51[0-9]{8,9}$ → phone_formato_e164_pe
- ContactEmail: contact FK CASCADE related_name="correos", email EmailField(254).
   * UniqueConstraint(contact, email) → email_unico_por_contacto, mensaje "Este correo ya está registrado en el contacto."
   * CheckConstraint email igual a Lower("email") y no vacío → email_minusculas
- Nada de save() sobrescritos ni señales.

Tests (pytest-django):
test_validators.py:
 - nombre: "  josé   maría  " → "josé maría"; "O'Brien" y "Pérez-Núñez" válidos; "A", "J0sé", "Ana  --  Li" y 101 letras → ValidationError.
 - dni: "01234567" válido (conserva el cero inicial); "1234567", "123456789", "1234567a", " ٠١٢٣٤٥٦٧" (dígitos arábigos) → ValidationError.
 - teléfono: "987654321", "987 654 321" y "+51 987654321" → "+51987654321"; fijo de Lima "(01) 4567890" → válido con prefijo +51; "12345", "abc", "+1 202 555 0143" (EE. UU.) → ValidationError.
 - email: "  Ana@Ejemplo.COM " → "ana@ejemplo.com"; "no-es-correo" → ValidationError.
test_models.py (insertando DIRECTO con objects.create, sin formularios, para demostrar que la BD bloquea):
 - DNI "1234567a" → IntegrityError
 - dos contactos activos con el mismo DNI → IntegrityError
 - mismo DNI permitido si el primero tiene deleted_at (soft-delete)
 - Contact.objects excluye los eliminados y Contact.todos los incluye
 - teléfono "987654321" sin +51 → IntegrityError; mismo teléfono dos veces en el mismo contacto → IntegrityError; mismo teléfono en dos contactos distintos → permitido
 - email con mayúsculas → IntegrityError; mismo email dos veces en el mismo contacto → IntegrityError
 - borrar un User que es created_by de un contacto → ProtectedError
 - str(contact) no contiene el DNI
Cada test que espera IntegrityError debe envolver la operación en transaction.atomic().
