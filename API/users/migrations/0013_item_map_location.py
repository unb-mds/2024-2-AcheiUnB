from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("users", "0012_userprofile_is_banned")]

    operations = [
        migrations.AddField(
            model_name="item",
            name="campus",
            field=models.CharField(
                blank=True,
                choices=[
                    ("darcy", "Campus Darcy Ribeiro"),
                    ("gama", "Campus Gama"),
                ],
                max_length=10,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="item",
            name="latitude",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="item",
            name="longitude",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="item",
            name="graph_node_id",
            field=models.CharField(blank=True, max_length=40, null=True),
        ),
    ]
