from datetime import date
from decimal import Decimal
from io import BytesIO,StringIO
import json
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from inventory.models import Ingredient,SupplySpecification
from meals.models import Menu,Recipe,DietPlan,DietMenu,CookingInstruction
from procurement.models import OrderItem,PurchaseOrder,GoodsInspection
from openpyxl import load_workbook

class AdditionalFeedbackTests(TestCase):
    def setUp(self):
        U=get_user_model();self.user=U.objects.create_user(username='additional-admin',is_staff=True)
        self.vendor=U.objects.create_user(username='additional-vendor',role='SUPPLIER',name='같은 상호')
        self.client.force_login(self.user)
        self.ing=Ingredient.objects.create(name='감자',unit='kg',safe_stock_level=0,unit_price=100,category='기타식품',supplier=self.vendor)
        self.day=date(2026,11,19)
    def line(self,day=None,quantity='1',supplier=None):
        o=PurchaseOrder.objects.create(supplier=supplier or self.vendor)
        return OrderItem.objects.create(purchase_order=o,ingredient=self.ing,target_date=day or self.day,required_qty=quantity,missing_qty=quantity,order_unit_price=100,estimated_price=100)
    def test_inspection_identical_lines_aggregate_once_decimal_safe(self):
        self.line(quantity='.123456');self.line(quantity='.234567')
        r=self.client.get(reverse('procurement:doc_inspection_log'),{'date':str(self.day)})
        rows=r.context['supplier_groups'][0]['items'];self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['quantity'],Decimal('.358023'))
    def test_inspection_different_delivery_dates_do_not_merge(self):
        self.line();self.line(day=date(2026,11,20))
        r=self.client.get(reverse('procurement:doc_inspection_log'),{'start_date':str(self.day),'end_date':'2026-11-20'})
        self.assertEqual(len(r.context['supplier_groups'][0]['items']),2)
    def test_order_creation_date_does_not_pull_other_requested_day(self):
        self.line(day=date(2026,12,1))
        from django.utils import timezone
        r=self.client.get(reverse('procurement:doc_inspection_log'),{'date':str(timezone.localdate())})
        self.assertEqual(r.context['supplier_groups'],[])
    def test_same_supplier_names_are_separate(self):
        other=get_user_model().objects.create_user(username='same-vendor-name',role='SUPPLIER',name='같은 상호')
        self.line();self.line(supplier=other)
        r=self.client.get(reverse('procurement:doc_inspection_log'),{'date':str(self.day)})
        self.assertEqual(len(r.context['supplier_groups']),2)
    def test_inventory_edit_preserves_filters_and_page(self):
        from urllib.parse import urlencode
        target=reverse('inventory:ingredient_list')+'?'+urlencode({'search':'감자','page':3,'sort':'name'})
        r=self.client.post(reverse('inventory:ingredient_update',args=[self.ing.pk]),{'name':'감자 수정','unit':'kg','category':'기타식품','unit_price':100,'safe_stock_level':0,'supplier':self.vendor.pk,'spec':'5kg/봉','next':target})
        self.assertEqual(r.status_code,302);self.assertEqual(r.url,target)
    def test_inventory_edit_rejects_external_return_location(self):
        r=self.client.post(reverse('inventory:ingredient_update',args=[self.ing.pk]),{'name':'감자','unit':'kg','category':'기타식품','unit_price':100,'safe_stock_level':0,'supplier':self.vendor.pk,'spec':'5kg/봉','next':'https://attacker.invalid/'})
        self.assertEqual(r.status_code,302);self.assertEqual(r.url,reverse('inventory:ingredient_list'))
    def test_duplicate_audit_is_read_only_and_flags_aliases(self):
        Ingredient.objects.create(name='깐계란',unit='kg',safe_stock_level=0)
        Ingredient.objects.create(name='깐달걀',unit='kg',safe_stock_level=0)
        before=Ingredient.objects.count();out=StringIO();call_command('audit_ingredient_duplicates',stdout=out)
        data=json.loads(out.getvalue());self.assertTrue(data['groups']);self.assertEqual(Ingredient.objects.count(),before)
    def test_cooking_remarks_not_automatically_filled_from_menu_notes(self):
        m=Menu.objects.create(name='감자국',cooking_notes='저장된 메뉴 조리 정보');recipe=Recipe.objects.create(menu=m,ingredient=self.ing,required_amount='.1',unit='kg')
        p=DietPlan.objects.create(target_date=self.day,meal_type='중식',headcount=10,final_headcount=10,is_confirmed=True);DietMenu.objects.create(diet_plan=p,menu=m)
        SupplySpecification.objects.create(ingredient=self.ing,supplier=self.vendor,label='길고 긴 브랜드와 업체를 포함한 규격 설명',base_quantity=5,base_unit='kg',order_unit='봉',unit_price=100)
        CookingInstruction.objects.create(diet_plan=p,line_notes={str(recipe.pk):'직접 입력 비고'})
        r=self.client.get(reverse('meals:cooking_detail',args=[p.pk]),{'format':'xlsx'})
        wb=load_workbook(BytesIO(r.content));ws=wb.worksheets[0]
        notes=' '.join(str(c.value or '')for row in ws.iter_rows(min_row=3)for c in row[5:6])
        self.assertIn('직접 입력 비고',notes);self.assertNotIn('저장된 메뉴 조리 정보',notes);self.assertNotIn('길고 긴 브랜드',notes)
    def test_confirmed_zero_is_not_replaced_by_ai(self):
        from procurement.views import get_serving_count
        from forecasting.models import AttendancePrediction
        p=DietPlan.objects.create(target_date=self.day,meal_type='중식',headcount=99,final_headcount=0,is_confirmed=True)
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='lunch',predicted_count=300)
        self.assertEqual(get_serving_count(p)[0],0)
    def test_order_preview_displays_ai_separately_from_final(self):
        from forecasting.models import AttendancePrediction
        p=DietPlan.objects.create(target_date=self.day,meal_type='중식',headcount=9,final_headcount=10,is_confirmed=True)
        m=Menu.objects.create(name='표시검증국');Recipe.objects.create(menu=m,ingredient=self.ing,required_amount='.1',unit='kg');DietMenu.objects.create(diet_plan=p,menu=m)
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='lunch',predicted_count=12)
        r=self.client.get(reverse('procurement:order_from_mealplan'),{'start_date':'2026-11-18','end_date':'2026-11-18','days':'2'})
        row=r.context['grouped_orders'][0]['plans'][0]
        self.assertEqual(row['serving_count'],10);self.assertEqual(row['ai_count'],12)
        self.assertEqual(row['plan_id'],p.pk)
        self.assertContains(r,'&amp;plan='+str(p.pk))
        self.assertContains(r,'최종 확정');self.assertNotContains(r,'식수 예측 결과</strong>를 우선')
    def test_planning_pages_share_navigation(self):
        for name in ['mealplan_create','weekly_mealplan_create','monthly_mealplan_create','mealplan_bulk_upload']:
            r=self.client.get(reverse('meals:'+name));self.assertContains(r,'aria-label="식단 등록 방식"')
