import pytest
from django.core.exceptions import ValidationError

from contacts.validators import (
    normalizar_email,
    normalizar_nombre,
    normalizar_telefono_pe,
    validar_dni,
)

# --- Nombres ----------------------------------------------------------------


def test_nombre_se_recorta_y_colapsa_espacios():
    assert normalizar_nombre("  josé   maría  ") == "josé maría"


@pytest.mark.parametrize("valor", ["O'Brien", "Pérez-Núñez"])
def test_nombre_acepta_apostrofo_guion_tildes_y_enie(valor):
    assert normalizar_nombre(valor) == valor


def test_nombre_se_normaliza_a_nfc():
    descompuesto = "José"  # "e" + tilde combinable
    assert normalizar_nombre(descompuesto) == "José"


@pytest.mark.parametrize("valor", ["A", "J0sé", "Ana  --  Li", "a" * 101, "", None])
def test_nombre_invalido(valor):
    with pytest.raises(ValidationError):
        normalizar_nombre(valor)


# --- DNI --------------------------------------------------------------------


def test_dni_conserva_el_cero_inicial():
    assert validar_dni("01234567") == "01234567"


def test_dni_se_recorta():
    assert validar_dni(" 01234567 ") == "01234567"


@pytest.mark.parametrize(
    "valor",
    ["1234567", "123456789", "1234567a", " ٠١٢٣٤٥٦٧"],
)
def test_dni_invalido(valor):
    with pytest.raises(ValidationError):
        validar_dni(valor)


# --- Teléfono ---------------------------------------------------------------


@pytest.mark.parametrize("valor", ["987654321", "987 654 321", "+51 987654321"])
def test_celular_se_normaliza_a_e164(valor):
    assert normalizar_telefono_pe(valor) == "+51987654321"


def test_fijo_de_lima_es_valido_con_prefijo_51():
    resultado = normalizar_telefono_pe("(01) 4567890")
    assert resultado.startswith("+51")
    assert resultado == "+5114567890"


@pytest.mark.parametrize("valor", ["12345", "abc", "+1 202 555 0143", ""])
def test_telefono_invalido(valor):
    with pytest.raises(ValidationError):
        normalizar_telefono_pe(valor)


# --- Correo -----------------------------------------------------------------


def test_email_se_recorta_y_pasa_a_minusculas():
    assert normalizar_email("  Ana@Ejemplo.COM ") == "ana@ejemplo.com"


@pytest.mark.parametrize("valor", ["no-es-correo", "", "a" * 245 + "@ejemplo.com"])
def test_email_invalido(valor):
    with pytest.raises(ValidationError):
        normalizar_email(valor)
