"""Lista los contactos eliminados (soft-delete) o restaura uno por su id (E1).

    python manage.py restaurar_contacto --listar
    python manage.py restaurar_contacto <id>

Nunca imprime el DNI: se identifica al contacto solo por su id.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from contacts.models import Contact

MENSAJE_DNI_ACTIVO = "Ya existe un contacto activo con ese DNI; no se puede restaurar."


class Command(BaseCommand):
    help = "Lista los contactos eliminados (--listar) o restaura uno por su id."

    def add_arguments(self, parser):
        parser.add_argument(
            "pk", metavar="id", nargs="?", type=int, help="id del contacto eliminado a restaurar"
        )
        parser.add_argument(
            "--listar", action="store_true", help="lista los contactos eliminados"
        )

    def handle(self, *args, pk=None, listar=False, **options):
        if listar and pk is not None:
            raise CommandError("Usa --listar o un id, no ambos.")
        if listar:
            self._listar()
        elif pk is not None:
            self._restaurar(pk)
        else:
            raise CommandError("Indica el id del contacto a restaurar o usa --listar.")

    def _listar(self):
        eliminados = Contact.todos.filter(deleted_at__isnull=False).order_by("-deleted_at", "pk")
        if not eliminados.exists():
            self.stdout.write("No hay contactos eliminados.")
            return
        self.stdout.write("id\tapellidos\tnombres\teliminado el")
        for contacto in eliminados.only("pk", "apellidos", "nombres", "deleted_at"):
            fecha = timezone.localtime(contacto.deleted_at).strftime("%d/%m/%Y %H:%M")
            self.stdout.write(f"{contacto.pk}\t{contacto.apellidos}\t{contacto.nombres}\t{fecha}")

    def _restaurar(self, pk):
        try:
            with transaction.atomic():
                contacto = Contact.todos.filter(pk=pk).first()
                if contacto is None:
                    raise CommandError(f"No existe el contacto {pk}.")
                if contacto.deleted_at is None:
                    raise CommandError(f"El contacto {pk} no está eliminado.")
                if Contact.objects.filter(dni=contacto.dni).exists():
                    raise CommandError(MENSAJE_DNI_ACTIVO)
                contacto.deleted_at = None
                contacto.save(update_fields=["deleted_at", "updated_at"])
        except IntegrityError:
            # Carrera: otro proceso activó un contacto con ese DNI entre la
            # comprobación y el guardado; el constraint de la BD lo impide.
            raise CommandError(MENSAJE_DNI_ACTIVO) from None
        self.stdout.write(self.style.SUCCESS(f"Contacto {pk} restaurado."))
