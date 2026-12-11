"""Búsqueda de contactos insensible a tildes y mayúsculas (F4).

El texto buscable (nombres + apellidos) se guarda ya normalizado en
Contact.busqueda, de modo que la consulta es un simple LIKE sobre una columna:
SQLite no sabe ignorar tildes por sí mismo. Todo se construye con el ORM
(sin SQL a mano) y Django escapa los comodines % y _ de los lookups.
"""

import re
import unicodedata

from django.db.models import Q

# [0-9] y no \d: \d también acepta dígitos de otras escrituras.
_SOLO_DIGITOS_RE = re.compile(r"^[0-9]+$")
# Separadores que se ignoran al buscar un DNI o un teléfono: "987 654-321", "(01)", "+51".
_SEPARADORES_NUMERO_RE = re.compile(r"[\s\-()+]")

# Filtro por tipo: "Clientes" incluye a quien es ambas cosas, y lo mismo "Proveedores".
TIPOS_FILTRO = {
    "CLIENTE": ("CLIENTE", "AMBOS"),
    "PROVEEDOR": ("PROVEEDOR", "AMBOS"),
}


def normalizar_busqueda(texto):
    """Minúsculas, sin tildes ni diacríticos y con los espacios colapsados.

    "  José   NÚÑEZ " → "jose nunez". NFKD separa cada letra de su marca
    diacrítica (categoría Mn), que luego se descarta; la ñ pasa a n.
    """
    descompuesto = unicodedata.normalize("NFKD", "" if texto is None else str(texto))
    sin_marcas = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return " ".join(sin_marcas.lower().split())


def _solo_digitos(q):
    """Los dígitos de q si q es un número (DNI o teléfono con separadores); si no, None."""
    digitos = _SEPARADORES_NUMERO_RE.sub("", q)
    return digitos if _SOLO_DIGITOS_RE.fullmatch(digitos) else None


def buscar_contactos(queryset, q, tipo):
    """Filtra queryset por el texto q y por tipo; devuelve un queryset ordenado.

    - q vacío (tras normalizar): no filtra por texto.
    - q numérico: prefijo de DNI o parte de un teléfono.
    - q con "@": parte de un correo.
    - Otro texto: cada palabra debe aparecer en nombres + apellidos, o la q
      completa en un correo.
    """
    q_normalizada = normalizar_busqueda(q)
    if q_normalizada:
        digitos = _solo_digitos(q_normalizada)
        # Los correos se guardan en minúsculas; se compara con la q tal cual
        # la escribió el usuario (sin quitar tildes), solo en minúsculas.
        q_correo = " ".join(str(q).split()).lower()
        if digitos:
            filtro = Q(dni__startswith=digitos) | Q(telefonos__numero__contains=digitos)
        elif "@" in q_correo:
            filtro = Q(correos__email__contains=q_correo)
        else:
            por_nombre = Q()
            for palabra in q_normalizada.split():
                por_nombre &= Q(busqueda__contains=palabra)
            filtro = por_nombre | Q(correos__email__contains=q_correo)
        queryset = queryset.filter(filtro)

    tipos = TIPOS_FILTRO.get(tipo)
    if tipos:
        queryset = queryset.filter(tipo__in=tipos)

    # distinct(): los joins con teléfonos y correos pueden repetir un contacto.
    return queryset.distinct().order_by("apellidos", "nombres", "pk")
