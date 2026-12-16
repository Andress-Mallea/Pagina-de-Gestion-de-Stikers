from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0004_indices_rendimiento_100k"),
    ]

    operations = [
        migrations.AddField(
            model_name="diseno",
            name="imagen",
            field=models.ImageField(blank=True, null=True, upload_to="disenos/"),
        ),
    ]