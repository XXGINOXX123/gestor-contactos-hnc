"""Foto del contacto (R5): validación por bytes, re-codificación, almacenamiento
privado y vista autenticada. Las imágenes se generan en memoria con Pillow y se
guardan en tmp_path, nunca en el private_media real."""

import re
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from PIL import ExifTags, Image

from contacts.forms import ContactForm, CorreoFormSet, TelefonoFormSet
from contacts.fotos import (
    MENSAJE_FORMATO,
    MENSAJE_INVALIDA,
    MENSAJE_PIXELES,
    MENSAJE_TAMANO,
    procesar_foto,
)
from contacts.models import Contact, ContactEmail, ContactPhone
from contacts.services import guardar_contacto

DNI = "12345678"
NOMBRE_UUID_JPG = re.compile(r"^[0-9a-f]{32}\.jpg$")


# --- Utilidades ---------------------------------------------------------------


def imagen(formato="JPEG", tamano=(40, 30), modo="RGB", color=(200, 30, 30), **opciones):
    buffer = BytesIO()
    Image.new(modo, tamano, color).save(buffer, format=formato, **opciones)
    return buffer.getvalue()


def subida(contenido, nombre="foto.jpg", tipo="image/jpeg"):
    return SimpleUploadedFile(nombre, contenido, content_type=tipo)


def abrir(contenido):
    resultado = Image.open(BytesIO(contenido))
    resultado.load()
    return resultado


def archivos_en(directorio):
    return sorted(p.name for p in directorio.iterdir()) if directorio.exists() else []


def datos_alta(foto=None, dni=DNI):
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
    if foto is not None:
        datos["foto"] = foto
    return datos


def datos_edicion(contacto, foto=None, **cambios):
    telefono = contacto.telefonos.get()
    correo = contacto.correos.get()
    datos = {
        "nombres": contacto.nombres,
        "apellidos": contacto.apellidos,
        "dni": contacto.dni,
        "tipo": contacto.tipo,
        "telefonos-TOTAL_FORMS": "1",
        "telefonos-INITIAL_FORMS": "1",
        "telefonos-0-id": telefono.pk,
        "telefonos-0-numero": telefono.numero,
        "correos-TOTAL_FORMS": "1",
        "correos-INITIAL_FORMS": "1",
        "correos-0-id": correo.pk,
        "correos-0-email": correo.email,
    }
    datos |= cambios
    if foto is not None:
        datos["foto"] = foto
    return datos


# --- Fixtures -------------------------------------------------------------------


@pytest.fixture(autouse=True)
def privado(settings, tmp_path):
    directorio = tmp_path / "privado"
    settings.PRIVATE_MEDIA_ROOT = directorio
    return directorio


