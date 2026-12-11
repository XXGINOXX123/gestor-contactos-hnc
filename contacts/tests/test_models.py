"""Inserta directamente con el ORM (sin formularios) para demostrar que la BD bloquea."""

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from contacts.models import Contact, ContactEmail, ContactPhone, TipoContacto

DNI = "01234567"


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.fixture
def crear_contacto(user):
    def _crear(dni=DNI, **extra):
        datos = {
            "nombres": "José María",
            "apellidos": "Pérez-Núñez",
            "dni": dni,
            "foto": "existente.jpg",  # contact_foto_obligatoria (F3); no se escribe archivo
            "created_by": user,
            "updated_by": user,
        }
        datos.update(extra)
        return Contact.objects.create(**datos)

    return _crear


@pytest.fixture
def contacto(crear_contacto):
    return crear_contacto()


# --- Contact ----------------------------------------------------------------


@pytest.mark.django_db
def test_dni_con_letra_es_rechazado_por_la_bd(crear_contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        crear_contacto(dni="1234567a")


@pytest.mark.django_db
def test_dos_contactos_activos_no_comparten_dni(crear_contacto):
    crear_contacto()

    with pytest.raises(IntegrityError), transaction.atomic():
        crear_contacto()


@pytest.mark.django_db
def test_dni_se_puede_reutilizar_si_el_anterior_esta_eliminado(crear_contacto):
    crear_contacto(deleted_at=timezone.now())

    nuevo = crear_contacto()

    assert Contact.todos.filter(dni=DNI).count() == 2
    assert Contact.objects.get(dni=DNI) == nuevo


@pytest.mark.django_db
def test_tipo_invalido_es_rechazado_por_la_bd(crear_contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        crear_contacto(tipo="OTRO")


@pytest.mark.django_db
def test_nombres_vacios_son_rechazados_por_la_bd(crear_contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        crear_contacto(nombres="")


@pytest.mark.django_db
def test_manager_objects_excluye_eliminados_y_todos_los_incluye(crear_contacto):
    activo = crear_contacto(dni="11111111")
    eliminado = crear_contacto(dni="22222222", deleted_at=timezone.now())

    assert list(Contact.objects.all()) == [activo]
    assert set(Contact.todos.all()) == {activo, eliminado}


@pytest.mark.django_db
def test_tipo_por_defecto_es_cliente(contacto):
    assert contacto.tipo == TipoContacto.CLIENTE


@pytest.mark.django_db
def test_borrar_usuario_creador_esta_protegido(user, contacto):
    with pytest.raises(ProtectedError), transaction.atomic():
        user.delete()

    assert Contact.objects.filter(pk=contacto.pk).exists()


@pytest.mark.django_db
def test_str_no_contiene_el_dni(contacto):
    assert str(contacto) == "Pérez-Núñez, José María"
    assert DNI not in str(contacto)


# --- ContactPhone -----------------------------------------------------------


@pytest.mark.django_db
def test_telefono_sin_prefijo_51_es_rechazado_por_la_bd(contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContactPhone.objects.create(contact=contacto, numero="987654321")


@pytest.mark.django_db
def test_telefono_repetido_en_el_mismo_contacto_es_rechazado(contacto):
    ContactPhone.objects.create(contact=contacto, numero="+51987654321")

    with pytest.raises(IntegrityError), transaction.atomic():
        ContactPhone.objects.create(contact=contacto, numero="+51987654321")


@pytest.mark.django_db
def test_mismo_telefono_en_contactos_distintos_esta_permitido(crear_contacto):
    uno = crear_contacto(dni="11111111")
    otro = crear_contacto(dni="22222222")

    ContactPhone.objects.create(contact=uno, numero="+51987654321")
    ContactPhone.objects.create(contact=otro, numero="+51987654321")

    assert ContactPhone.objects.filter(numero="+51987654321").count() == 2


# --- ContactEmail -----------------------------------------------------------


@pytest.mark.django_db
def test_email_con_mayusculas_es_rechazado_por_la_bd(contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContactEmail.objects.create(contact=contacto, email="Ana@Ejemplo.com")


@pytest.mark.django_db
def test_email_vacio_es_rechazado_por_la_bd(contacto):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContactEmail.objects.create(contact=contacto, email="")


@pytest.mark.django_db
def test_email_repetido_en_el_mismo_contacto_es_rechazado(contacto):
    ContactEmail.objects.create(contact=contacto, email="ana@ejemplo.com")

    with pytest.raises(IntegrityError), transaction.atomic():
        ContactEmail.objects.create(contact=contacto, email="ana@ejemplo.com")
