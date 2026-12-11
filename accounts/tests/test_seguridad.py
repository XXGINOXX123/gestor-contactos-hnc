"""F5: cabeceras de seguridad, bloqueo de login por fuerza bruta y límite de tamaño."""

import logging
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import SESSION_KEY
from django.core.cache import cache
from django.http import HttpResponse
from django.test import RequestFactory

from accounts.forms import MENSAJE_BLOQUEO, clave_intentos
from config.middleware import CabecerasSeguridadMiddleware

USERNAME = "ana"
PASSWORD = "Clave-De-Prueba-2026"
IP = "127.0.0.1"  # REMOTE_ADDR por defecto del cliente de pruebas


@pytest.fixture(autouse=True)
def cache_limpia():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(username=USERNAME, password=PASSWORD)


@pytest.fixture
def log_seguridad(caplog):
    """El logger "seguridad" no propaga (LOGGING): se engancha caplog directamente."""
    logger = logging.getLogger("seguridad")
    logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger="seguridad")
    yield caplog
    logger.removeHandler(caplog.handler)


def login(client, username=USERNAME, password=PASSWORD, **extra):
    return client.post("/login/", {"username": username, "password": password}, **extra)


def fallar(client, veces, username=USERNAME, **extra):
    for _ in range(veces):
        response = login(client, username=username, password="Clave-Equivocada-2026", **extra)
        assert response.status_code == 200


def errores(response):
    return list(response.context["form"].non_field_errors())


# 1 ----------------------------------------------------------------------------


def comprobar_cabeceras(response):
    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "same-origin"
    assert response["Cross-Origin-Opener-Policy"] == "same-origin"


@pytest.mark.django_db
def test_cabeceras_en_la_pagina_de_login(client):
    response = client.get("/login/")

    assert response.status_code == 200
    comprobar_cabeceras(response)


@pytest.mark.django_db
def test_cabeceras_en_una_pagina_autenticada(client, user):
    client.force_login(user)

    response = client.get("/contactos/")

    assert response.status_code == 200
    comprobar_cabeceras(response)


def test_csp_ya_puesta_no_se_sobrescribe():
    propia = "default-src 'none'"

    def vista(request):
        response = HttpResponse("ok")
        response["Content-Security-Policy"] = propia
        return response

    response = CabecerasSeguridadMiddleware(vista)(RequestFactory().get("/"))

    assert response["Content-Security-Policy"] == propia


# 2 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_sexto_intento_bloqueado_aun_con_la_contrasena_correcta(client, user, settings):
    assert settings.LOGIN_MAX_ATTEMPTS == 5
    fallar(client, 5)

    response = login(client)  # contraseña correcta

    assert response.status_code == 200
    assert errores(response) == [MENSAJE_BLOQUEO]
    assert response.context["user"].is_anonymous
    assert SESSION_KEY not in client.session


@pytest.mark.django_db
def test_cuatro_fallos_aun_no_bloquean(client, user):
    fallar(client, 4)

    assert login(client).status_code == 302


@pytest.mark.django_db
def test_el_usuario_se_normaliza_en_la_clave(client, user):
    fallar(client, 5, username="  ANA ")

    response = login(client)

    assert errores(response) == [MENSAJE_BLOQUEO]


@pytest.mark.django_db
def test_peticion_sin_contrasena_no_cuenta_ni_reinicia(client, user):
    fallar(client, 5)

    login(client, password="")

    assert cache.get(clave_intentos(USERNAME, IP)) == 5
    assert errores(login(client)) == [MENSAJE_BLOQUEO]


@pytest.mark.django_db
def test_el_bloqueo_caduca_con_la_cache(client, user):
    fallar(client, 5)
    cache.delete(clave_intentos(USERNAME, IP))  # simula que pasaron LOGIN_LOCKOUT_MINUTES

    assert login(client).status_code == 302


# 3 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_el_bloqueo_es_por_usuario_e_ip(client, user):
    fallar(client, 5)

    desde_otra_ip = login(client, REMOTE_ADDR="10.0.0.2")

    assert desde_otra_ip.status_code == 302
    assert int(client.session[SESSION_KEY]) == user.pk


