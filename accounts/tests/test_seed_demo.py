from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

DEMO_USERNAME = "demo-test"
DEMO_PASSWORD = "Clave-Demo-Segura-2026"


@pytest.fixture
def demo_settings(settings):
    settings.DEMO_USERNAME = DEMO_USERNAME
    settings.DEMO_PASSWORD = DEMO_PASSWORD
    return settings


def run_seed():
    out = StringIO()
    call_command("seed_demo", stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_seed_demo_crea_el_usuario(demo_settings):
    salida = run_seed()

    user = get_user_model().objects.get(username=DEMO_USERNAME)
    assert user.check_password(DEMO_PASSWORD)
    assert user.password.startswith("argon2")
    assert not user.is_staff
    assert not user.is_superuser
    assert "creado" in salida
    assert DEMO_USERNAME in salida
    assert DEMO_PASSWORD not in salida


@pytest.mark.django_db
def test_seed_demo_es_idempotente(demo_settings):
    run_seed()
    salida = run_seed()

    assert get_user_model().objects.filter(username=DEMO_USERNAME).count() == 1
    assert get_user_model().objects.count() == 1
    assert "actualizado" in salida
    assert DEMO_PASSWORD not in salida


@pytest.mark.django_db
def test_seed_demo_falla_con_contrasena_vacia(demo_settings):
    demo_settings.DEMO_PASSWORD = ""

    with pytest.raises(CommandError, match="DEMO_PASSWORD"):
        run_seed()

    assert not get_user_model().objects.exists()


@pytest.mark.django_db
def test_seed_demo_falla_con_contrasena_debil(demo_settings):
    demo_settings.DEMO_PASSWORD = "12345678"

    with pytest.raises(CommandError) as excinfo:
        run_seed()

    assert "12345678" not in str(excinfo.value)
    assert not get_user_model().objects.exists()
