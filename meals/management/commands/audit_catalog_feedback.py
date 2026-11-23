"""Candidate report only. Names alone do not establish duplicate recipe semantics."""
import json,re,unicodedata
from collections import defaultdict
from django.core.management.base import BaseCommand
from meals.models import Menu,Recipe
from inventory.models import Ingredient


class Command(BaseCommand):
    help='읽기 전용: 메뉴·식자재 더미/동명 후보와 기준량 누락을 조사합니다. 삭제·병합·분류 변경 없음.'
    def handle(self,*args,**options):
        result={'read_only':True,'dummy_candidates':[],'same_name_candidates':[],'missing_recipe_amount_ids':list(Recipe.objects.filter(required_amount__isnull=True).values_list('pk',flat=True))}
        for model in (Menu,Ingredient):
            groups=defaultdict(list)
            for obj in model.objects.all().order_by('pk'):
                key=re.sub(r'\s+','',unicodedata.normalize('NFKC',obj.name)).casefold();groups[key].append(obj.pk)
                if re.match(r'^(검증용|테스트|더미|시연용|샘플)(?:\s|[-_:])',obj.name):
                    result['dummy_candidates'].append({'model':model._meta.label,'id':obj.pk,'name':obj.name})
            result['same_name_candidates'].extend({'model':model._meta.label,'ids':ids} for ids in groups.values() if len(ids)>1)
        self.stdout.write(json.dumps(result,ensure_ascii=False))
