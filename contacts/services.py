"""Operaciones de escritura sobre contactos.

Sin logging: estas funciones manejan datos personales (DNI, teléfonos, correos).
"""

from django.db import IntegrityError, transaction
from django.utils import timezone

MENSAJE_ERROR_INTEGRIDAD = (
    "No se pudo guardar: ya existe un contacto activo con este DNI o hay datos duplicados."
)


def guardar_contacto(form, telefonos, correos, usuario):
    """Guarda el contacto y sus formsets en una sola transacción.

    Recibe el formulario y los formsets ya validados. Devuelve el contacto
    guardado, o None si la BD rechazó la escritura (p. ej. otro usuario guardó
    el mismo DNI entre la validación y el guardado); en ese caso el error queda
    en el formulario y no persiste ninguna fila.
    """
    es_nuevo = form.instance._state.adding
    try:
        with transaction.atomic():
            contacto = form.save(commit=False)
            if es_nuevo:
                contacto.created_by = usuario
            contacto.updated_by = usuario
            contacto.save()
            for formset in (telefonos, correos):
                formset.instance = contacto
                formset.save()
    except IntegrityError:
        if es_nuevo:
            # El rollback deshizo el INSERT, pero el objeto en memoria conserva
            # la pk asignada: se devuelve a su estado "no guardado".
            form.instance.pk = None
            form.instance._state.adding = True
        form.add_error(None, MENSAJE_ERROR_INTEGRIDAD)
        return None
    return contacto


def eliminar_contacto(contacto, usuario):
    """Soft-delete: marca deleted_at; las filas permanecen en la BD."""
    contacto.deleted_at = timezone.now()
    contacto.updated_by = usuario
    contacto.save(update_fields=["deleted_at", "updated_by", "updated_at"])
