"""Validadores reutilizables del dominio de contactos.

Cada función recibe el valor tal como lo escribió el usuario y devuelve el valor
normalizado, o lanza ValidationError con un mensaje en español. Son la capa
Python de las reglas; la capa de BD son los constraints de contacts/models.py.
"""

import re
import unicodedata

import phonenumbers
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

NOMBRE_MIN = 2
NOMBRE_MAX = 100
EMAIL_MAX = 254

# Solo letras Unicode (incluye tildes y ñ); palabras separadas por un único
# espacio, apóstrofo o guion. [^\W\d_] = carácter de palabra sin dígitos ni "_".
_NOMBRE_RE = re.compile(r"^[^\W\d_]+([ '\-][^\W\d_]+)*$")
# [0-9] y no \d: \d también acepta dígitos de otras escrituras (p. ej. arábigos).
_DNI_RE = re.compile(r"^[0-9]{8}$")
_ESPACIOS_RE = re.compile(r"\s+")


def _texto(v):
    return "" if v is None else str(v)


def normalizar_nombre(v):
    valor = unicodedata.normalize("NFC", _texto(v)).strip()
    valor = _ESPACIOS_RE.sub(" ", valor)
    if not NOMBRE_MIN <= len(valor) <= NOMBRE_MAX:
        raise ValidationError(
            f"Debe tener entre {NOMBRE_MIN} y {NOMBRE_MAX} caracteres.",
            code="longitud_nombre",
        )
    if not _NOMBRE_RE.fullmatch(valor):
        raise ValidationError(
            "Solo se permiten letras, separadas por un espacio, apóstrofo o guion.",
            code="formato_nombre",
        )
    return valor


def validar_dni(v):
    valor = _texto(v).strip()
    if not _DNI_RE.fullmatch(valor):
        raise ValidationError("El DNI debe tener exactamente 8 dígitos.", code="formato_dni")
    return valor


def normalizar_telefono_pe(v):
    mensaje = "Ingresa un número de teléfono peruano válido."
    try:
        numero = phonenumbers.parse(_texto(v), "PE")
    except phonenumbers.NumberParseException:
        raise ValidationError(mensaje, code="telefono_invalido") from None
    if not phonenumbers.is_valid_number(numero) or phonenumbers.region_code_for_number(numero) != "PE":
        raise ValidationError(mensaje, code="telefono_invalido")
    return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.E164)


def normalizar_email(v):
    valor = _texto(v).strip().lower()
    if len(valor) > EMAIL_MAX:
        raise ValidationError(
            f"El correo no puede superar {EMAIL_MAX} caracteres.", code="email_largo"
        )
    try:
        validate_email(valor)
    except ValidationError:
        raise ValidationError("Ingresa un correo electrónico válido.", code="email_invalido") from None
    return valor
