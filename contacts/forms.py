from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.forms import BaseInlineFormSet, inlineformset_factory

from .fotos import procesar_foto
from .models import Contact, ContactEmail, ContactPhone
from .validators import (
    normalizar_email,
    normalizar_nombre,
    normalizar_telefono_pe,
    validar_dni,
)

MAX_MEDIOS = 5
APOSTROFO_CURVO = "’"


def _mensaje_constraint(model, nombre):
    """Mensaje en español declarado en el constraint del modelo (una sola fuente)."""
    for constraint in model._meta.constraints:
        if constraint.name == nombre:
            return constraint.get_violation_error_message()
    raise LookupError(nombre)


class ContactForm(forms.ModelForm):
    # FileInput (no ClearableFileInput): la foto se puede reemplazar, nunca quitar.
    # required=False para dar el mensaje propio en clean_foto.
    foto = forms.FileField(
        label="Foto",
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    class Meta:
        model = Contact
        fields = ["nombres", "apellidos", "dni", "tipo", "foto"]
        widgets = {
            "dni": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
        }

    def _limpiar_nombre(self, campo):
        valor = self.cleaned_data[campo].replace(APOSTROFO_CURVO, "'")
        return normalizar_nombre(valor)

    def clean_nombres(self):
        return self._limpiar_nombre("nombres")

    def clean_apellidos(self):
        return self._limpiar_nombre("apellidos")

    def clean_dni(self):
        dni = validar_dni(self.cleaned_data["dni"])
        # El constraint contact_dni_unico_activo depende de deleted_at, que no
        # está en el formulario: Django omite ese constraint al validar el
        # ModelForm. Se comprueba aquí con el mismo mensaje; la BD sigue siendo
        # la garantía final ante carreras (ver services.guardar_contacto).
        duplicado = Contact.objects.filter(dni=dni).exclude(pk=self.instance.pk).exists()
        if duplicado:
            raise ValidationError(
                _mensaje_constraint(Contact, "contact_dni_unico_activo"),
                code="dni_duplicado",
            )
        return dni

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        if isinstance(foto, UploadedFile):
            return procesar_foto(foto)
        if self.instance._state.adding or not self.instance.foto:
            raise ValidationError("La foto es obligatoria.", code="foto_obligatoria")
        # Edición sin archivo nuevo: se conserva la foto actual.
        return self.instance.foto


class TelefonoForm(forms.ModelForm):
    # Más holgado que el modelo (16) para admitir espacios, guiones y paréntesis;
    # el valor normalizado (E.164) siempre cabe en la columna.
    numero = forms.CharField(
        label="Número",
        max_length=30,
        widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "off"}),
    )

    class Meta:
        model = ContactPhone
        fields = ["numero"]

    def clean_numero(self):
        return normalizar_telefono_pe(self.cleaned_data["numero"])


class CorreoForm(forms.ModelForm):
    class Meta:
        model = ContactEmail
        fields = ["email"]

    def clean_email(self):
        return normalizar_email(self.cleaned_data["email"])


class BaseMediosFormSet(BaseInlineFormSet):
    """Detecta valores repetidos ya normalizados entre las filas del formset."""

    campo = None
    mensaje_repetidos = "Hay valores repetidos."

    def clean(self):
        vistos = set()
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            # Las filas vacías (y las inválidas) no tienen el valor en cleaned_data.
            valor = getattr(form, "cleaned_data", {}).get(self.campo)
            if not valor:
                continue
            if valor in vistos:
                raise ValidationError(self.mensaje_repetidos, code="repetidos")
            vistos.add(valor)
        super().clean()


class BaseTelefonosFormSet(BaseMediosFormSet):
    campo = "numero"
    mensaje_repetidos = "Hay teléfonos repetidos."
    default_error_messages = {
        "too_few_forms": "Debe registrar al menos un teléfono.",
        "too_many_forms": f"Puede registrar como máximo {MAX_MEDIOS} teléfonos.",
    }


class BaseCorreosFormSet(BaseMediosFormSet):
    campo = "email"
    mensaje_repetidos = "Hay correos repetidos."
    default_error_messages = {
        "too_few_forms": "Debe registrar al menos un correo.",
        "too_many_forms": f"Puede registrar como máximo {MAX_MEDIOS} correos.",
    }


_OPCIONES_FORMSET = {
    "extra": 2,
    "min_num": 1,
    "validate_min": True,
    "max_num": MAX_MEDIOS,
    "validate_max": True,
    "can_delete": True,
    "can_delete_extra": False,  # la casilla DELETE solo en filas ya guardadas
}

TelefonoFormSet = inlineformset_factory(
    Contact,
    ContactPhone,
    form=TelefonoForm,
    formset=BaseTelefonosFormSet,
    **_OPCIONES_FORMSET,
)

CorreoFormSet = inlineformset_factory(
    Contact,
    ContactEmail,
    form=CorreoForm,
    formset=BaseCorreosFormSet,
    **_OPCIONES_FORMSET,
)

PREFIJO_TELEFONOS = "telefonos"
PREFIJO_CORREOS = "correos"


class BusquedaForm(forms.Form):
    """Búsqueda del listado. Se envía por POST y se guarda en la sesión, de modo
    que ni el texto buscado (que puede ser un DNI) ni el tipo aparecen en la URL."""

    q = forms.CharField(
        label="Buscar",
        max_length=100,
        required=False,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "type": "search",
                "placeholder": "Nombre, DNI, teléfono o correo",
                "autocomplete": "off",
            }
        ),
    )
    tipo = forms.ChoiceField(
        label="Tipo",
        required=False,
        choices=[("", "Todos"), ("CLIENTE", "Clientes"), ("PROVEEDOR", "Proveedores")],
    )
