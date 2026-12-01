from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Core", "0010_usuario_sobrenome"),
    ]

    operations = [
        migrations.RenameField(
            model_name="planoteste",
            old_name="descricao",
            new_name="escopo",
        ),
        migrations.AddField(
            model_name="planoteste",
            name="objetivo",
            field=models.TextField(blank=True, default=""),
        ),
    ]
