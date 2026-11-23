from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction
from procurement.preview_data import import_masters

class Command(BaseCommand):
    help = '공유 마스터만 새 PK로 가져옵니다. 단위 누락 레시피는 미확정 보존. 기본 dry-run.'
    def add_arguments(self, parser):
        parser.add_argument('ingredients')
        parser.add_argument('shared')
        parser.add_argument('--apply', action='store_true')
    def handle(self, *args, **options):
        try:
            with transaction.atomic():
                result = import_masters(options['ingredients'], options['shared'])
                if not options['apply']:
                    transaction.set_rollback(True)
            self.stdout.write(str({'applied': options['apply'], 'counts': result['counts'], 'repeated': result.get('repeated', False)}))
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages))