@pytest.mark.django_db
def test_x_forwarded_for_no_permite_saltarse_el_bloqueo(client, user):
    fallar(client, 5)

    response = login(client, HTTP_X_FORWARDED_FOR="10.0.0.3")

    assert errores(response) == [MENSAJE_BLOQUEO]


@pytest.mark.django_db
def test_otro_usuario_desde_la_misma_ip_no_esta_bloqueado(client, user, django_user_model):
    django_user_model.objects.create_user(username="luis", password=PASSWORD)
    fallar(client, 5)

    assert login(client, username="luis").status_code == 302


# 4 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_login_correcto_reinicia_el_contador(client, user):
    fallar(client, 4)
    assert login(client).status_code == 302
    assert cache.get(clave_intentos(USERNAME, IP)) is None
    client.logout()

    fallar(client, 4)  # 4 + 4 bloquearía si el contador no se hubiera reiniciado

    assert login(client).status_code == 302


# 5 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_usuario_inexistente_y_contrasena_erronea_dan_el_mismo_mensaje(client, user):
    clave_erronea = login(client, password="Clave-Equivocada-2026")
    inexistente = login(client, username="no-existe", password=PASSWORD)

    assert errores(clave_erronea) == errores(inexistente)
    assert len(errores(clave_erronea)) == 1
    assert errores(clave_erronea) != [MENSAJE_BLOQUEO]


# 6 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_el_bloqueo_se_registra_sin_usuario_ni_ip(client, user, log_seguridad):
    fallar(client, 5)
    assert log_seguridad.records == []  # los fallos normales no se registran

    login(client)

    registros = [r for r in log_seguridad.records if r.name == "seguridad"]
    assert len(registros) == 1
    assert registros[0].levelno == logging.WARNING
    mensaje = registros[0].getMessage()
    assert mensaje == "Login bloqueado por demasiados intentos"
    assert USERNAME not in mensaje.lower()
    assert IP not in mensaje


def test_el_formato_de_log_no_incluye_datos_de_la_peticion(settings):
    formato = settings.LOGGING["formatters"]["simple"]["format"]

    assert formato == "{asctime} {levelname} {message}"


# 7 ----------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("autenticado", [False, True])
@pytest.mark.parametrize("ruta", ["/login/", "/contactos/nuevo/"])
def test_peticion_demasiado_grande_responde_413(client, user, settings, autenticado, ruta):
    if autenticado:
        client.force_login(user)

    response = client.post(
        ruta,
        data="x",
        content_type="text/plain",
        CONTENT_LENGTH=str(settings.MAX_REQUEST_BYTES + 1),
    )

    assert response.status_code == 413
    assert response.content.decode() == "La petición es demasiado grande."
    assert "Content-Security-Policy" in response


@pytest.mark.django_db
def test_peticion_en_el_limite_no_se_rechaza(client, settings):
    response = client.post(
        "/login/",
        data="x",
        content_type="text/plain",
        CONTENT_LENGTH=str(settings.MAX_REQUEST_BYTES),
    )

    assert response.status_code != 413


@pytest.mark.django_db
@pytest.mark.parametrize("valor", ["abc", "-1", "1e9"])
def test_content_length_invalido_responde_400(client, valor):
    response = client.post("/login/", data="x", content_type="text/plain", CONTENT_LENGTH=valor)

    assert response.status_code == 400


def test_max_request_bytes_es_3_mb(settings):
    assert settings.MAX_REQUEST_BYTES == 3 * 1024 * 1024


# 8 ----------------------------------------------------------------------------


def test_las_plantillas_son_compatibles_con_la_csp():
    plantillas = sorted((Path(django_settings.BASE_DIR) / "templates").rglob("*.html"))
    assert plantillas

    for plantilla in plantillas:
        contenido = plantilla.read_text(encoding="utf-8").lower()
        assert "<script" not in contenido, plantilla
        assert "style=" not in contenido, plantilla
