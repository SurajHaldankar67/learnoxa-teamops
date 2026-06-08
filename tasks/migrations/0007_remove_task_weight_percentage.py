# Generated manually

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('tasks', '0006_taskfollowup'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='task',
            name='weight_percentage',
        ),
    ]
