from io import BytesIO

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from contacts.forms import ContactForm, CorreoFormSet, TelefonoFormSet
from contacts.models import Contact, ContactEmail, ContactPhone
from contacts.services import MENSAJE_ERROR_INTEGRIDAD, eliminar_contacto, guardar_contacto

DNI = "12345678"


def bytes_jpeg():
    buffer = BytesIO()
    Image.new("RGB", (20, 20), (180, 40, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def fotos_en_tmp(settings, tmp_path):
    """Las fotos de estos tests se escriben en tmp_path, nunca en private_media."""
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def formularios(dni=DNI):
    """Formulario y formsets ligados a un contacto nuevo, con datos válidos."""
    datos = {
        "nombres": "Ana",
        "apellidos": "Pérez",
        "dni": dni,
        "tipo": "CLIENTE",
        "telefonos-TOTAL_FORMS": "1",
        "telefonos-INITIAL_FORMS": "0",
        "telefonos-0-numero": "987654321",
        "correos-TOTAL_FORMS": "1",
        "correos-INITIAL_FORMS": "0",
        "correos-0-email": "ana@ejemplo.com",
    }
    archivos = {"foto": SimpleUploadedFile("foto.jpg", bytes_jpeg(), content_type="image/jpeg")}
    contacto = Contact()
    form = ContactForm(datos, archivos, instance=contacto)
    telefonos = TelefonoFormSet(datos, instance=contacto, prefix="telefonos")
    correos = CorreoFormSet(datos, instance=contacto, prefix="correos")
    return form, telefonos, correos


@pytest.fixture
def usuario(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.mark.django_db
def test_guardar_contacto_crea_todo_y_registra_autoria(usuario):
    form, telefonos, correos = formularios()
    assert form.is_valid() and telefonos.is_valid() and correos.is_valid()

    contacto = guardar_contacto(form, telefonos, correos, usuario)

    assert contacto is not None
    assert contacto.created_by == usuario
    assert contacto.updated_by == usuario
    assert list(contacto.telefonos.values_list("numero", flat=True)) == ["+51987654321"]
    assert list(contacto.correos.values_list("email", flat=True)) == ["ana@ejemplo.com"]


# 13 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_carrera_de_dni_no_deja_filas_a_medias(usuario):
    form, telefonos, correos = formularios()
    assert form.is_valid() and telefonos.is_valid() and correos.is_valid()

    # Otro usuario guarda el mismo DNI entre la validación y el guardado.
    Contact.objects.create(
        nombres="Luis",
        apellidos="Quispe",
        dni=DNI,
        foto=ContentFile(bytes_jpeg(), name="otra.jpg"),
        created_by=usuario,
        updated_by=usuario,
    )

    resultado = guardar_contacto(form, telefonos, correos, usuario)

    assert resultado is None
    assert MENSAJE_ERROR_INTEGRIDAD in form.non_field_errors()
    assert Contact.todos.filter(dni=DNI).count() == 1
    assert ContactPhone.objects.count() == 0
    assert ContactEmail.objects.count() == 0
    assert form.instance.pk is None


@pytest.mark.django_db
def test_eliminar_contacto_hace_soft_delete(usuario, django_user_model):
    contacto = Contact.objects.create(
        nombres="Luis",
        apellidos="Quispe",
        dni=DNI,
        foto=ContentFile(bytes_jpeg(), name="existente.jpg"),
        created_by=usuario,
        updated_by=usuario,
    )
    otro = django_user_model.objects.create_user(username="luis", password="Clave-De-Prueba-2026")

    eliminar_contacto(contacto, otro)

    contacto.refresh_from_db()
    assert contacto.deleted_at is not None
    assert contacto.updated_by == otro
    assert not Contact.objects.filter(pk=contacto.pk).exists()
    assert Contact.todos.filter(pk=contacto.pk).exists()
