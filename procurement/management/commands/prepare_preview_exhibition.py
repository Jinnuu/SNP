from datetime import date
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction
from procurement.preview_data import prepare_exhibition

class Command(BaseCommand):
    help = 'Preview 전시 준비. 기본은 변경을 롤백하는 dry-run입니다.'
    def add_arguments(self, parser):
        parser.add_argument('--date', required=True, type=date.fromisoformat)
        parser.add_argument('--apply', action='store_true')
    def handle(self, *args, **options):
        try:
            with transaction.atomic():
                result = prepare_exhibition(options['date'])
                if not options['apply']:
                    transaction.set_rollback(True)
            self.stdout.write(str({'applied': options['apply'], 'counts': result['counts'], 'repeated': result.get('repeated', False)}))
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages))
