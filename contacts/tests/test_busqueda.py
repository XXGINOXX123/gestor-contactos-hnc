"""F4: búsqueda normalizada, filtro por tipo y paginación sin datos en la URL.

Las fotos se escriben en tmp_path (nunca en private_media), como en el resto de tests.
"""

import importlib
import re
from io import BytesIO
from pathlib import Path

import pytest
from django.apps import apps as django_apps
from django.conf import settings as django_settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from contacts.busqueda import buscar_contactos, normalizar_busqueda
from contacts.forms import BusquedaForm
from contacts.models import Contact, ContactEmail, ContactPhone
from contacts.views import CLAVE_BUSQUEDA

URL_LISTA = "/contactos/"
HREF_RE = re.compile(r'href="([^"]*)"')


# --- Utilidades ----------------------------------------------------------------


def bytes_jpeg():
    buffer = BytesIO()
    Image.new("RGB", (20, 20), (40, 120, 180)).save(buffer, format="JPEG")
    return buffer.getvalue()


def foto_subida():
    return SimpleUploadedFile("foto.jpg", bytes_jpeg(), content_type="image/jpeg")


def buscar(q="", tipo=""):
    return list(buscar_contactos(Contact.objects.all(), q, tipo))


def hrefs(response):
    return HREF_RE.findall(response.content.decode())


def enlaces_de_pagina(response):
    return [h for h in hrefs(response) if h.startswith("?")]


def datos_alta(nombres="José", apellidos="Núñez", dni="12345678"):
    return {
        "nombres": nombres,
        "apellidos": apellidos,
        "dni": dni,
        "tipo": "CLIENTE",
        "foto": foto_subida(),
        "telefonos-TOTAL_FORMS": "1",
        "telefonos-INITIAL_FORMS": "0",
        "telefonos-0-numero": "987654321",
        "correos-TOTAL_FORMS": "1",
        "correos-INITIAL_FORMS": "0",
        "correos-0-email": "jose@ejemplo.com",
    }


def datos_edicion(contacto, **cambios):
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
    return datos | cambios


# --- Fixtures --------------------------------------------------------------------


