# Escrita a mano: makemigrations no puede añadir un campo no nulo sin default.
# default="" solo sirve para rellenar filas existentes al añadir la columna
# (preserve_default=False: el modelo no conserva ese default). Ojo: si hubiera
# contactos previos, quedarían con foto vacía y AddConstraint fallaría.

import contacts.fotos
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("contacts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="contact",
            name="foto",
            field=models.FileField(
                default="",
                storage=contacts.fotos.AlmacenFotosPrivado(),
                upload_to="",
                verbose_name="foto",
            ),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="contact",
            constraint=models.CheckConstraint(
                condition=models.Q(("foto", ""), _negated=True),
                name="contact_foto_obligatoria",
                violation_error_message="La foto es obligatoria.",
            ),
        ),
    ]
