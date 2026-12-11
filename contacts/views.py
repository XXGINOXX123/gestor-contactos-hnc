"""Vistas del CRUD de contactos.

Todas requieren sesión: LoginRequiredMiddleware protege el sitio por defecto.
Los contactos se buscan siempre con Contact.objects (solo activos), de modo que
un contacto eliminado responde 404.
"""

from django.contrib import messages
from django.db.models import Prefetch
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_safe

from .forms import (
    PREFIJO_CORREOS,
    PREFIJO_TELEFONOS,
    ContactForm,
    CorreoFormSet,
    TelefonoFormSet,
)
from .models import Contact, ContactEmail, ContactPhone
from .services import eliminar_contacto, guardar_contacto


def _contactos_con_medios():
    return Contact.objects.prefetch_related(
        Prefetch("telefonos", queryset=ContactPhone.objects.order_by("pk")),
        Prefetch("correos", queryset=ContactEmail.objects.order_by("pk")),
    )


@require_safe
def lista(request):
    contactos = _contactos_con_medios()
    return render(request, "contacts/lista.html", {"contactos": contactos})


@require_safe
def detalle(request, pk):
    contacto = get_object_or_404(
        _contactos_con_medios().select_related("created_by", "updated_by"), pk=pk
    )
    return render(request, "contacts/detalle.html", {"contacto": contacto})


def _formulario(request, contacto, titulo, mensaje_exito):
    es_post = request.method == "POST"
    datos = request.POST if es_post else None
    archivos = request.FILES if es_post else None
    form = ContactForm(datos, archivos, instance=contacto)
    telefonos = TelefonoFormSet(datos, instance=contacto, prefix=PREFIJO_TELEFONOS)
    correos = CorreoFormSet(datos, instance=contacto, prefix=PREFIJO_CORREOS)

    if datos is not None:
        # Se validan los tres (sin cortocircuito) para mostrar todos los errores.
        validos = [form.is_valid(), telefonos.is_valid(), correos.is_valid()]
        if all(validos):
            guardado = guardar_contacto(form, telefonos, correos, request.user)
            if guardado is not None:
                messages.success(request, mensaje_exito)
                return redirect("contacts:detalle", pk=guardado.pk)

    contexto = {
        "titulo": titulo,
        "form": form,
        "formsets": [("Teléfonos", telefonos), ("Correos", correos)],
        "contacto": contacto if contacto.pk else None,
    }
    return render(request, "contacts/formulario.html", contexto)


@require_http_methods(["GET", "POST"])
def crear(request):
    return _formulario(request, Contact(), "Nuevo contacto", "Contacto creado correctamente.")


@require_http_methods(["GET", "POST"])
def editar(request, pk):
    contacto = get_object_or_404(Contact.objects, pk=pk)
    # El título se calcula antes de enlazar el formulario, que modifica la instancia.
    titulo = f"Editar contacto: {contacto}"
    return _formulario(request, contacto, titulo, "Contacto actualizado correctamente.")


@require_http_methods(["GET", "POST"])
def eliminar(request, pk):
    contacto = get_object_or_404(Contact.objects, pk=pk)
    if request.method == "POST":
        eliminar_contacto(contacto, request.user)
        messages.success(request, "Contacto eliminado.")
        return redirect("contacts:lista")
    return render(request, "contacts/confirmar_eliminar.html", {"contacto": contacto})


@require_GET
def foto(request, pk):
    """Sirve la foto de un contacto activo solo a usuarios autenticados.

    La ruta del archivo sale del valor guardado en la BD (nombre UUID generado
    por el servidor), nunca de datos de la petición.
    """
    contacto = get_object_or_404(Contact, pk=pk)  # gestor por defecto: solo activos
    if not contacto.foto:
        raise Http404
    try:
        archivo = contacto.foto.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    response = FileResponse(archivo, content_type="image/jpeg")
    response["Content-Disposition"] = "inline"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
