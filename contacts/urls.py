from django.urls import path

from . import views

app_name = "contacts"

# Las URLs identifican al contacto solo por su PK entera; nunca por el DNI.
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.crear, name="crear"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
    path("<int:pk>/foto/", views.foto, name="foto"),
]
