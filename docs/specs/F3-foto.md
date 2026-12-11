# F3 — Foto del contacto

Objetivo: foto obligatoria al crear (R5), procesada de forma segura, guardada fuera de rutas públicas y servida solo a usuarios autenticados.

Archivos permitidos: contacts/fotos.py (nuevo), contacts/models.py (solo el campo foto y su constraint), contacts/migrations/0002_*.py (nueva), contacts/forms.py, contacts/services.py, contacts/views.py, contacts/urls.py, templates/contacts/*.html, config/settings.py (solo los ajustes de abajo), contacts/tests/test_fotos.py (nuevo); contacts/tests/test_views.py y test_services.py SOLO para añadir una foto válida a los datos de prueba existentes.

Ampliación aprobada por Gino durante F3: contacts/tests/test_models.py, SOLO para que el fixture crear_contacto pase una foto no vacía (sin cambiar ninguna aserción), porque el nuevo CHECK haría que sus tests fallaran o pasaran por el motivo equivocado.

config/settings.py: PRIVATE_MEDIA_ROOT = BASE_DIR / env("PRIVATE_MEDIA_ROOT", default="private_media"); FOTO_MAX_BYTES = 2 * 1024 * 1024; FOTO_MAX_LADO = 1024; FOTO_MAX_PIXELES = 20_000_000. NO definir MEDIA_URL ni servir medios por URL estática.

contacts/models.py: campo foto = FileField(max_length=100) con un FileSystemStorage privado en PRIVATE_MEDIA_ROOT (sin base_url). CheckConstraint(condition=~Q(foto=""), name="contact_foto_obligatoria", violation_error_message="La foto es obligatoria."). Migración 0002: si makemigrations pide un valor por defecto interactivo, escríbela a mano con AddField(default="", preserve_default=False) + AddConstraint, y verifica luego con makemigrations --check que no hay cambios pendientes.

contacts/fotos.py, procesar_foto(archivo) -> ContentFile:
- tamaño > FOTO_MAX_BYTES → ValidationError "La foto no puede superar 2 MB."
- abrir con Pillow (nunca confiar en la extensión ni en el Content-Type); formato real en {JPEG, PNG, WEBP}, si no → "Formato no permitido: usa JPEG, PNG o WebP." (rechaza SVG, GIF, texto renombrado, etc.)
- protección antibomba: si ancho*alto > FOTO_MAX_PIXELES → error; tratar DecompressionBombWarning como error.
- verify() y volver a abrir; ImageOps.exif_transpose; convertir a RGB (fondo blanco si hay transparencia); thumbnail a FOTO_MAX_LADO; guardar como JPEG quality=85 SIN exif.
- nombre: uuid4().hex + ".jpg". Cualquier excepción de Pillow → ValidationError genérico "La imagen no es válida.".

contacts/forms.py: ContactForm incluye foto como forms.FileField con widget FileInput (NUNCA ClearableFileInput: no se puede quitar la foto) y accept="image/jpeg,image/png,image/webp". clean_foto: si llega un archivo → procesar_foto; si es alta y no llega → "La foto es obligatoria."; si es edición y no llega → conservar la actual.

contacts/services.py: guardar el nombre de la foto anterior; si se reemplaza, borrarla del disco SOLO en transaction.on_commit; si hay IntegrityError, borrar del disco la foto nueva ya escrita (no dejar huérfanos).

contacts/views.py + urls: vista foto(pk) en "<int:pk>/foto/" (name "foto"), solo GET: get_object_or_404(Contact, pk=pk) (un eliminado → 404); FileResponse con content_type "image/jpeg", X-Content-Type-Options: nosniff, Cache-Control: private, no-store, Content-Disposition inline. Nunca construir la ruta del archivo a partir de datos del usuario.

Plantillas: formulario con enctype="multipart/form-data"; detalle muestra <img src="{% url 'contacts:foto' contacto.pk %}" alt="Foto del contacto">; en edición mostrar la foto actual.

Tests (sin escribir en el private_media real: usa tmp_path, por ejemplo con monkeypatch del storage; imágenes generadas con Pillow en memoria):
test_fotos.py:
 1. Crear con JPEG válido → archivo .jpg con nombre de 32 hex en el directorio privado
 2. Crear sin foto → "La foto es obligatoria." y 0 contactos
 3. Archivo > 2 MB → error
 4. Texto renombrado a .jpg → error; SVG → error; GIF → error
 5. JPEG con EXIF y GPS → la foto guardada no tiene EXIF
 6. PNG con transparencia → guardada como JPEG en modo RGB
 7. Imagen 3000x2000 → guardada con lado mayor ≤ 1024
 8. Bomba: con FOTO_MAX_PIXELES bajo (override_settings) → error
 9. Editar sin foto nueva → conserva la misma; reemplazar → nueva guardada y la antigua borrada del disco (usar django_capture_on_commit_callbacks(execute=True))
10. Vista foto: anónimo → 302 al login; autenticado → 200, image/jpeg y nosniff; contacto eliminado → 404; pk inexistente → 404
11. El HTML del formulario no contiene casilla para quitar la foto (no aparece "foto-clear")
12. BD: Contact.objects.create sin foto → IntegrityError
Actualizar test_views.py y test_services.py para que sus altas incluyan una foto válida; no cambiar lo que verifican.
