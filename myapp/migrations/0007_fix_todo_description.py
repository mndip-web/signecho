from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('myapp', '0006_adminsecurityconfig'),
    ]

    operations = [
        migrations.AlterField(
            model_name='todo_2',
            name='description',
            field=models.TextField(blank=True, default=''),
        ),
    ]
