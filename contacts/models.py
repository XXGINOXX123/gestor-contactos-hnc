from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from .busqueda import normalizar_busqueda
from .fotos import almacen_fotos


class ContactosActivosManager(models.Manager):
    """Devuelve solo contactos no eliminados (soft-delete)."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class TipoContacto(models.TextChoices):
    CLIENTE = "CLIENTE", "Cliente"
    PROVEEDOR = "PROVEEDOR", "Proveedor"
    AMBOS = "AMBOS", "Ambos"


class Contact(models.Model):
    nombres = models.CharField("nombres", max_length=100)
    apellidos = models.CharField("apellidos", max_length=100)
    dni = models.CharField("DNI", max_length=8)
    tipo = models.CharField("tipo", max_length=10, choices=TipoContacto.choices, default=TipoContacto.CLIENTE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="contactos_creados",
        verbose_name="creado por",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="contactos_actualizados",
        verbose_name="actualizado por",
    )
    created_at = models.DateTimeField("creado el", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado el", auto_now=True)
    deleted_at = models.DateTimeField("eliminado el", null=True, blank=True)
    foto = models.FileField("foto", max_length=100, storage=almacen_fotos)
    # "nombres apellidos" sin tildes y en minúsculas (F4). Lo calcula save():
    # no se edita a mano ni aparece en formularios.
    busqueda = models.CharField(max_length=210, blank=True, editable=False)

    objects = ContactosActivosManager()
    todos = models.Manager()

    class Meta:
        verbose_name = "contacto"
        verbose_name_plural = "contactos"
        ordering = ["apellidos", "nombres"]
        constraints = [
            models.CheckConstraint(
                condition=Q(dni__regex=r"^[0-9]{8}$"),
                name="contact_dni_8_digitos",
                violation_error_message="El DNI debe tener exactamente 8 dígitos.",
            ),
            models.UniqueConstraint(
                fields=["dni"],
                condition=Q(deleted_at__isnull=True),
                name="contact_dni_unico_activo",
                violation_error_message="Ya existe un contacto activo con este DNI.",
            ),
            models.CheckConstraint(
                condition=Q(tipo__in=TipoContacto.values),
                name="contact_tipo_valido",
                violation_error_message="El tipo de contacto no es válido.",
            ),
            models.CheckConstraint(
                condition=~Q(nombres="") & ~Q(apellidos=""),
                name="contact_nombres_no_vacios",
                violation_error_message="Los nombres y los apellidos son obligatorios.",
            ),
            models.CheckConstraint(
                condition=~Q(foto=""),
                name="contact_foto_obligatoria",
                violation_error_message="La foto es obligatoria.",
            ),
        ]

    def __str__(self):
        return f"{self.apellidos}, {self.nombres}"

    def save(self, *args, **kwargs):
        self.busqueda = normalizar_busqueda(f"{self.nombres} {self.apellidos}")
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and {"nombres", "apellidos"} & set(update_fields):
            kwargs["update_fields"] = {*update_fields, "busqueda"}
        super().save(*args, **kwargs)


class ContactPhone(models.Model):
    contact = models.ForeignKey(
        Contact, on_delete=models.CASCADE, related_name="telefonos", verbose_name="contacto"
    )
    numero = models.CharField("número", max_length=16)

    class Meta:
        verbose_name = "teléfono"
        verbose_name_plural = "teléfonos"
        constraints = [
            models.UniqueConstraint(
                fields=["contact", "numero"],
                name="phone_unico_por_contacto",
                violation_error_message="Este teléfono ya está registrado en el contacto.",
            ),
            models.CheckConstraint(
                condition=Q(numero__regex=r"^\+51[0-9]{8,9}$"),
                name="phone_formato_e164_pe",
                violation_error_message="El teléfono debe estar en formato +51 seguido de 8 o 9 dígitos.",
            ),
        ]

    def __str__(self):
        return self.numero


class ContactEmail(models.Model):
    contact = models.ForeignKey(
        Contact, on_delete=models.CASCADE, related_name="correos", verbose_name="contacto"
    )
    email = models.EmailField("correo", max_length=254)

    class Meta:
        verbose_name = "correo"
        verbose_name_plural = "correos"
        constraints = [
            models.UniqueConstraint(
                fields=["contact", "email"],
                name="email_unico_por_contacto",
                violation_error_message="Este correo ya está registrado en el contacto.",
            ),
            models.CheckConstraint(
                condition=Q(email=Lower("email")) & ~Q(email=""),
                name="email_minusculas",
                violation_error_message="El correo debe guardarse en minúsculas y no puede estar vacío.",
            ),
        ]

    def __str__(self):
        return self.email
