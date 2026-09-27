from django.db import migrations, models
import django.utils.timezone


def label_existing_market_data_as_demo(apps, schema_editor):
    MarketSummary = apps.get_model('news', 'MarketSummary')
    MarketHistory = apps.get_model('news', 'MarketHistory')
    MarketSummary.objects.update(source='Demo data')
    MarketHistory.objects.update(source='Demo data')


class Migration(migrations.Migration):
    dependencies = [
        ('news', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='marketsummary',
            name='source',
            field=models.CharField(default='Manual', max_length=80),
        ),
        migrations.AddField(
            model_name='markethistory',
            name='source',
            field=models.CharField(default='Manual', max_length=80),
        ),
        migrations.RunPython(label_existing_market_data_as_demo, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='markethistory',
            name='date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
    ]
