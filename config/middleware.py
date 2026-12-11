"""Middlewares de seguridad propios (F5)."""

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest

# Django 5.2 no trae CSP nativa (llega en Django 6.0), por eso se añade aquí.
# Sin 'unsafe-inline': las plantillas no tienen <script>, <style> ni style="".
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

MENSAJE_DEMASIADO_GRANDE = "La petición es demasiado grande."
MENSAJE_LONGITUD_INVALIDA = "La cabecera Content-Length no es válida."
_TEXTO_PLANO = "text/plain; charset=utf-8"


class LimiteTamanoPeticionMiddleware:
    """Rechaza con 413 la petición que declara un cuerpo mayor que MAX_REQUEST_BYTES.

    Solo mira la cabecera CONTENT_LENGTH: nunca lee el cuerpo. Por eso debe ir
    antes de SessionMiddleware y CsrfViewMiddleware, que pueden leer request.POST.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        valor = request.META.get("CONTENT_LENGTH")
        if valor:  # ausente o "" = sin cuerpo declarado
            try:
                longitud = int(valor)
            except ValueError:
                return HttpResponseBadRequest(MENSAJE_LONGITUD_INVALIDA, content_type=_TEXTO_PLANO)
            if longitud < 0:
                return HttpResponseBadRequest(MENSAJE_LONGITUD_INVALIDA, content_type=_TEXTO_PLANO)
            if longitud > settings.MAX_REQUEST_BYTES:
                return HttpResponse(MENSAJE_DEMASIADO_GRANDE, status=413, content_type=_TEXTO_PLANO)
        return self.get_response(request)


class CabecerasSeguridadMiddleware:
    """Añade Content-Security-Policy a todas las respuestas, sin pisar una ya puesta."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        return response
