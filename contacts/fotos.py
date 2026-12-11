"""Fotos de contactos: almacenamiento privado y procesamiento seguro (R5).

- El archivo subido nunca se guarda tal cual: se valida por sus bytes con
  Pillow (no por extensión ni Content-Type) y se re-codifica a JPEG sin
  metadatos, con nombre aleatorio.
- Se guarda en PRIVATE_MEDIA_ROOT, fuera de static/ y sin URL pública; solo la
  sirve la vista autenticada contacts:foto.
"""

import os
import uuid
import warnings
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from PIL import Image, ImageOps

# Decodificadores que Pillow puede usar con el archivo subido: limitar la lista
# reduce la superficie de ataque (no se intenta parsear ningún otro formato).
FORMATOS_PILLOW = ["JPEG", "PNG", "WEBP"]
# MPO = JPEG multi-imagen que generan muchas cámaras y móviles; Pillow lo abre
# con el decodificador JPEG pero lo reporta como "MPO".
FORMATOS_PERMITIDOS = {"JPEG", "MPO", "PNG", "WEBP"}

CALIDAD_JPEG = 85
FONDO_TRANSPARENCIA = (255, 255, 255)

MENSAJE_TAMANO = "La foto no puede superar 2 MB."
MENSAJE_FORMATO = "Formato no permitido: usa JPEG, PNG o WebP."
MENSAJE_PIXELES = "La imagen tiene demasiados píxeles."
MENSAJE_INVALIDA = "La imagen no es válida."


class AlmacenFotosPrivado(FileSystemStorage):
    """FileSystemStorage en PRIVATE_MEDIA_ROOT y sin URL pública.

    La ubicación se lee de settings en cada uso (no se congela al importar), así
    la migración no guarda rutas de la máquina y los tests pueden redirigirla a
    un directorio temporal con override_settings.
    """

    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    @property
    def base_url(self):
        # None: Storage.url() lanza ValueError; estas fotos no tienen URL directa.
        return None


almacen_fotos = AlmacenFotosPrivado()


def _a_rgb(imagen):
    """Convierte a RGB; la transparencia se compone sobre fondo blanco."""
    tiene_alfa = imagen.mode in ("RGBA", "LA", "PA") or (
        imagen.mode == "P" and "transparency" in imagen.info
    )
    if tiene_alfa:
        rgba = imagen.convert("RGBA")
        fondo = Image.new("RGB", rgba.size, FONDO_TRANSPARENCIA)
        fondo.paste(rgba, mask=rgba.getchannel("A"))
        return fondo
    return imagen.convert("RGB")


def _abrir(archivo):
    archivo.seek(0)
    return Image.open(archivo, formats=FORMATOS_PILLOW)


def procesar_foto(archivo):
    """Valida la foto subida y devuelve un ContentFile JPEG limpio y con nombre UUID.

    Lanza ValidationError (mensaje en español) si no es aceptable.
    """
    if archivo.size > settings.FOTO_MAX_BYTES:
        raise ValidationError(MENSAJE_TAMANO, code="foto_grande")

    try:
        with warnings.catch_warnings():
            # Pillow avisa de una posible bomba de descompresión con un warning:
            # se trata como error.
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            with _abrir(archivo) as imagen:
                if imagen.format not in FORMATOS_PERMITIDOS:
                    raise ValidationError(MENSAJE_FORMATO, code="foto_formato")
                ancho, alto = imagen.size  # viene de la cabecera: aún no se decodifica
                if ancho * alto > settings.FOTO_MAX_PIXELES:
                    raise ValidationError(MENSAJE_PIXELES, code="foto_pixeles")
                imagen.verify()

            # verify() deja la imagen inutilizable: se vuelve a abrir para procesarla.
            with _abrir(archivo) as imagen:
                imagen = ImageOps.exif_transpose(imagen)
                imagen = _a_rgb(imagen)
                imagen.thumbnail((settings.FOTO_MAX_LADO, settings.FOTO_MAX_LADO))
                imagen.info = {}  # ningún metadato (EXIF, XMP, ICC…) pasa a la salida
                salida = BytesIO()
                imagen.save(salida, format="JPEG", quality=CALIDAD_JPEG)
    except ValidationError:
        raise
    except Image.UnidentifiedImageError:
        # Ninguno de los decodificadores permitidos reconoce los bytes: SVG, GIF,
        # texto renombrado, etc.
        raise ValidationError(MENSAJE_FORMATO, code="foto_formato") from None
    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise ValidationError(MENSAJE_PIXELES, code="foto_pixeles") from None
    except Exception:
        # Cualquier otro fallo de Pillow (archivo truncado o corrupto, modo raro…).
        raise ValidationError(MENSAJE_INVALIDA, code="foto_invalida") from None

    return ContentFile(salida.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
