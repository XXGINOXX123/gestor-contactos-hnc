"""F5 / E1: comando restaurar_contacto (listar y restaurar eliminados sin exponer el DNI)."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.utils import timezone

from contacts.management.commands.restaurar_contacto import MENSAJE_DNI_ACTIVO
from contacts.models import Contact

DNI = "45678912"


def ejecutar(*args, **opciones):
    salida = StringIO()
    errores = StringIO()
    call_command("restaurar_contacto", *args, stdout=salida, stderr=errores, **opciones)
    return salida.getvalue() + errores.getvalue()


@pytest.fixture
def usuario(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.fixture
def crear(usuario):
    def _crear(dni=DNI, nombres="Rosa", apellidos="Quispe", eliminado=False):
        return Contact.objects.create(
            nombres=nombres,
            apellidos=apellidos,
            dni=dni,
            # contact_foto_obligatoria: basta un nombre; el comando no toca el archivo.
            foto="existente.jpg",
            created_by=usuario,
            updated_by=usuario,
            deleted_at=timezone.now() if eliminado else None,
        )

    return _crear


# 9 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_restaurar_un_eliminado_vuelve_a_la_lista(client, usuario, crear):
    contacto = crear(eliminado=True)
    client.force_login(usuario)
    assert "Quispe" not in client.get("/contactos/").content.decode()

    salida = ejecutar(str(contacto.pk))

    assert salida.strip() == f"Contacto {contacto.pk} restaurado."
    assert Contact.objects.filter(pk=contacto.pk).exists()
    assert Contact.todos.get(pk=contacto.pk).deleted_at is None
    assert "Quispe" in client.get("/contactos/").content.decode()
    assert client.get(f"/contactos/{contacto.pk}/").status_code == 200


# 10 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_no_se_restaura_si_hay_un_activo_con_el_mismo_dni(crear):
    eliminado = crear(eliminado=True)
    crear(nombres="Otra", apellidos="Persona")  # activo, mismo DNI

    with pytest.raises(CommandError, match=MENSAJE_DNI_ACTIVO):
        ejecutar(str(eliminado.pk))

    assert Contact.todos.get(pk=eliminado.pk).deleted_at is not None


@pytest.mark.django_db
def test_carrera_integrity_error_da_el_mismo_mensaje(crear, monkeypatch):
    eliminado = crear(eliminado=True)

    def save_que_choca(self, *args, **kwargs):
        raise IntegrityError("UNIQUE constraint failed")

    monkeypatch.setattr(Contact, "save", save_que_choca)

    with pytest.raises(CommandError, match=MENSAJE_DNI_ACTIVO):
        ejecutar(str(eliminado.pk))

    assert Contact.todos.get(pk=eliminado.pk).deleted_at is not None


@pytest.mark.django_db
def test_mismo_dni_en_otro_eliminado_no_impide_restaurar(crear):
    crear(eliminado=True, nombres="Antigua")
    eliminado = crear(eliminado=True)

    ejecutar(str(eliminado.pk))

    assert Contact.objects.get(dni=DNI) == eliminado


# 11 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_restaurar_un_contacto_activo_falla(crear):
    activo = crear()

    with pytest.raises(CommandError, match="no está eliminado"):
        ejecutar(str(activo.pk))


@pytest.mark.django_db
def test_restaurar_un_id_inexistente_falla():
    with pytest.raises(CommandError, match="No existe el contacto 999999"):
        ejecutar("999999")


@pytest.mark.django_db
def test_sin_argumentos_o_con_ambos_falla(crear):
    with pytest.raises(CommandError):
        ejecutar()
    with pytest.raises(CommandError):
        ejecutar("1", listar=True)


# 12 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_listar_muestra_eliminados_sin_dni(crear):
    eliminado = crear(eliminado=True)
    crear(dni="11112222", nombres="Activo", apellidos="Visible")

    salida = ejecutar(listar=True)

    assert str(eliminado.pk) in salida
    assert "Quispe" in salida and "Rosa" in salida
    assert timezone.localtime(eliminado.deleted_at).strftime("%d/%m/%Y") in salida
    assert "Visible" not in salida  # los activos no se listan
    assert DNI not in salida
    assert "11112222" not in salida


@pytest.mark.django_db
def test_listar_sin_eliminados():
    assert ejecutar(listar=True).strip() == "No hay contactos eliminados."


@pytest.mark.django_db
def test_ni_la_restauracion_ni_sus_errores_muestran_el_dni(crear):
    eliminado = crear(eliminado=True)

    assert DNI not in ejecutar(str(eliminado.pk))

    otro = crear(dni="33334444", eliminado=True)
    crear(dni="33334444", nombres="Activa")
    with pytest.raises(CommandError) as error:
        ejecutar(str(otro.pk))
    assert "33334444" not in str(error.value)
