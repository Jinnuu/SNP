"""Operator-only, opt-in synthetic demo recipe repair. Never modifies stock or real recipes."""
import json
from decimal import Decimal
from django.core.management.base import BaseCommand,CommandError
from django.conf import settings
from django.db import transaction
from django.contrib.auth import get_user_model
from inventory.models import Ingredient,SupplySpecification
from meals.models import Menu,Recipe
from meals.change_policy import guard_menu_change,mark_menu_change
from accounts.rbac import is_main
from accounts.access_service import audit

MARKER='exhibition-repair-20261124'

class Command(BaseCommand):
    help='Preview a single missing synthetic kimchi recipe; --apply is explicit and idempotent.'
    def add_arguments(self,p):
        p.add_argument('--menu-id',type=int,required=True);p.add_argument('--ingredient-id',type=int,required=True)
        p.add_argument('--actor',default='admin');p.add_argument('--apply',action='store_true')
    @transaction.atomic
    def handle(self,*args,**opts):
        if not getattr(settings,'SNP_UI_PREVIEW',False):raise CommandError('Preview only')
        actor=get_user_model().objects.get(username=opts['actor'])
        if not is_main(actor):raise CommandError('MAIN_ADMIN actor required')
        menu=Menu.objects.select_for_update().get(pk=opts['menu_id'])
        ing=Ingredient.objects.select_for_update().get(pk=opts['ingredient_id'])
        if menu.name!='김치' or ing.name!='배추김치' or not any(x in (ing.description or '') for x in ['november-photo-','exhibition-ready-']):
            raise CommandError('Expected synthetic menu/ingredient not found; no change')
        if not SupplySpecification.objects.filter(ingredient=ing,supplier_id=ing.supplier_id).exists():raise CommandError('Missing explicit specification')
        recipes=list(menu.recipes.all())
        if recipes:
            if len(recipes)==1 and MARKER in (menu.cooking_notes or '') and recipes[0].ingredient_id==ing.pk and recipes[0].required_amount==Decimal('.04') and recipes[0].unit=='kg':
                self.stdout.write(json.dumps({'already_applied':True,'recipe_id':recipes[0].pk}));return
            raise CommandError('Existing recipe preserved; refuse overwrite')
        meal_ids=sorted(guard_menu_change({menu.pk}))
        before={'menu_id':menu.pk,'cooking_notes':menu.cooking_notes,'recipe_count':0}
        result={'applied':opts['apply'],'menu_id':menu.pk,'ingredient_id':ing.pk,'amount':'0.04','unit':'kg','source':'synthetic_demo_40g_per_person_not_clinical_standard','meal_ids':meal_ids}
        if opts['apply']:
            recipe=Recipe.objects.create(menu=menu,ingredient=ing,required_amount=Decimal('.04'),unit='kg')
            menu.cooking_notes=((menu.cooking_notes or '')+'\n'+MARKER+' | 시연용 합성 배합40g/인. 실제 급식 기준 아님.').strip();menu.save(update_fields=['cooking_notes'])
            mark_menu_change({menu.pk});audit(actor,None,'demo.missing_recipe_repaired',before=before,after=dict(result,recipe_id=recipe.pk))
            result['recipe_id']=recipe.pk
        self.stdout.write(json.dumps(result,ensure_ascii=False))
