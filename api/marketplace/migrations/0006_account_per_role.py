from django.db import migrations, models


def fill_account_keys(apps, schema_editor):
    User = apps.get_model("marketplace", "User")
    for user in User.objects.all().iterator():
        User.objects.filter(pk=user.pk).update(
            account_key=f"{user.phone_number}:{user.role}"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("marketplace", "0005_payment_start_notifications"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="phone_number",
            field=models.CharField(db_index=True, max_length=12),
        ),
        migrations.AddField(
            model_name="user",
            name="account_key",
            field=models.CharField(default="", editable=False, max_length=32),
        ),
        migrations.RunPython(fill_account_keys, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="account_key",
            field=models.CharField(editable=False, max_length=32, unique=True),
        ),
        migrations.AddField(
            model_name="onetimecode",
            name="role",
            field=models.CharField(
                choices=[("client", "Client"), ("provider", "Prestataire")],
                default="client",
                max_length=12,
            ),
        ),
    ]
