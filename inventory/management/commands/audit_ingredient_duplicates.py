import json
from django.core.management.base import BaseCommand
from inventory.identity import duplicate_candidates

class Command(BaseCommand):
    help='식재료 동명·명시적 동의어 후보와 참조 수를 읽기 전용 진단한다. 삭제/병합하지 않는다.'
    def handle(self,*args,**options):
        self.stdout.write(json.dumps({'read_only':True,'groups':duplicate_candidates()},ensure_ascii=False))
