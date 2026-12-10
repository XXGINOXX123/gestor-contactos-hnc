"""Crea o actualiza el usuario demo a partir de DEMO_USERNAME y DEMO_PASSWORD.

Idempotente: ejecutarlo varias veces deja un único usuario con la contraseña
vigente. Nunca imprime la contraseña.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Crea o actualiza el usuario demo definido por DEMO_USERNAME y DEMO_PASSWORD."

    def handle(self, *args, **options):
        username = (settings.DEMO_USERNAME or "").strip()
        password = settings.DEMO_PASSWORD or ""

        if not username:
            raise CommandError("DEMO_USERNAME está vacío: defínelo en .env.")
        if not password:
            raise CommandError(
                "DEMO_PASSWORD está vacía: define una contraseña en .env antes de ejecutar seed_demo."
            )

        User = get_user_model()
        user = User.objects.filter(username=username).first() or User(username=username)
        created = user.pk is None

        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            motivos = " ".join(exc.messages)
            raise CommandError(f"DEMO_PASSWORD no cumple la política de contraseñas: {motivos}") from None

        with transaction.atomic():
            user.set_password(password)
            user.is_staff = False
            user.is_superuser = False
            user.save()

        estado = "creado" if created else "actualizado"
        self.stdout.write(self.style.SUCCESS(f"Usuario demo {estado}: {username}"))
