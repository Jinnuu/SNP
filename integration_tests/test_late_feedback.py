import csv
from datetime import date,datetime,time,timedelta
from io import BytesIO,StringIO
from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase,override_settings
from django.urls import reverse
from django.utils import timezone
import openpyxl
from accounts.models import User
from meals.models import DietPlan,DietMenu,Menu,Recipe
from inventory.models import Ingredient,InventoryLog,SupplySpecification
from procurement.models import PurchaseOrder,OrderItem
from procurement.workflow import inspect_item
from forecasting.expert_demo import csv_data,expert_proposal

class LateFeedbackTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='late-dietitian',role='NUTRITIONIST')
        self.vendor=User.objects.create_user(username='late-vendor',role='SUPPLIER')
        self.client.force_login(self.user)
        self.ing=Ingredient.objects.create(name='업무 감자',unit='kg',safe_stock_level=0,supplier=self.vendor)
        self.other=Ingredient.objects.create(name='과거 쌀',unit='kg',safe_stock_level=0)
        self.day=timezone.localdate()
    def log(self,ingredient,kind,amount,day):
        return InventoryLog.objects.create(ingredient=ingredient,log_type=kind,quantity=amount,transaction_date=timezone.make_aware(datetime.combine(day,time(12))))
    def item(self,order,ing):
        return OrderItem.objects.create(purchase_order=order,ingredient=ing,required_qty=1,missing_qty=1,order_unit_price=100,estimated_price=100,spec_snapshot='1kg/kg')
    def test_week_view_has_exactly_seven_days_across_month_boundary(self):
        p=DietPlan.objects.create(target_date='2026-12-01',meal_type='중식')
        menu=Menu.objects.create(name='월 경계 카레');DietMenu.objects.create(diet_plan=p,menu=menu)
        r=self.client.get(reverse('meals:weekly_mealplan_create'),{'start_date':'2026-11-30'})
        cells=r.context['calendar_weeks'][0]
        self.assertEqual(len(r.context['calendar_weeks']),1);self.assertEqual(len(cells),7)
        self.assertEqual([c['date'] for c in cells],[date(2026,11,30)+timedelta(days=i) for i in range(7)])
        self.assertContains(r,'월 경계 카레')
        self.assertNotContains(r,'>일간 등록</a>')
        self.assertNotContains(r,'>일간 식단 등록</a>')

    def test_inspected_item_moves_after_uninspected_item_within_order(self):
        order=PurchaseOrder.objects.create(supplier=self.vendor)
        first=self.item(order,self.ing);pending=self.item(order,self.other)
        inspect_item(first.pk,self.user,1,1,'정상','1kg/kg')
        r=self.client.get(reverse('procurement:workflow_inspections'))
        ids=[row['item'].pk for row in r.context['inspection_rows']]
        self.assertLess(ids.index(pending.pk),ids.index(first.pk))
        self.assertContains(r,'quick-inspection-check')

    def test_ledger_hides_inactive_stock_by_default_and_supports_search(self):
        self.log(self.other,'입고',10,self.day-timedelta(days=8))
        self.log(self.ing,'입고',2,self.day)
        args={'start_date':str(self.day),'end_date':str(self.day)}
        r=self.client.get(reverse('procurement:workflow_ledger'),args)
        self.assertEqual([x['ingredient'].pk for x in r.context['rows']],[self.ing.pk])
        self.assertFalse(r.context['show_adjustment']);self.assertNotContains(r,'<th>조정</th>')
        r=self.client.get(reverse('procurement:workflow_ledger'),dict(args,scope='stock',q='과거'))
        self.assertEqual(r.context['rows'][0]['closing'],10)
        self.log(self.ing,'조정',1,self.day)
        r=self.client.get(reverse('procurement:workflow_ledger'),dict(args,q='업무'))
        self.assertTrue(r.context['show_adjustment']);self.assertEqual(r.context['rows'][0]['closing'],3)

    def test_newly_ordered_zero_stock_is_included_without_inventory_change(self):
        order=PurchaseOrder.objects.create(supplier=self.vendor);self.item(order,self.ing)
        r=self.client.get(reverse('procurement:workflow_ledger'),{'start_date':str(self.day),'end_date':str(self.day)})
        row=next(x for x in r.context['rows']if x['ingredient'].pk==self.ing.pk)
        self.assertTrue(row['new_order']);self.assertEqual(row['closing'],0)
        self.assertFalse(InventoryLog.objects.exists())

    def test_official_files_are_empty_and_match_import_headers(self):
        before=DietPlan.objects.count()
        for kind in ['mealplan','recipe']:
            r=self.client.get(reverse('meals:upload_template'),{'kind':kind})
            self.assertEqual(r.status_code,200)
            book=openpyxl.load_workbook(BytesIO(r.content));self.assertEqual(book.active.max_row,1)
            self.assertIn('작성 안내',book.sheetnames)
            r=self.client.get(reverse('meals:upload_template'),{'kind':kind,'format':'csv'})
            self.assertEqual(len(list(csv.reader(StringIO(r.content.decode('utf-8-sig'))))),1)
        self.assertEqual(DietPlan.objects.count(),before)

    def test_expert_max_data_is_synthetic_and_does_not_invent_observed_counts(self):
        rows=list(csv.DictReader(StringIO(csv_data().decode('utf-8-sig'))))
        self.assertEqual(len(rows),61)
        self.assertEqual(rows[0]['date'],'2026-11-01');self.assertEqual(rows[-1]['date'],'2026-12-31')
        self.assertEqual(set(rows[0]),{'date','breakfast_max','lunch_max','dinner_max','source'})
        self.assertTrue(all(r['source']=='synthetic_expert_demo_not_observed'for r in rows))
        self.assertIsNone(expert_proposal(date(2027,1,1),'중식'))

    def make_plan(self):
        menu=Menu.objects.create(name='계산 카레')
        Recipe.objects.create(menu=menu,ingredient=self.ing,required_amount='.1',unit='kg')
        plan=DietPlan.objects.create(target_date='2026-11-20',meal_type='석식')
        DietMenu.objects.create(diet_plan=plan,menu=menu)
        SupplySpecification.objects.create(ingredient=self.ing,supplier=self.vendor,label='1kg/kg',base_quantity=1,base_unit='kg',order_unit='kg',unit_price=100)
        return plan
    @override_settings(SNP_UI_PREVIEW=True)
    def test_smart_screen_preserves_expert_ai_and_final_separately(self):
        plan=self.make_plan()
        r=self.client.get(reverse('procurement:order_from_mealplan'),{'start_date':'2026-11-20','end_date':'2026-11-20','days':'4'})
        self.assertNotContains(r,'영양사 예상 저장');self.assertNotContains(r,'전시용 합성 제안');self.assertContains(r,'발주 기준 인원 확정')
        plan.refresh_from_db();self.assertEqual(plan.headcount,0);self.assertIsNone(plan.final_headcount)
        r=self.client.post(reverse('procurement:smart_headcounts'),{'start_date':'2026-11-20','end_date':'2026-11-20','days':'4','action':'confirm',f'manual_{plan.pk}':120,f'final_{plan.pk}':100})
        self.assertEqual(r.status_code,302);plan.refresh_from_db()
        self.assertEqual((plan.headcount,plan.final_headcount),(0,100))
        self.assertFalse(InventoryLog.objects.exists())

    def test_expert_estimate_save_does_not_silently_confirm(self):
        plan=self.make_plan()
        self.client.post(reverse('procurement:smart_headcounts'),{'start_date':'2026-11-20','end_date':'2026-11-20','days':'4','action':'save',f'manual_{plan.pk}':90,f'final_{plan.pk}':99})
        plan.refresh_from_db();self.assertEqual(plan.headcount,0);self.assertIsNone(plan.final_headcount)
