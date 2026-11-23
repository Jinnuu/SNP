import json
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError
from procurement.supplier_reference import import_contacts


class Command(BaseCommand):
    help='Preview historical supplier contact import; never overwrites contacts or creates login accounts.'
    def add_arguments(self,parser):
        parser.add_argument('path');parser.add_argument('--sheet',required=True);parser.add_argument('--apply',action='store_true')
    def handle(self,*args,**options):
        try:result=import_contacts(options['path'],sheet=options['sheet'],apply=options['apply'])
        except (ValidationError,ValueError,OSError) as exc:raise CommandError('업체현황 파일을 검토하세요. 데이터는 저장되지 않았습니다.') from exc
        self.stdout.write(json.dumps(result,ensure_ascii=False))
