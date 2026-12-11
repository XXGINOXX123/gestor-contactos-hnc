from io import BytesIO

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from contacts.models import Contact, ContactEmail, ContactPhone

DNI = "12345678"
FILAS_EN_PANTALLA = 3  # 1 mínima + 2 extra, como las pinta el navegador


def bytes_jpeg():
    buffer = BytesIO()
    Image.new("RGB", (20, 20), (180, 40, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


def foto_valida():
    return SimpleUploadedFile("foto.jpg", bytes_jpeg(), content_type="image/jpeg")


@pytest.fixture(autouse=True)
def fotos_en_tmp(settings, tmp_path):
    """Las fotos de estos tests se escriben en tmp_path, nunca en private_media."""
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def bloque(prefijo, campo, nuevos=(), existentes=(), borrar=()):
    """Datos POST de un formset, rellenando con filas vacías como el navegador."""
    filas = [(obj.pk, getattr(obj, campo)) for obj in existentes]
    filas += [(None, valor) for valor in nuevos]
    total = max(len(filas), FILAS_EN_PANTALLA)
    datos = {
        f"{prefijo}-TOTAL_FORMS": str(total),
        f"{prefijo}-INITIAL_FORMS": str(len(existentes)),
        f"{prefijo}-MIN_NUM_FORMS": "1",
        f"{prefijo}-MAX_NUM_FORMS": "5",
    }
    for i in range(total):
        pk, valor = filas[i] if i < len(filas) else (None, "")
        datos[f"{prefijo}-{i}-id"] = pk or ""
        datos[f"{prefijo}-{i}-{campo}"] = valor
        if pk is not None and pk in borrar:
            datos[f"{prefijo}-{i}-DELETE"] = "on"
    return datos


def datos_nuevo(
    nombres="Ana",
    apellidos="Pérez",
    dni=DNI,
    tipo="CLIENTE",
    telefonos=("987654321",),
    correos=("Ana@Ejemplo.com",),
):
    datos = {
        "nombres": nombres,
        "apellidos": apellidos,
        "dni": dni,
        "tipo": tipo,
        "foto": foto_valida(),
    }
    datos |= bloque("telefonos", "numero", nuevos=telefonos)
    datos |= bloque("correos", "email", nuevos=correos)
    return datos


def datos_edicion(contacto, borrar_telefonos=(), **cambios):
    datos = {
        "nombres": contacto.nombres,
        "apellidos": contacto.apellidos,
        "dni": contacto.dni,
        "tipo": contacto.tipo,
    }
    datos |= cambios
    datos |= bloque(
        "telefonos", "numero", existentes=contacto.telefonos.order_by("pk"), borrar=borrar_telefonos
    )
    datos |= bloque("correos", "email", existentes=contacto.correos.order_by("pk"))
    return datos


@pytest.fixture
def usuario(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.fixture
def otro_usuario(django_user_model):
    return django_user_model.objects.create_user(username="luis", password="Clave-De-Prueba-2026")


@pytest.fixture
def cliente(client, usuario):
    client.force_login(usuario)
    return client


@pytest.fixture
def crear_contacto(usuario):
    def _crear(dni=DNI, **extra):
        contacto = Contact.objects.create(
            nombres="Luis",
            apellidos="Quispe",
            dni=dni,
            foto=ContentFile(bytes_jpeg(), name="existente.jpg"),
            created_by=usuario,
            updated_by=usuario,
            **extra,
        )
        ContactPhone.objects.create(contact=contacto, numero="+51912345678")
        ContactEmail.objects.create(contact=contacto, email="luis@ejemplo.com")
        return contacto

    return _crear


# 1 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_anonimo_es_redirigido_al_login(client):
    response = client.get("/contactos/")

    assert response.status_code == 302
    assert response.url == "/login/?next=/contactos/"


@pytest.mark.django_db
def test_home_redirige_a_la_lista(cliente):
    response = cliente.get("/")

    assert response.status_code == 302
    assert response.url == "/contactos/"


@pytest.mark.django_db
def test_formulario_nuevo_se_muestra(cliente):
    response = cliente.get("/contactos/nuevo/")

    assert response.status_code == 200
    assert b"csrfmiddlewaretoken" in response.content
    assert b'name="telefonos-TOTAL_FORMS"' in response.content
    assert b'name="correos-TOTAL_FORMS"' in response.content


# 2 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_valido_normaliza_y_registra_autoria(cliente, usuario):
    response = cliente.post("/contactos/nuevo/", datos_nuevo())

    contacto = Contact.objects.get()
    assert response.status_code == 302
    assert response.url == f"/contactos/{contacto.pk}/"
    assert DNI not in response.url
    assert list(contacto.telefonos.values_list("numero", flat=True)) == ["+51987654321"]
    assert list(contacto.correos.values_list("email", flat=True)) == ["ana@ejemplo.com"]
    assert contacto.created_by == usuario
    assert contacto.updated_by == usuario


# 3 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_sin_telefono_falla(cliente):
    response = cliente.post("/contactos/nuevo/", datos_nuevo(telefonos=()))

    assert response.status_code == 200
    assert "Debe registrar al menos un teléfono." in response.content.decode()
    assert Contact.todos.count() == 0


@pytest.mark.django_db
def test_crear_sin_correo_falla(cliente):
    response = cliente.post("/contactos/nuevo/", datos_nuevo(correos=()))

    assert response.status_code == 200
    assert "Debe registrar al menos un correo." in response.content.decode()
    assert Contact.todos.count() == 0


# 4 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_con_seis_telefonos_falla(cliente):
    telefonos = [f"98765432{i}" for i in range(6)]

    response = cliente.post("/contactos/nuevo/", datos_nuevo(telefonos=telefonos))

    assert response.status_code == 200
    assert "Puede registrar como máximo 5 teléfonos." in response.content.decode()
    assert Contact.todos.count() == 0


# 5 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_telefonos_repetidos_tras_normalizar_fallan(cliente):
    datos = datos_nuevo(telefonos=("987654321", "+51 987 654 321"))

    response = cliente.post("/contactos/nuevo/", datos)

    assert response.status_code == 200
    assert "Hay teléfonos repetidos." in response.content.decode()
    assert Contact.todos.count() == 0


@pytest.mark.django_db
def test_correos_repetidos_tras_normalizar_fallan(cliente):
    datos = datos_nuevo(correos=("ana@ejemplo.com", " ANA@ejemplo.com "))

    response = cliente.post("/contactos/nuevo/", datos)

    assert response.status_code == 200
    assert "Hay correos repetidos." in response.content.decode()
    assert Contact.todos.count() == 0


# 6 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_dni_de_contacto_activo_es_rechazado_en_espanol(cliente, crear_contacto):
    crear_contacto()

    response = cliente.post("/contactos/nuevo/", datos_nuevo())

    assert response.status_code == 200
    assert "Ya existe un contacto activo con este DNI." in response.content.decode()
    assert Contact.todos.filter(dni=DNI).count() == 1


# 7 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_dni_de_contacto_eliminado_esta_permitido(cliente, crear_contacto):
    crear_contacto(deleted_at=timezone.now())

    response = cliente.post("/contactos/nuevo/", datos_nuevo())

    assert response.status_code == 302
    assert Contact.todos.filter(dni=DNI).count() == 2
    assert Contact.objects.filter(dni=DNI).count() == 1


# 8 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_apostrofo_curvo_se_normaliza(cliente):
    response = cliente.post("/contactos/nuevo/", datos_nuevo(nombres="D’Ángelo"))

    assert response.status_code == 302
    assert Contact.objects.get().nombres == "D'Ángelo"


# 9 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_borrar_el_unico_telefono_falla_y_lo_conserva(cliente, crear_contacto):
    contacto = crear_contacto()
    telefono = contacto.telefonos.get()

    datos = datos_edicion(contacto, borrar_telefonos={telefono.pk})
    response = cliente.post(f"/contactos/{contacto.pk}/editar/", datos)

    assert response.status_code == 200
    assert "Debe registrar al menos un teléfono." in response.content.decode()
    assert ContactPhone.objects.filter(pk=telefono.pk).exists()


@pytest.mark.django_db
def test_editar_muestra_casilla_delete_solo_en_filas_existentes(cliente, crear_contacto):
    contacto = crear_contacto()

    contenido = cliente.get(f"/contactos/{contacto.pk}/editar/").content.decode()

    assert 'name="telefonos-0-DELETE"' in contenido
    assert 'name="telefonos-1-DELETE"' not in contenido


# 10 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_editar_nombre_registra_quien_edito(client, usuario, otro_usuario, crear_contacto):
    contacto = crear_contacto()
    client.force_login(otro_usuario)

    response = client.post(
        f"/contactos/{contacto.pk}/editar/", datos_edicion(contacto, nombres="Luis Alberto")
    )

    contacto.refresh_from_db()
    assert response.status_code == 302
    assert response.url == f"/contactos/{contacto.pk}/"
    assert contacto.nombres == "Luis Alberto"
    assert contacto.updated_by == otro_usuario
    assert contacto.created_by == usuario
    assert contacto.telefonos.count() == 1
    assert contacto.correos.count() == 1


# 11 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_eliminar_pide_confirmacion_y_hace_soft_delete(cliente, usuario, crear_contacto):
    contacto = crear_contacto()
    url = f"/contactos/{contacto.pk}/eliminar/"

    confirmacion = cliente.get(url)
    assert confirmacion.status_code == 200
    assert b"csrfmiddlewaretoken" in confirmacion.content
    assert Contact.todos.get(pk=contacto.pk).deleted_at is None

    response = cliente.post(url)
    assert response.status_code == 302
    assert response.url == "/contactos/"

    eliminado = Contact.todos.get(pk=contacto.pk)
    assert eliminado.deleted_at is not None
    assert eliminado.updated_by == usuario
    assert "Quispe" not in cliente.get("/contactos/").content.decode()
    assert cliente.get(f"/contactos/{contacto.pk}/").status_code == 404


@pytest.mark.django_db
def test_eliminar_con_otro_metodo_responde_405(cliente, crear_contacto):
    contacto = crear_contacto()

    response = cliente.put(f"/contactos/{contacto.pk}/eliminar/")

    assert response.status_code == 405
    assert Contact.objects.filter(pk=contacto.pk).exists()


# 12 ------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("get", "/contactos/999999/"),
        ("get", "/contactos/999999/editar/"),
        ("post", "/contactos/999999/editar/"),
        ("get", "/contactos/999999/eliminar/"),
        ("post", "/contactos/999999/eliminar/"),
    ],
)
def test_pk_inexistente_responde_404(cliente, metodo, ruta):
    assert getattr(cliente, metodo)(ruta).status_code == 404


@pytest.mark.django_db
def test_contacto_eliminado_no_se_puede_editar(cliente, crear_contacto):
    contacto = crear_contacto(deleted_at=timezone.now())

    assert cliente.get(f"/contactos/{contacto.pk}/editar/").status_code == 404


# Lista y detalle -------------------------------------------------------------


@pytest.mark.django_db
def test_lista_muestra_primer_telefono_y_correo(cliente, crear_contacto):
    contacto = crear_contacto()

    contenido = cliente.get("/contactos/").content.decode()

    assert "Quispe" in contenido
    assert "+51912345678" in contenido
    assert "luis@ejemplo.com" in contenido
    assert f'href="/contactos/{contacto.pk}/"' in contenido


@pytest.mark.django_db
def test_detalle_muestra_todos_los_datos(cliente, crear_contacto):
    contacto = crear_contacto()

    contenido = cliente.get(f"/contactos/{contacto.pk}/").content.decode()

    for dato in ("Luis", "Quispe", DNI, "Cliente", "+51912345678", "luis@ejemplo.com"):
        assert dato in contenido
