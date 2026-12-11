# F2b — CRUD de contactos

Objetivo: CRUD de contactos con formsets de teléfonos y correos, guardado atómico, soft-delete y reglas aplicadas en el servidor.

Archivos permitidos: contacts/forms.py, contacts/services.py, contacts/views.py, contacts/urls.py, contacts/tests/test_views.py, contacts/tests/test_services.py, templates/contacts/lista.html, detalle.html, formulario.html, confirmar_eliminar.html; config/urls.py y templates/base.html (cambios mínimos descritos abajo); BORRAR templates/home.html.

contacts/forms.py:
- ContactForm(ModelForm) con nombres, apellidos, dni, tipo. clean_nombres y clean_apellidos: reemplazar ’ (U+2019) por ' y luego normalizar_nombre. clean_dni: validar_dni. Los mensajes de los constraints del modelo (DNI duplicado activo) deben llegar al usuario en español.
- TelefonoForm(ModelForm de ContactPhone, campo numero) con clean_numero → normalizar_telefono_pe. CorreoForm(ModelForm de ContactEmail, campo email) con clean_email → normalizar_email.
- BaseMediosFormSet(BaseInlineFormSet).clean(): ignorando los formularios marcados para borrar y los vacíos, detectar valores repetidos YA normalizados (p. ej. "987654321" y "+51 987 654 321") → error "Hay teléfonos repetidos." / "Hay correos repetidos.".
- TelefonoFormSet y CorreoFormSet con inlineformset_factory: extra=2, min_num=1, validate_min=True, max_num=5, validate_max=True, can_delete=True; prefijos "telefonos" y "correos"; mensajes de mínimo/máximo en español ("Debe registrar al menos un teléfono.", etc.).

contacts/services.py:
- guardar_contacto(form, telefonos, correos, usuario) -> Contact | None: dentro de transaction.atomic(): form.save(commit=False); si es nuevo, created_by=usuario; siempre updated_by=usuario; save; asignar la instancia a ambos formsets y guardarlos. Capturar IntegrityError FUERA del bloque atomic: form.add_error(None, "No se pudo guardar: ya existe un contacto activo con este DNI o hay datos duplicados.") y devolver None (no quedan filas a medias).
- eliminar_contacto(contacto, usuario): deleted_at=timezone.now(), updated_by=usuario, save(update_fields=...).
- Sin logging de datos personales.

contacts/views.py (funciones; LoginRequiredMiddleware ya protege todo; usar get_object_or_404 con Contact.objects para que un eliminado dé 404):
- lista: contactos activos con prefetch_related de teléfonos y correos; muestra apellidos, nombres, tipo, primer teléfono y primer correo, con enlace al detalle. Sin paginación.
- detalle(pk): todos los datos, incluidos teléfonos y correos.
- crear y editar(pk): formulario + 2 formsets; si los 3 son válidos → guardar_contacto; si devuelve un contacto → messages.success y redirigir al detalle; si no, volver a pintar el formulario con los errores.
- eliminar(pk): GET → página de confirmación; POST → eliminar_contacto, messages.success y redirigir a la lista. Otros métodos → 405 (require_http_methods).
- URLs con app_name="contacts": "" lista, "nuevo/" crear, "<int:pk>/" detalle, "<int:pk>/editar/" editar, "<int:pk>/eliminar/" eliminar. NUNCA el DNI en una URL.

config/urls.py: incluir contacts.urls en "contactos/"; cambiar la ruta "" (name="home") por un RedirectView a "contacts:lista". No cambiar login/logout.
templates/base.html: añadir enlaces "Contactos" y "Nuevo contacto" (solo si está autenticado) y mostrar los messages. Sin |safe, sin JS, sin CDN.
Plantillas contacts/: {% csrf_token %} en todo POST; management_form de cada formset; casilla DELETE en cada fila existente; errores no de campo del formulario y de cada formset (non_form_errors) visibles.

Tests (pytest-django; el usuario de prueba hace login con client.force_login):
test_views.py:
 1. Anónimo GET /contactos/ → 302 al login
 2. Crear válido (1 teléfono "987654321", 1 correo "Ana@Ejemplo.com") → 302 al detalle; teléfono guardado como +51987654321, correo en minúsculas, created_by y updated_by = usuario
 3. Crear sin teléfono → 200 con error y 0 contactos; crear sin correo → igual
 4. Crear con 6 teléfonos → error de máximo
 5. Crear con "987654321" y "+51 987 654 321" → "Hay teléfonos repetidos." y 0 contactos
 6. Crear con DNI de un contacto activo → 200 con mensaje en español y sin duplicado
 7. Crear con DNI de un contacto eliminado (soft-delete) → permitido
 8. Nombre "D’Ángelo" (apóstrofo curvo) → se guarda como "D'Ángelo"
 9. Editar marcando DELETE en el único teléfono → error de mínimo y el teléfono sigue en la BD
10. Editar el nombre → cambia y updated_by = usuario que editó
11. Eliminar: GET → 200 confirmación; POST → deleted_at relleno, desaparece de la lista y su detalle → 404
12. Detalle, editar y eliminar con pk inexistente → 404
test_services.py:
13. Carrera: validar el formulario de un DNI libre; ANTES de guardar, crear directamente otro contacto activo con ese DNI; llamar a guardar_contacto → devuelve None, el formulario tiene el error, solo existe 1 contacto con ese DNI y no quedan teléfonos ni correos huérfanos.
