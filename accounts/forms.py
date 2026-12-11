"""Formulario de login con bloqueo por fuerza bruta (E3)."""

import hashlib
import logging

from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError

logger = logging.getLogger("seguridad")

MENSAJE_BLOQUEO = "Demasiados intentos fallidos. Inténtalo de nuevo en unos minutos."


def clave_intentos(username, ip):
    """Clave de cache de los fallos de un usuario desde una IP.

    Se guarda un hash: ni el usuario ni la IP quedan en claro en la cache.
    """
    base = f"{(username or '').strip().lower()}|{ip or ''}"
    return "login:" + hashlib.sha256(base.encode("utf-8")).hexdigest()


class LoginForm(AuthenticationForm):
    """AuthenticationForm + bloqueo tras LOGIN_MAX_ATTEMPTS fallos por usuario e IP.

    - Bloqueado: se rechaza ANTES de autenticar, aunque la contraseña sea correcta.
    - Las credenciales incorrectas conservan el mensaje genérico de Django (no
      revela si el usuario existe).
    - La IP es REMOTE_ADDR; nunca X-Forwarded-For, que el cliente puede falsificar.
    """

    def _clave(self):
        ip = self.request.META.get("REMOTE_ADDR", "") if self.request else ""
        return clave_intentos(self.cleaned_data.get("username"), ip)

    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if not username or not password:
            # Faltan datos: no hay intento de autenticación; los errores de
            # campo ya los pone el formulario. No cuenta ni reinicia el contador.
            return super().clean()

        clave = self._clave()
        if cache.get(clave, 0) >= settings.LOGIN_MAX_ATTEMPTS:
            logger.warning("Login bloqueado por demasiados intentos")
            raise ValidationError(MENSAJE_BLOQUEO, code="bloqueado")

        try:
            cleaned_data = super().clean()
        except ValidationError:
            self._registrar_fallo(clave)
            raise
        cache.delete(clave)
        return cleaned_data

    @staticmethod
    def _registrar_fallo(clave):
        """Suma un fallo; la ventana de bloqueo se renueva con cada fallo."""
        timeout = settings.LOGIN_LOCKOUT_MINUTES * 60
        if cache.add(clave, 1, timeout):
            return
        try:
            cache.incr(clave)
        except ValueError:  # expiró entre add() e incr()
            cache.add(clave, 1, timeout)
        cache.touch(clave, timeout)
