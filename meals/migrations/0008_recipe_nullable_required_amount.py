from django.db import migrations, models
from django.db.migrations.exceptions import IrreversibleError


def reverse_guard(apps, schema_editor):
    if apps.get_model('meals', 'Recipe').objects.using(schema_editor.connection.alias).filter(required_amount__isnull=True).exists():
        raise IrreversibleError('기준량 미입력 레시피를 보완한 뒤 역적용하세요. 임의의 0으로 바꾸지 않습니다.')


class Migration(migrations.Migration):
    dependencies = [('meals', '0007_menu_nullable_cooking_notes')]
    operations = [migrations.AlterField(model_name='recipe', name='required_amount',
        field=models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True,
            help_text='1인분 소요량 (예: 0.15), 미입력 시 발주·재고 계산 불가')),
        migrations.RunPython(migrations.RunPython.noop, reverse_guard)]
