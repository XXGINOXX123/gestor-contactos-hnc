"""Operaciones de escritura sobre contactos.

Sin logging: estas funciones manejan datos personales (DNI, teléfonos, correos).
"""

from functools import partial

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from .fotos import almacen_fotos
from .models import Contact

MENSAJE_ERROR_INTEGRIDAD = (
    "No se pudo guardar: ya existe un contacto activo con este DNI o hay datos duplicados."
)


def guardar_contacto(form, telefonos, correos, usuario):
    """Guarda el contacto y sus formsets en una sola transacción.

    Recibe el formulario y los formsets ya validados. Devuelve el contacto
    guardado, o None si la BD rechazó la escritura (p. ej. otro usuario guardó
    el mismo DNI entre la validación y el guardado); en ese caso el error queda
    en el formulario y no persiste ninguna fila ni ningún archivo nuevo.

    Fotos: la nueva se escribe en disco al guardar el contacto; la anterior solo
    se borra cuando la transacción confirma (on_commit), de modo que un rollback
    nunca deja al contacto apuntando a un archivo inexistente.
    """
    contacto = form.instance
    es_nuevo = contacto._state.adding
    foto_nueva = isinstance(form.cleaned_data.get("foto"), ContentFile)
    foto_anterior = ""
    try:
        with transaction.atomic():
            if not es_nuevo:
                # Se lee de la BD dentro de la transacción: es el valor vigente
                # aunque otro usuario haya cambiado la foto mientras tanto.
                foto_anterior = (
                    Contact.todos.filter(pk=contacto.pk).values_list("foto", flat=True).get()
                )
            contacto = form.save(commit=False)
            if es_nuevo:
                contacto.created_by = usuario
            contacto.updated_by = usuario
            contacto.save()  # aquí FileField escribe en disco la foto nueva
            for formset in (telefonos, correos):
                formset.instance = contacto
                formset.save()
            if foto_nueva and foto_anterior and foto_anterior != contacto.foto.name:
                transaction.on_commit(partial(almacen_fotos.delete, foto_anterior), robust=True)
    except IntegrityError:
        if foto_nueva:
            nombre_escrito = contacto.foto.name
            if nombre_escrito and nombre_escrito != foto_anterior:
                almacen_fotos.delete(nombre_escrito)
        if es_nuevo:
            # El rollback deshizo el INSERT, pero el objeto en memoria conserva
            # la pk asignada: se devuelve a su estado "no guardado".
            form.instance.pk = None
            form.instance._state.adding = True
        form.add_error(None, MENSAJE_ERROR_INTEGRIDAD)
        return None
    return contacto


def eliminar_contacto(contacto, usuario):
    """Soft-delete: marca deleted_at; las filas (y la foto) permanecen."""
    contacto.deleted_at = timezone.now()
    contacto.updated_by = usuario
    contacto.save(update_fields=["deleted_at", "updated_by", "updated_at"])
