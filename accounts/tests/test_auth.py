import pytest
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.db import connection

USERNAME = "ana"
PASSWORD = "Clave-De-Prueba-2026"


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(username=USERNAME, password=PASSWORD)


def login(client, username=USERNAME, password=PASSWORD):
    return client.post("/login/", {"username": username, "password": password})


@pytest.mark.django_db
def test_anonimo_en_home_redirige_a_login(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response.url == "/login/?next=/"


@pytest.mark.django_db
def test_login_sin_sesion_responde_200(client):
    response = client.get("/login/")

    assert response.status_code == 200
    assert b"csrfmiddlewaretoken" in response.content


@pytest.mark.django_db
def test_login_correcto_redirige_a_home_y_crea_sesion_en_bd(client, user):
    response = login(client)

    assert response.status_code == 302
    assert response.url == "/"
    assert Session.objects.count() == 1
    assert int(client.session[SESSION_KEY]) == user.pk


@pytest.mark.django_db
def test_login_fallido_mismo_mensaje_para_clave_erronea_y_usuario_inexistente(client, user):
    clave_erronea = login(client, password="Clave-Equivocada-2026")
    usuario_inexistente = login(client, username="no-existe", password=PASSWORD)

    for response in (clave_erronea, usuario_inexistente):
        assert response.status_code == 200
        assert response.context["user"].is_anonymous
        assert SESSION_KEY not in client.session

    errores_clave = clave_erronea.context["form"].non_field_errors()
    errores_usuario = usuario_inexistente.context["form"].non_field_errors()
    assert len(errores_clave) == 1
    assert list(errores_clave) == list(errores_usuario)


@pytest.mark.django_db
def test_login_rota_la_clave_de_sesion(client, user, settings):
    sesion_anonima = client.session
    sesion_anonima["marca"] = "anonima"
    sesion_anonima.save()
    clave_anterior = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert Session.objects.filter(session_key=clave_anterior).exists()

    login(client)

    clave_nueva = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert clave_nueva != clave_anterior
    assert not Session.objects.filter(session_key=clave_anterior).exists()


@pytest.mark.django_db
def test_cookie_de_sesion_persistente_httponly_y_lax(client, user, settings):
    response = login(client)

    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["max-age"] == settings.SESSION_COOKIE_AGE
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"


@pytest.mark.django_db
def test_cookie_de_sesion_respeta_session_cookie_age(client, user, settings):
    settings.SESSION_COOKIE_AGE = 3600

    response = login(client)

    assert response.cookies[settings.SESSION_COOKIE_NAME]["max-age"] == 3600


@pytest.mark.django_db
def test_logout_solo_por_post_y_borra_la_sesion(client, user):
    login(client)
    assert Session.objects.count() == 1

    assert client.get("/logout/").status_code == 405
    assert Session.objects.count() == 1

    response = client.post("/logout/")
    assert response.status_code == 302
    assert response.url == "/login/"
    assert Session.objects.count() == 0

    response = client.get("/")
    assert response.status_code == 302
    assert response.url == "/login/?next=/"


@pytest.mark.django_db
def test_contrasena_se_guarda_con_argon2(user):
    assert user.password.startswith("argon2")


@pytest.mark.django_db
def test_sqlite_tiene_claves_foraneas_activas():
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA foreign_keys")
        assert cursor.fetchone()[0] == 1
