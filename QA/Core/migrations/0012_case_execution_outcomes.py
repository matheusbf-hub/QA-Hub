from django.db import migrations, models
from django.db.models import F


def migrate_case_outcomes(apps, schema_editor):
    case_model = apps.get_model("Core", "casoteste")
    case_model.objects.filter(status=True).update(
        resultado_status="aprovado"
    )
    case_model.objects.filter(status=False).exclude(
        resultado_obtido__isnull=True
    ).exclude(resultado_obtido="").update(
        resultado_status="reprovado",
        observacao=F("resultado_obtido"),
    )


def restore_case_outcomes(apps, schema_editor):
    case_model = apps.get_model("Core", "casoteste")
    case_model.objects.filter(resultado_status="aprovado").update(status=True)
    case_model.objects.exclude(resultado_status="aprovado").update(status=False)


class Migration(migrations.Migration):

    dependencies = [
        ("Core", "0011_split_planoteste_description"),
    ]

    operations = [
        migrations.AddField(
            model_name="casoteste",
            name="resultado_status",
            field=models.CharField(
                choices=[
                    ("pendente", "Pendente"),
                    ("aprovado", "Aprovado"),
                    ("aprovado_com_ressalvas", "Aprovado com ressalvas"),
                    ("reprovado", "Reprovado"),
                ],
                default="pendente",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="casoteste",
            name="observacao",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.RunPython(
            migrate_case_outcomes,
            restore_case_outcomes,
        ),
        migrations.RemoveField(
            model_name="casoteste",
            name="status",
        ),
        migrations.RenameField(
            model_name="casoteste",
            old_name="resultado_status",
            new_name="status",
        ),
    ]
