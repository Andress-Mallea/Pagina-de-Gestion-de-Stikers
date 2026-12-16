import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("encargos", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="encargo",
            name="tipo_encargo",
            field=models.CharField(
                choices=[("NUEVO", "Diseño nuevo"), ("EXISTENTE", "Diseño existente")],
                default="NUEVO",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="encargo",
            name="cantidad",
            field=models.PositiveIntegerField(
                default=1,
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
        migrations.RunSQL(
            sql="""
            ALTER TABLE core.encargos
                ADD CONSTRAINT ck_encargos_cantidad_gte_1 CHECK (cantidad >= 1),
                ADD CONSTRAINT ck_encargos_tipo_valido CHECK (tipo_encargo IN ('NUEVO', 'EXISTENTE'));
            """,
            reverse_sql="""
            ALTER TABLE core.encargos
                DROP CONSTRAINT IF EXISTS ck_encargos_tipo_valido,
                DROP CONSTRAINT IF EXISTS ck_encargos_cantidad_gte_1;
            """,
        ),
    ]