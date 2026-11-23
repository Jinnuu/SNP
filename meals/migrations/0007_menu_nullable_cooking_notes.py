from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('meals', '0006_cookinginstruction_line_notes')]
    operations = [migrations.AlterField(
        model_name='menu', name='cooking_notes',
        field=models.TextField(blank=True, null=True, default='', verbose_name='조리 정보'),
    )]
