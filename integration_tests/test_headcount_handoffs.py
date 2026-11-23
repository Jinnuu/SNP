from datetime import date, timedelta, datetime, time
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from meals.models import Menu,Recipe,DietPlan,DietMenu
from inventory.models import Ingredient,InventoryLog
from inventory.lot_services import register_lot
from forecasting.models import AttendancePrediction
from forecasting.services.ingredient_calc import get_all_day_requirements
from procurement.workflow import save_headcount


class HeadcountHandoffTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='handoff-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user)
        self.day=date(2026,11,9)
        self.ing=Ingredient.objects.create(name='감자',unit='kg',safe_stock_level=0)
        self.menu=Menu.objects.create(name='카레')
        Recipe.objects.create(menu=self.menu,ingredient=self.ing,required_amount='.1',unit='kg')
        self.plan=DietPlan.objects.create(target_date=self.day,meal_type='중식')
        DietMenu.objects.create(diet_plan=self.plan,menu=self.menu)
        self.pred=AttendancePrediction.objects.create(prediction_date=self.day,meal_type='lunch',predicted_count=100,model_name='synthetic-test-not-inference')
        log=InventoryLog.objects.create(ingredient=self.ing,log_type='입고',quantity=20,transaction_date=timezone.make_aware(datetime.combine(self.day-timedelta(days=1),time(8))))
        register_lot(log)

    def confirm(self):
        save_headcount(self.plan.pk,90,80)

    def deduct(self):
        return self.client.post(reverse('meals:deduct_inventory'),{'target_date':str(self.day),'meal_type':'중식','confirm':'1'})

    def test_daily_form_explicit_ai_proposal_and_no_get_writes(self):
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day),'use_ai':'1'})
        form=r.context['day_form']
        self.assertEqual(form.fields[f'manual_{self.plan.pk}'].initial,100)
        self.assertEqual(form.fields[f'final_{self.plan.pk}'].initial,100)
        self.plan.refresh_from_db();self.assertEqual(self.plan.headcount,0);self.assertIsNone(self.plan.final_headcount)
        self.assertEqual(InventoryLog.objects.count(),1)

    def test_ai_proposal_preserves_confirmed_zero(self):
        save_headcount(self.plan.pk,0,0)
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day),'use_ai':'1'})
        self.assertEqual(r.context['day_form'].fields[f'final_{self.plan.pk}'].initial,0)

    def test_forecast_without_confirmation_never_consumes_stock(self):
        self.deduct();self.assertEqual(InventoryLog.objects.count(),1)
        self.plan.refresh_from_db();self.assertFalse(self.plan.is_served)

    def test_final_count_controls_requirements_and_consumption(self):
        self.confirm()
        self.assertEqual(get_all_day_requirements(self.day)['items']['감자']['total_needed'],8)
        self.deduct();out=InventoryLog.objects.get(log_type='출고')
        self.assertEqual(out.quantity,8)
        self.pred.refresh_from_db();self.assertEqual(self.pred.predicted_count,100)

    def test_historical_consumption_is_in_selected_business_day_ledger(self):
        self.confirm();self.deduct()
        out=InventoryLog.objects.get(log_type='출고')
        self.assertEqual(timezone.localdate(out.transaction_date),self.day)
        r=self.client.get(reverse('procurement:workflow_ledger'),{'start_date':str(self.day),'end_date':str(self.day)})
        row=next(x for x in r.context['rows'] if x['ingredient'].pk==self.ing.pk)
        self.assertEqual((row['opening'],row['outgoing'],row['closing']),(20,8,12))

    def test_success_and_retry_keep_selected_date_and_meal(self):
        self.confirm()
        for _ in range(2):
            r=self.deduct();self.assertIn('date=2026-11-09',r.url)
        self.assertEqual(InventoryLog.objects.filter(log_type='출고').count(),1)

    def test_same_name_different_units_are_never_merged(self):
        other=Ingredient.objects.create(name='감자',unit='개',safe_stock_level=0)
        Recipe.objects.create(menu=self.menu,ingredient=other,required_amount=1,unit='개')
        self.confirm();result=get_all_day_requirements(self.day)
        self.assertEqual(len(result['items']),2)
        rows={x['ingredient_id']:x for x in result['items'].values()}
        self.assertEqual(rows[self.ing.pk]['total_needed'],8)
        self.assertEqual(rows[other.pk]['total_needed'],80)

    def test_requirement_to_order_uses_ingredient_ids(self):
        self.confirm();Ingredient.objects.filter(pk=self.ing.pk).update(safe_stock_level=20)
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':str(self.day)})
        self.assertContains(r,'name="ingredient_ids"')
        r=self.client.get(reverse('procurement:order_create'),{'ingredient_ids':[self.ing.pk],'amounts':['3']})
        self.assertEqual(r.context['shortage_by_id'],{str(self.ing.pk):'3'})

    def test_future_receipt_cannot_fund_historical_meal(self):
        InventoryLog.objects.filter(ingredient=self.ing).update(transaction_date=timezone.now())
        self.confirm();self.deduct()
        self.assertFalse(InventoryLog.objects.filter(log_type='출고').exists())
        self.plan.refresh_from_db();self.assertFalse(self.plan.is_served)

    def test_order_id_handoff_rejects_mismatched_or_duplicate_rows(self):
        for params in [{'ingredient_ids':[self.ing.pk]}, {'ingredient_ids':[self.ing.pk,self.ing.pk],'amounts':[1,2]}, {'ingredient_ids':[self.ing.pk],'amounts':['NaN']}]:
            self.assertEqual(self.client.get(reverse('procurement:order_create'),params).status_code,400)