@pytest.fixture(autouse=True)
def fotos_en_tmp(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


@pytest.fixture
def usuario(django_user_model):
    return django_user_model.objects.create_user(username="ana", password="Clave-De-Prueba-2026")


@pytest.fixture
def cliente(client, usuario):
    client.force_login(usuario)
    return client


@pytest.fixture
def crear(usuario):
    def _crear(nombres, apellidos, dni, tipo="CLIENTE", telefono=None, correo=None, **extra):
        contacto = Contact.objects.create(
            nombres=nombres,
            apellidos=apellidos,
            dni=dni,
            tipo=tipo,
            foto=ContentFile(bytes_jpeg(), name="foto.jpg"),
            created_by=usuario,
            updated_by=usuario,
            **extra,
        )
        if telefono:
            ContactPhone.objects.create(contact=contacto, numero=telefono)
        if correo:
            ContactEmail.objects.create(contact=contacto, email=correo)
        return contacto

    return _crear


@pytest.fixture
def varios(crear):
    """Ana Pérez, Ana Gómez y José Núñez, con DNI, teléfono y correo distintos."""
    return {
        "ana_perez": crear(
            "Ana", "Pérez", "12345678", telefono="+51955555555", correo="ana@ejemplo.com"
        ),
        "ana_gomez": crear(
            "Ana", "Gómez", "99123499", telefono="+51966666666", correo="gomez@ejemplo.com"
        ),
        "jose": crear(
            "José", "Núñez", "55555555", telefono="+51987654321", correo="jnunez@ejemplo.com"
        ),
    }


# 1 ----------------------------------------------------------------------------


def test_normalizar_busqueda_quita_tildes_mayusculas_y_espacios():
    assert normalizar_busqueda("  José   NÚÑEZ ") == "jose nunez"


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("José Núñez", "jose nunez"),
        ("D'Ángelo Pérez-Rojas", "d'angelo perez-rojas"),
        ("MÜLLER\tçelik\n", "muller celik"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalizar_busqueda_casos(texto, esperado):
    assert normalizar_busqueda(texto) == esperado


# 2 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_crear_por_la_vista_rellena_busqueda(cliente):
    response = cliente.post("/contactos/nuevo/", datos_alta())

    assert response.status_code == 302
    assert Contact.objects.get().busqueda == "jose nunez"


@pytest.mark.django_db
def test_editar_el_apellido_actualiza_busqueda(cliente, crear):
    contacto = crear("José", "Núñez", "12345678", telefono="+51987654321", correo="j@ejemplo.com")
    assert contacto.busqueda == "jose nunez"

    response = cliente.post(
        f"/contactos/{contacto.pk}/editar/", datos_edicion(contacto, apellidos="Ñandú Ríos")
    )

    contacto.refresh_from_db()
    assert response.status_code == 302
    assert contacto.busqueda == "jose nandu rios"


@pytest.mark.django_db
def test_save_con_update_fields_de_nombre_tambien_guarda_busqueda(crear):
    contacto = crear("José", "Núñez", "12345678")
    contacto.apellidos = "Gómez"

    contacto.save(update_fields=["apellidos"])

    contacto.refresh_from_db()
    assert contacto.busqueda == "jose gomez"


@pytest.mark.django_db
def test_migracion_0003_rellena_busqueda_incluidos_los_eliminados(crear):
    activo = crear("José", "Núñez", "12345678")
    eliminado = crear("Ána", "Pérez", "87654321", deleted_at=timezone.now())
    Contact.todos.update(busqueda="")  # como quedan las filas justo tras AddField

    migracion = importlib.import_module("contacts.migrations.0003_contact_busqueda")
    migracion.rellenar_busqueda(django_apps, None)

    assert Contact.todos.get(pk=activo.pk).busqueda == "jose nunez"
    assert Contact.todos.get(pk=eliminado.pk).busqueda == "ana perez"


# 3 ----------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("q", ["jose", "JOSE", "José", "  josé  "])
def test_buscar_jose_sin_importar_tildes_ni_mayusculas(varios, q):
    assert buscar(q) == [varios["jose"]]


@pytest.mark.django_db
@pytest.mark.parametrize("q", ["nunez", "NÚÑEZ", "Nuñez"])
def test_buscar_nunez_encuentra_a_nunez(varios, q):
    assert buscar(q) == [varios["jose"]]


# 4 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_cada_palabra_debe_coincidir(varios):
    resultado = buscar("ana perez")

    assert resultado == [varios["ana_perez"]]
    assert varios["ana_gomez"] not in resultado


@pytest.mark.django_db
def test_el_orden_de_las_palabras_no_importa(varios):
    assert buscar("perez ana") == [varios["ana_perez"]]


@pytest.mark.django_db
def test_una_palabra_comun_devuelve_ambos_ordenados_por_apellido(varios):
    assert buscar("ana") == [varios["ana_gomez"], varios["ana_perez"]]


# 5 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_prefijo_de_dni_encuentra_el_contacto(varios):
    # 99123499 contiene "1234" pero no empieza por él: no coincide.
    assert buscar("1234") == [varios["ana_perez"]]


@pytest.mark.django_db
@pytest.mark.parametrize("q", ["987 654", "987-654", "(987) 654", "+51 987654321"])
def test_parte_de_telefono_con_separadores_encuentra_el_contacto(varios, q):
    assert buscar(q) == [varios["jose"]]


@pytest.mark.django_db
def test_parte_de_correo_encuentra_el_contacto(varios):
    assert buscar("ana@") == [varios["ana_perez"]]
    assert buscar("ANA@Ejemplo") == [varios["ana_perez"]]


@pytest.mark.django_db
def test_texto_sin_arroba_tambien_busca_en_correos(varios):
    assert buscar("jnunez") == [varios["jose"]]


@pytest.mark.django_db
def test_varios_telefonos_que_coinciden_no_duplican_el_contacto(crear):
    contacto = crear("José", "Núñez", "12345678", telefono="+51987654321")
    ContactPhone.objects.create(contact=contacto, numero="+51987654322")

    assert buscar("98765432") == [contacto]


@pytest.mark.django_db
def test_comodines_sql_se_buscan_literalmente(varios):
    assert buscar("%") == []
    assert buscar("_") == []


@pytest.mark.django_db
def test_q_vacia_devuelve_todos_ordenados(varios):
    esperado = [varios["ana_gomez"], varios["jose"], varios["ana_perez"]]

    assert buscar("") == esperado
    assert buscar("   ") == esperado


# 6 ----------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("q", ["", "rosa", "11112222", "+51911112222", "rosa@"])
def test_contacto_eliminado_nunca_aparece(crear, varios, q):
    crear(
        "Rosa",
        "Eliminada",
        "11112222",
        telefono="+51911112222",
        correo="rosa@ejemplo.com",
        deleted_at=timezone.now(),
    )

    assert all(c.nombres != "Rosa" for c in buscar(q))


@pytest.mark.django_db
def test_contacto_eliminado_no_aparece_en_la_vista(cliente, crear):
    crear("Rosa", "Eliminada", "11112222", deleted_at=timezone.now())
    cliente.post(URL_LISTA, {"q": "rosa", "tipo": ""})

    response = cliente.get(URL_LISTA)

    assert "Eliminada" not in response.content.decode()
    assert response.context["page_obj"].paginator.count == 0


# 7 ----------------------------------------------------------------------------


@pytest.fixture
def por_tipo(crear):
    return {
        "cliente": crear("Carla", "Cliente", "10000001", tipo="CLIENTE"),
        "proveedor": crear("Pedro", "Proveedor", "10000002", tipo="PROVEEDOR"),
        "ambos": crear("Alba", "Ambos", "10000003", tipo="AMBOS"),
    }


@pytest.mark.django_db
def test_filtro_clientes_incluye_ambos_y_excluye_proveedores(por_tipo):
    resultado = buscar(tipo="CLIENTE")

    assert set(resultado) == {por_tipo["cliente"], por_tipo["ambos"]}


@pytest.mark.django_db
def test_filtro_proveedores_incluye_ambos_y_excluye_clientes(por_tipo):
    resultado = buscar(tipo="PROVEEDOR")

    assert set(resultado) == {por_tipo["proveedor"], por_tipo["ambos"]}


@pytest.mark.django_db
def test_sin_tipo_devuelve_todos(por_tipo):
    assert set(buscar(tipo="")) == set(por_tipo.values())


@pytest.mark.django_db
def test_filtro_de_tipo_y_texto_se_combinan(por_tipo):
    assert buscar("pedro", "CLIENTE") == []
    assert buscar("pedro", "PROVEEDOR") == [por_tipo["proveedor"]]


@pytest.mark.django_db
def test_filtro_de_tipo_desde_la_vista(cliente, por_tipo):
    cliente.post(URL_LISTA, {"q": "", "tipo": "PROVEEDOR"})

    contenido = cliente.get(URL_LISTA).content.decode()

    assert "Proveedor</a>" in contenido
    assert "Ambos</a>" in contenido
    assert "Cliente</a>" not in contenido


# 8 ----------------------------------------------------------------------------


@pytest.fixture
def veinticinco(crear):
    return [crear("Ana", "Torres", f"{20000000 + i}") for i in range(25)]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("page", "numero", "cantidad"),
    [
        (None, 1, 10),
        ("1", 1, 10),
        ("3", 3, 5),
        ("999", 3, 5),
        ("abc", 1, 10),
        ("0", 3, 5),
        ("-1", 3, 5),
    ],
)
def test_paginacion_de_25_contactos(cliente, veinticinco, page, numero, cantidad):
    response = cliente.get(URL_LISTA, {"page": page} if page is not None else {})

    page_obj = response.context["page_obj"]
    assert response.status_code == 200
    assert page_obj.number == numero
    assert len(page_obj.object_list) == cantidad
    assert page_obj.paginator.num_pages == 3
    assert "25 resultados" in response.content.decode()
    assert f"Página {numero} de 3" in response.content.decode()


@pytest.mark.django_db
def test_paginas_ordenadas_y_sin_repetidos(cliente, veinticinco):
    vistos = []
    for pagina in ("1", "2", "3"):
        vistos += list(cliente.get(URL_LISTA, {"page": pagina}).context["page_obj"].object_list)

    assert [c.pk for c in vistos] == sorted(c.pk for c in veinticinco)


# 9 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_post_de_busqueda_redirige_a_la_lista_sin_parametros(cliente, varios):
    response = cliente.post(URL_LISTA, {"q": "12345678", "tipo": "CLIENTE"})

    assert response.status_code == 302
    assert response.url == URL_LISTA
    assert cliente.session[CLAVE_BUSQUEDA] == {"q": "12345678", "tipo": "CLIENTE"}


@pytest.mark.django_db
def test_enlaces_de_paginacion_no_llevan_q_tipo_ni_dni(cliente, crear):
    for i in range(15):
        crear("Ana", "Torres", f"3000{i:04d}")
    dni_buscado = "3000"

    redireccion = cliente.post(URL_LISTA, {"q": dni_buscado, "tipo": "CLIENTE"})
    pagina_1 = cliente.get(URL_LISTA)

    assert redireccion.url == URL_LISTA
    assert pagina_1.context["page_obj"].paginator.count == 15
    enlaces = enlaces_de_pagina(pagina_1)
    assert enlaces == ["?page=2"]
    for href in [redireccion.url, *hrefs(pagina_1)]:
        assert dni_buscado not in href
        assert "q=" not in href
        assert "tipo" not in href
        assert "CLIENTE" not in href


@pytest.mark.django_db
def test_la_busqueda_persiste_al_cambiar_de_pagina(cliente, crear):
    for i in range(12):
        crear("Ana", "Rojas", f"4000{i:04d}")
    for i in range(3):
        crear("Luis", "Vega", f"5000{i:04d}")
    cliente.post(URL_LISTA, {"q": "rojas", "tipo": ""})

    pagina_2 = cliente.get(URL_LISTA, {"page": "2"})

    page_obj = pagina_2.context["page_obj"]
    assert page_obj.number == 2
    assert page_obj.paginator.count == 12
    assert [c.apellidos for c in page_obj.object_list] == ["Rojas", "Rojas"]
    contenido = pagina_2.content.decode()
    assert "12 resultados" in contenido
    assert "Vega" not in contenido
    assert enlaces_de_pagina(pagina_2) == ["?page=1"]
    # El formulario muestra la búsqueda vigente.
    assert 'value="rojas"' in contenido


@pytest.mark.django_db
def test_sin_resultados_muestra_mensaje_claro(cliente, varios):
    cliente.post(URL_LISTA, {"q": "zzzz", "tipo": ""})

    contenido = cliente.get(URL_LISTA).content.decode()

    assert "0 resultados" in contenido
    assert "No se encontraron contactos que coincidan con la búsqueda." in contenido


@pytest.mark.django_db
def test_un_resultado_en_singular(cliente, varios):
    cliente.post(URL_LISTA, {"q": "jose", "tipo": ""})

    contenido = cliente.get(URL_LISTA).content.decode()

    assert re.search(r"\b1 resultado\b", contenido)
    assert "1 resultados" not in contenido


@pytest.mark.django_db
def test_formulario_de_busqueda_es_post_con_csrf(cliente):
    contenido = cliente.get(URL_LISTA).content.decode()

    assert 'method="post"' in contenido
    assert "csrfmiddlewaretoken" in contenido
    assert ">Buscar</button>" in contenido
    assert 'name="limpiar"' in contenido
    assert '<select name="tipo"' in contenido


# 10 ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_limpiar_borra_la_busqueda_de_la_sesion(cliente, varios):
    cliente.post(URL_LISTA, {"q": "jose", "tipo": "CLIENTE"})
    assert CLAVE_BUSQUEDA in cliente.session

    response = cliente.post(URL_LISTA, {"q": "jose", "tipo": "CLIENTE", "limpiar": "1"})

    assert response.status_code == 302
    assert response.url == URL_LISTA
    assert CLAVE_BUSQUEDA not in cliente.session
    assert cliente.get(URL_LISTA).context["page_obj"].paginator.count == 3


# 11 ---------------------------------------------------------------------------


def test_busqueda_form_rechaza_q_de_101_caracteres():
    form = BusquedaForm({"q": "a" * 101, "tipo": ""})

    assert not form.is_valid()
    assert "q" in form.errors


def test_busqueda_form_rechaza_tipo_desconocido():
    form = BusquedaForm({"q": "", "tipo": "AMBOS"})

    assert not form.is_valid()
    assert "tipo" in form.errors


@pytest.mark.django_db
def test_post_con_q_de_101_caracteres_muestra_error_y_no_cambia_la_sesion(cliente, varios):
    cliente.post(URL_LISTA, {"q": "jose", "tipo": ""})

    response = cliente.post(URL_LISTA, {"q": "a" * 101, "tipo": ""})

    assert response.status_code == 200
    assert "q" in response.context["form"].errors
    assert "errorlist" in response.content.decode()
    assert cliente.session[CLAVE_BUSQUEDA] == {"q": "jose", "tipo": ""}
    # Se sigue mostrando la búsqueda vigente.
    assert response.context["page_obj"].paginator.count == 1


@pytest.mark.django_db
def test_busqueda_corrupta_en_la_sesion_se_ignora(cliente, varios):
    sesion = cliente.session
    sesion[CLAVE_BUSQUEDA] = {"q": "x" * 500, "tipo": "OTRO"}
    sesion.save()

    response = cliente.get(URL_LISTA)

    assert response.status_code == 200
    assert response.context["page_obj"].paginator.count == 3


# 12 ---------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("metodo", ["get", "post"])
def test_anonimo_es_redirigido_al_login(client, metodo):
    response = getattr(client, metodo)(URL_LISTA, {"q": "jose"} if metodo == "post" else {})

    assert response.status_code == 302
    assert response.url == f"/login/?next={URL_LISTA}"
    assert CLAVE_BUSQUEDA not in client.session


# 13 ---------------------------------------------------------------------------


def test_las_plantillas_no_tienen_estilos_en_linea():
    plantillas = sorted((Path(django_settings.BASE_DIR) / "templates").rglob("*.html"))
    assert plantillas  # precondición: se revisa algo

    for plantilla in plantillas:
        contenido = plantilla.read_text(encoding="utf-8").lower()
        assert 'style="' not in contenido, plantilla
        assert "<style" not in contenido, plantilla
