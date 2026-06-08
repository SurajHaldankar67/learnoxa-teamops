# Generated manually for Mentiova Task Lifecycle Automation Refactor

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from datetime import datetime, time
from django.utils import timezone

def backfill_historical_timestamps(apps, schema_editor):
    Task = apps.get_model('tasks', 'Task')
    for task in Task.objects.all():
        changed = False
        
        # Backfill started_at
        if not task.started_at:
            if hasattr(task, 'completion') and task.completion and task.completion.start_time:
                task.started_at = task.completion.start_time
                changed = True
            elif task.start_date:
                task.started_at = timezone.make_aware(datetime.combine(task.start_date, time(9, 0)))
                changed = True
                
        # Backfill completed_at
        if not task.completed_at:
            if hasattr(task, 'completion') and task.completion and task.completion.end_time:
                task.completed_at = task.completion.end_time
                changed = True
            elif task.completion_date:
                task.completed_at = timezone.make_aware(datetime.combine(task.completion_date, time(18, 0)))
                changed = True
                
        # Backfill assigned_at
        if not task.assigned_at:
            task.assigned_at = task.created_at or timezone.now()
            changed = True
            
        if changed:
            task.save()

def reverse_backfill(apps, schema_editor):
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('tasks', '0007_remove_task_weight_percentage'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='task',
            name='assigned_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='task',
            name='started_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='task',
            name='completed_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='taskcompletion',
            name='start_time',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='taskcompletion',
            name='end_time',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='taskcompletion',
            name='duration_minutes',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='taskcompletion',
            name='outcome_notes',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='taskcompletion',
            name='evidence_upload',
            field=models.FileField(blank=True, null=True, upload_to='completions/evidence/'),
        ),
        migrations.RunPython(
            backfill_historical_timestamps,
            reverse_backfill,
        ),
    ]
