import json
import tempfile
from datetime import date, timedelta, datetime, time
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from meals.models import Menu, Recipe, DietPlan, DietMenu
from inventory.models import Ingredient, InventoryLog, SupplySpecification
from inventory.lot_services import register_lot
from forecasting.models import AttendancePrediction, MealForecast
from forecasting.services.reporting import weekly_rows
from procurement.models import Supplier, SupplierMembership
from procurement.preview_data import import_masters, prepare_exhibition
from procurement.workflow import save_headcount, build_preview

class ExhibitionRecoveryTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='nutrition_admin',role='NUTRITIONIST')
        self.vendor=User.objects.create_user(username='canonical-vendor',role='SUPPLIER')
        self.login=User.objects.create_user(username='procurement_admin',role='SUPPLIER',rbac_managed=True,account_state='ACTIVE')
        self.company=Supplier.objects.create(user=self.vendor,name='합성 시험 업체')
        SupplierMembership.objects.create(account=self.login,supplier=self.company,status='VERIFIED',requested_company='합성 시험 업체',contact_name='담당',contact_phone='')
        self.day=date(2026,11,19)
        self.ing=Ingredient.objects.create(name='감자',unit='kg',safe_stock_level=0,supplier=self.vendor)
        self.menu=Menu.objects.create(name='카레')
        Recipe.objects.create(menu=self.menu,ingredient=self.ing,required_amount='.1',unit='kg')
        self.plan=DietPlan.objects.create(target_date=self.day,meal_type='석식')
        DietMenu.objects.create(diet_plan=self.plan,menu=self.menu)
        SupplySpecification.objects.create(ingredient=self.ing,supplier=self.vendor,label='시험1kg',base_quantity=1,base_unit='kg',order_unit='kg',unit_price=1000)
        self.client.force_login(self.user)

    def test_daily_ai_prefill_without_saving_and_summary(self):
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='dinner',predicted_count=123,model_name='test-only')
        response=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day)})
        self.assertEqual(response.context['day_form'].fields[f'manual_{self.plan.pk}'].initial,123)
        self.assertEqual(response.context['daily_prediction_total'],123)
        self.assertContains(response,'AI 참고 합계')
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.headcount,0)
        self.assertIsNone(self.plan.final_headcount)

    def test_daily_existing_manual_and_confirmed_zero_are_preserved(self):
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='dinner',predicted_count=123,model_name='test-only')
        save_headcount(self.plan.pk,17)
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day)})
        self.assertEqual(r.context['day_form'].fields[f'manual_{self.plan.pk}'].initial,17)
        save_headcount(self.plan.pk,0,0)
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day)})
        self.assertEqual(r.context['day_form'].fields[f'final_{self.plan.pk}'].initial,0)

    def test_smart_page_get_links_to_existing_workflows_without_writing(self):
        save_headcount(self.plan.pk,10,10)
        count=InventoryLog.objects.count()
        r=self.client.get(reverse('procurement:workflow_transaction'),{'date':str(self.day),'meal_type':'석식'})
        self.assertContains(r,'계산된 재료 사용 확정')
        self.assertContains(r,reverse('meals:deduct_inventory'))
        self.assertContains(r,reverse('procurement:workflow_inspections'))
        self.assertEqual(r.context['rows'][0]['deduct_qty'],Decimal('1'))
        self.assertEqual(InventoryLog.objects.count(),count)
        self.plan.refresh_from_db();self.assertFalse(self.plan.is_served)

    def test_recipe_editor_has_search_and_existing_data_endpoint(self):
        r=self.client.get(reverse('meals:recipe_create'),{'menu_id':self.menu.pk})
        self.assertContains(r,'id="recipe-menu-search"')
        self.assertNotContains(r,'<select name="menu_id"')
        self.assertEqual(r.context['initial_menu']['id'],self.menu.pk)

    def test_future_expiry_excludes_stock_once_without_mutating_lots(self):
        save_headcount(self.plan.pk,100,100)
        tomorrow=self.day+timedelta(days=1)
        nextplan=DietPlan.objects.create(target_date=tomorrow,meal_type='석식',headcount=100,final_headcount=100)
        DietMenu.objects.create(diet_plan=nextplan,menu=self.menu)
        log=InventoryLog.objects.create(ingredient=self.ing,log_type='입고',quantity=20,expiration_date=tomorrow,transaction_date=timezone.make_aware(datetime.combine(self.day,time(7))))
        register_lot(log)
        lot=log.stock_lot
        with patch('procurement.workflow.timezone.localdate',return_value=self.day):
            result=build_preview(self.day,tomorrow)
        self.assertEqual(result['errors'],[])
        self.assertEqual(len(result['warnings']),1)
        lines=[r for r in result['lines'] if r['ingredient'].pk==self.ing.pk]
        self.assertEqual([r['shortage_qty'] for r in lines],[Decimal(10),Decimal(10)])
        self.assertEqual(lines[0]['stock_before'],20)
        lot.refresh_from_db();self.assertEqual(lot.remaining_quantity,20)
        self.assertEqual(InventoryLog.objects.count(),1)

    def test_synthetic_actual_never_claims_ai_accuracy(self):
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='dinner',predicted_count=100,model_name='test-only')
        MealForecast.objects.create(diet_plan=self.plan,predicted_count=100,actual_count=90,reference_data={'actual_source':'exhibition_synthetic'})
        row=weekly_rows(self.day,self.day)[0]
        self.assertEqual(row['actual_count'],90)
        self.assertTrue(row['synthetic_actual'])
        self.assertIsNone(row['error_rate'])

    @override_settings(SNP_EXHIBITION_REHEARSAL=True)
    def test_shared_import_is_additive_canonical_pending_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            i=Path(tmp)/'ingredients.json';s=Path(tmp)/'shared.json'
            i.write_text(json.dumps([{'model':'inventory.ingredient','pk':self.ing.pk,'fields':{'name':'원본양파','unit':'kg','safe_stock_level':0}}]))
            s.write_text(json.dumps([
                {'model':'meals.menu','pk':self.menu.pk,'fields':{'name':'원본국'}},
                {'model':'meals.recipe','pk':1,'fields':{'menu':self.menu.pk,'ingredient':self.ing.pk,'required_amount':15000,'unit':None}},
            ]))
            result=import_masters(i,s)
            new=Ingredient.objects.get(name='원본양파')
            self.assertNotEqual(new.pk,self.ing.pk)
            self.assertEqual(new.supplier_id,self.vendor.pk)
            recipe=Recipe.objects.get(menu__name='원본국')
            self.assertIsNone(recipe.required_amount)
            self.assertEqual(result['counts']['recipes_pending_unit_or_amount'],1)
            self.assertTrue(import_masters(i,s)['repeated'])
            self.assertEqual(Recipe.objects.count(),2)
            self.assertEqual(Menu.objects.get(pk=self.menu.pk).name,'카레')

    @override_settings(SNP_EXHIBITION_REHEARSAL=True)
    def test_preparation_preserves_accounts_zero_actual_and_existing_recipes(self):
        save_headcount(self.plan.pk,0,0)
        older=DietPlan.objects.create(target_date=self.day-timedelta(days=1),meal_type='중식',headcount=99,final_headcount=99)
        MealForecast.objects.create(diet_plan=older,predicted_count=100,actual_count=88)
        before=list(User.objects.order_by('pk').values())
        recipes=list(Recipe.objects.values())
        result=prepare_exhibition(self.day)
        self.assertTrue(prepare_exhibition(self.day)['repeated'])
        self.assertEqual(before,list(User.objects.order_by('pk').values()))
        self.assertEqual(recipes,list(Recipe.objects.values()))
        self.plan.refresh_from_db();self.assertEqual(self.plan.final_headcount,0)
        self.assertEqual(MealForecast.objects.get(diet_plan=older).actual_count,88)
        self.assertEqual(result['counts'].get('pending_headcounts_confirmed',0),0)
