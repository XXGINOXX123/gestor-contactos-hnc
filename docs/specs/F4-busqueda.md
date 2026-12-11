# F4 — Búsqueda, filtro y paginación

Objetivo: búsqueda normalizada (tildes y mayúsculas), filtro por tipo, paginación ordenada e interfaz limpia, sin exponer el DNI en URLs.

Archivos permitidos: contacts/busqueda.py (nuevo), contacts/models.py (solo el campo busqueda y save()), contacts/migrations/0003_*.py (nueva), contacts/forms.py (solo BusquedaForm), contacts/views.py (solo la vista lista), templates/contacts/*.html y templates/base.html y templates/registration/login.html (solo clases CSS y estructura de la lista), static/css/app.css, contacts/tests/test_busqueda.py (nuevo).

contacts/busqueda.py:
- normalizar_busqueda(texto): NFKD, quitar marcas diacríticas (categoría Mn), minúsculas, colapsar espacios, strip. "José Núñez" → "jose nunez".
- buscar_contactos(queryset, q, tipo):
  * q se normaliza; si queda vacío, no filtra por texto.
  * Si q solo tiene dígitos (ignorando espacios, guiones, paréntesis y +): Q(dni__startswith=digitos) | Q(telefonos__numero__contains=digitos).
  * Si q contiene "@": correos__email__contains con q en minúsculas.
  * Si no: CADA palabra debe estar en busqueda (filtros encadenados con busqueda__contains), O la q completa en correos__email__contains.
  * tipo: "" = todos; "CLIENTE" → tipo in (CLIENTE, AMBOS); "PROVEEDOR" → tipo in (PROVEEDOR, AMBOS).
  * .distinct() por los joins; orden final apellidos, nombres, pk.

contacts/models.py: campo busqueda = CharField(max_length=210, blank=True, editable=False). save(): self.busqueda = normalizar_busqueda(f"{nombres} {apellidos}") antes de guardar; si viene update_fields y contiene nombres o apellidos, añadir busqueda a update_fields.
Migración 0003: AddField + RunPython que rellene busqueda en TODOS los contactos existentes (usando Contact.todos o apps.get_model con el manager base; reverse = noop). Comprobar después con makemigrations --check.

contacts/forms.py: BusquedaForm con q (CharField, max_length=100, required=False, strip=True) y tipo (ChoiceField: "", CLIENTE, PROVEEDOR; required=False).

contacts/views.py, vista lista (GET y POST):
- POST con BusquedaForm válido → guardar q y tipo en request.session["busqueda_contactos"] y redirigir a la lista (sin parámetros). POST con "limpiar" → borrar esa clave y redirigir. Formulario inválido → volver a pintar con errores.
- GET: leer q y tipo de la sesión, aplicar buscar_contactos sobre Contact.objects (solo activos) con prefetch de teléfonos y correos, paginar con Paginator de 10 y page_obj = paginator.get_page(request.GET.get("page")) (página inválida o fuera de rango no rompe).
- La URL NUNCA contiene q, tipo ni el DNI: solo ?page=N.
- Mostrar "N resultados" y un mensaje claro cuando no hay resultados.

Plantillas: lista.html con el formulario de búsqueda (method="post", csrf_token, botones "Buscar" y "Limpiar"), select de tipo, tabla, paginación (anterior / Página X de Y / siguiente) y enlaces de página solo con ?page=. Usar clases CSS; sin estilos en línea.
static/css/app.css: diseño limpio y responsive: cabecera, navegación, tarjetas, tabla, formularios, filas de formsets, mensajes (éxito y error), errores de campo, botones (primario, secundario, peligro), foto del detalle (máx. 240 px) y paginación. Sin fuentes externas.

Tests test_busqueda.py (con fotos en tmp_path como los tests existentes):
 1. normalizar_busqueda("  José   NÚÑEZ ") == "jose nunez"
 2. Crear o editar un contacto rellena busqueda; editar el apellido la actualiza
 3. Buscar "jose", "JOSE" y "José" encuentra a "José"; "nunez" encuentra a "Núñez"
 4. "ana perez" encuentra a Ana Pérez y no a Ana Gómez
 5. Prefijo de DNI "1234" encuentra el DNI 12345678; "987 654" encuentra el teléfono +51987654321; "ana@" encuentra el correo
 6. Un contacto eliminado nunca aparece
 7. Filtro Clientes incluye CLIENTE y AMBOS y excluye PROVEEDOR; Proveedores al revés
 8. Paginación: 25 contactos → página 1 con 10, página 3 con 5, page=999 → última, page=abc → primera
 9. POST de búsqueda → 302 a la lista; la URL de redirección y los enlaces de paginación NO contienen q, tipo ni el DNI buscado; la búsqueda persiste al cambiar de página
10. "Limpiar" borra la búsqueda de la sesión
11. q de 101 caracteres → error del formulario
12. Anónimo → 302 al login (GET y POST)
13. Las plantillas no contienen 'style="' ni '<style' (revisar los archivos de templates/)