@pytest.fixture
def usuario(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.fixture
def cliente(client, usuario):
    client.force_login(usuario)
    return client


@pytest.fixture
def contacto(usuario):
    contacto = Contact.objects.create(
        nombres="Luis",
        apellidos="Quispe",
        dni="87654321",
        foto=procesar_foto(subida(imagen())),
        created_by=usuario,
        updated_by=usuario,
    )
    ContactPhone.objects.create(contact=contacto, numero="+51912345678")
    ContactEmail.objects.create(contact=contacto, email="luis@ejemplo.com")
    return contacto


# 1 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_con_jpeg_guarda_uuid_jpg_en_directorio_privado(cliente, privado):
    response = cliente.post("/contactos/nuevo/", datos_alta(subida(imagen())))

    assert response.status_code == 302
    nombre = Contact.objects.get().foto.name
    assert NOMBRE_UUID_JPG.fullmatch(nombre)
    assert archivos_en(privado) == [nombre]
    assert abrir((privado / nombre).read_bytes()).format == "JPEG"


@pytest.mark.parametrize(
    ("formato", "tipo"), [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")]
)
def test_formatos_permitidos_se_recodifican_a_jpeg(formato, tipo):
    resultado = procesar_foto(subida(imagen(formato), tipo=tipo))

    assert NOMBRE_UUID_JPG.fullmatch(resultado.name)
    assert abrir(resultado.read()).format == "JPEG"


def test_jpeg_multiimagen_de_movil_mpo_se_acepta():
    primera = Image.new("RGB", (40, 30), (10, 120, 10))
    segunda = Image.new("RGB", (40, 30), (10, 10, 120))
    buffer = BytesIO()
    primera.save(buffer, format="MPO", save_all=True, append_images=[segunda])
    assert abrir(buffer.getvalue()).format == "MPO"

    resultado = procesar_foto(subida(buffer.getvalue()))

    assert abrir(resultado.read()).format == "JPEG"


def test_se_confia_en_los_bytes_no_en_el_nombre_ni_el_content_type():
    png_disfrazado = subida(imagen("PNG"), nombre="foto.gif", tipo="image/gif")

    assert abrir(procesar_foto(png_disfrazado).read()).format == "JPEG"


# 2 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_sin_foto_falla(cliente, privado):
    response = cliente.post("/contactos/nuevo/", datos_alta())

    assert response.status_code == 200
    assert "La foto es obligatoria." in response.content.decode()
    assert Contact.todos.count() == 0
    assert archivos_en(privado) == []


# 3 ----------------------------------------------------------------------------


def test_archivo_de_mas_de_2_mb_falla(settings):
    grande = subida(b"\xff" * (settings.FOTO_MAX_BYTES + 1))

    with pytest.raises(ValidationError, match=MENSAJE_TAMANO):
        procesar_foto(grande)


@pytest.mark.django_db
def test_crear_con_foto_de_mas_de_2_mb_muestra_error(cliente, settings):
    grande = subida(b"\xff" * (settings.FOTO_MAX_BYTES + 1))

    response = cliente.post("/contactos/nuevo/", datos_alta(grande))

    assert response.status_code == 200
    assert MENSAJE_TAMANO in response.content.decode()
    assert Contact.todos.count() == 0


# 4 ----------------------------------------------------------------------------

SVG = (
    b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
    b"<script>alert(1)</script></svg>"
)


@pytest.mark.parametrize(
    ("contenido", "nombre", "tipo"),
    [
        (b"esto es texto plano, no una imagen", "foto.jpg", "image/jpeg"),
        (SVG, "foto.svg", "image/svg+xml"),
        (SVG, "foto.jpg", "image/jpeg"),
        (imagen("GIF", modo="P", color=1), "foto.gif", "image/gif"),
        (imagen("GIF", modo="P", color=1), "foto.jpg", "image/jpeg"),
        (imagen("BMP"), "foto.jpg", "image/jpeg"),
    ],
    ids=["texto-como-jpg", "svg", "svg-como-jpg", "gif", "gif-como-jpg", "bmp-como-jpg"],
)
def test_formatos_no_permitidos_fallan(contenido, nombre, tipo):
    with pytest.raises(ValidationError, match=MENSAJE_FORMATO):
        procesar_foto(subida(contenido, nombre=nombre, tipo=tipo))


def test_jpeg_truncado_da_error_generico():
    completo = imagen(tamano=(200, 200))

    with pytest.raises(ValidationError, match=MENSAJE_INVALIDA):
        procesar_foto(subida(completo[: len(completo) // 2]))


# 5 ----------------------------------------------------------------------------


def test_exif_y_gps_se_eliminan():
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "CamaraDePrueba"
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = "S"
    gps[ExifTags.GPS.GPSLatitude] = (12.0, 2.0, 46.0)
    original = imagen(exif=exif)
    assert abrir(original).getexif().get_ifd(ExifTags.IFD.GPSInfo)  # precondición

    guardada = abrir(procesar_foto(subida(original)).read())

    assert "exif" not in guardada.info
    assert len(guardada.getexif()) == 0


# 6 ----------------------------------------------------------------------------


def test_png_transparente_se_guarda_como_jpeg_rgb_con_fondo_blanco():
    transparente = imagen("PNG", modo="RGBA", color=(255, 0, 0, 0))

    guardada = abrir(procesar_foto(subida(transparente, "foto.png", "image/png")).read())

    assert guardada.format == "JPEG"
    assert guardada.mode == "RGB"
    assert all(canal >= 250 for canal in guardada.getpixel((5, 5)))


# 7 ----------------------------------------------------------------------------


def test_imagen_grande_se_reduce_a_1024_px():
    guardada = abrir(procesar_foto(subida(imagen(tamano=(3000, 2000)))).read())

    assert max(guardada.size) <= 1024
    assert guardada.size == (1024, 683)


# 8 ----------------------------------------------------------------------------


def test_bomba_supera_foto_max_pixeles():
    with override_settings(FOTO_MAX_PIXELES=100), pytest.raises(ValidationError, match=MENSAJE_PIXELES):
        procesar_foto(subida(imagen(tamano=(20, 20))))


def test_decompression_bomb_warning_de_pillow_se_trata_como_error(monkeypatch):
    # 12x12 = 144 px: entre MAX_IMAGE_PIXELS y su doble, Pillow solo emite un warning.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(ValidationError, match=MENSAJE_PIXELES):
        procesar_foto(subida(imagen(tamano=(12, 12))))


# 9 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_editar_sin_foto_nueva_conserva_la_actual(cliente, contacto, privado):
    nombre_original = contacto.foto.name

    response = cliente.post(f"/contactos/{contacto.pk}/editar/", datos_edicion(contacto))

    contacto.refresh_from_db()
    assert response.status_code == 302
    assert contacto.foto.name == nombre_original
    assert archivos_en(privado) == [nombre_original]


@pytest.mark.django_db
def test_reemplazar_foto_borra_la_antigua_tras_el_commit(
    cliente, contacto, privado, django_capture_on_commit_callbacks
):
    antigua = contacto.foto.name

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        response = cliente.post(
            f"/contactos/{contacto.pk}/editar/", datos_edicion(contacto, foto=subida(imagen("PNG")))
        )

    contacto.refresh_from_db()
    assert response.status_code == 302
    assert len(callbacks) == 1
    assert contacto.foto.name != antigua
    assert NOMBRE_UUID_JPG.fullmatch(contacto.foto.name)
    assert archivos_en(privado) == [contacto.foto.name]


@pytest.mark.django_db
def test_sin_commit_la_foto_antigua_no_se_borra(
    cliente, contacto, privado, django_capture_on_commit_callbacks
):
    antigua = contacto.foto.name

    with django_capture_on_commit_callbacks(execute=False):
        cliente.post(
            f"/contactos/{contacto.pk}/editar/", datos_edicion(contacto, foto=subida(imagen()))
        )

    assert (privado / antigua).exists()


def _formularios(datos, archivos, instancia):
    form = ContactForm(datos, archivos, instance=instancia)
    telefonos = TelefonoFormSet(datos, instance=instancia, prefix="telefonos")
    correos = CorreoFormSet(datos, instance=instancia, prefix="correos")
    assert form.is_valid() and telefonos.is_valid() and correos.is_valid()
    return form, telefonos, correos


def _competidor(usuario, dni):
    return Contact.objects.create(
        nombres="Otro",
        apellidos="Contacto",
        dni=dni,
        foto=ContentFile(imagen(), name="competidor.jpg"),
        created_by=usuario,
        updated_by=usuario,
    )


@pytest.mark.django_db
def test_integrity_error_al_crear_no_deja_foto_huerfana(usuario, privado):
    form, telefonos, correos = _formularios(
        datos_alta(), {"foto": subida(imagen())}, Contact()
    )
    competidor = _competidor(usuario, DNI)

    assert guardar_contacto(form, telefonos, correos, usuario) is None
    assert archivos_en(privado) == [competidor.foto.name]


@pytest.mark.django_db
def test_integrity_error_al_editar_conserva_la_antigua_y_borra_la_nueva(
    usuario, contacto, privado, django_capture_on_commit_callbacks
):
    antigua = contacto.foto.name
    form, telefonos, correos = _formularios(
        datos_edicion(contacto, dni=DNI), {"foto": subida(imagen())}, contacto
    )
    competidor = _competidor(usuario, DNI)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        assert guardar_contacto(form, telefonos, correos, usuario) is None

    assert callbacks == []
    assert Contact.objects.get(pk=contacto.pk).foto.name == antigua
    assert archivos_en(privado) == sorted([antigua, competidor.foto.name])


# 10 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_vista_foto_anonimo_redirige_al_login(client, contacto):
    response = client.get(f"/contactos/{contacto.pk}/foto/")

    assert response.status_code == 302
    assert response.url == f"/login/?next=/contactos/{contacto.pk}/foto/"


@pytest.mark.django_db
def test_vista_foto_autenticado_sirve_jpeg_privado(cliente, contacto, privado):
    response = cliente.get(f"/contactos/{contacto.pk}/foto/")

    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "private, no-store"
    assert response["Content-Disposition"] == "inline"
    assert b"".join(response.streaming_content) == (privado / contacto.foto.name).read_bytes()


@pytest.mark.django_db
def test_vista_foto_de_contacto_eliminado_responde_404(cliente, contacto):
    contacto.deleted_at = timezone.now()
    contacto.save()

    assert cliente.get(f"/contactos/{contacto.pk}/foto/").status_code == 404


@pytest.mark.django_db
def test_vista_foto_con_pk_inexistente_responde_404(cliente):
    assert cliente.get("/contactos/999999/foto/").status_code == 404


@pytest.mark.django_db
def test_vista_foto_solo_admite_get(cliente, contacto):
    assert cliente.post(f"/contactos/{contacto.pk}/foto/").status_code == 405


# 11 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_formulario_no_permite_quitar_la_foto(cliente, contacto):
    for url in ("/contactos/nuevo/", f"/contactos/{contacto.pk}/editar/"):
        contenido = cliente.get(url).content.decode()

        assert "foto-clear" not in contenido
        assert 'enctype="multipart/form-data"' in contenido
        assert 'accept="image/jpeg,image/png,image/webp"' in contenido


@pytest.mark.django_db
def test_edicion_y_detalle_muestran_la_foto(cliente, contacto):
    url_foto = f'src="/contactos/{contacto.pk}/foto/"'

    assert url_foto in cliente.get(f"/contactos/{contacto.pk}/editar/").content.decode()
    detalle = cliente.get(f"/contactos/{contacto.pk}/").content.decode()
    assert url_foto in detalle
    assert 'alt="Foto del contacto"' in detalle


# 12 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_bd_rechaza_contacto_sin_foto(usuario):
    with pytest.raises(IntegrityError), transaction.atomic():
        Contact.objects.create(
            nombres="Ana", apellidos="Pérez", dni=DNI, created_by=usuario, updated_by=usuario
        )
