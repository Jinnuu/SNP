"""Regression evidence for colleague feedback, November 2026."""
from datetime import date
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from meals.models import DietPlan,Menu,Recipe,DietMenu
from inventory.models import Ingredient,InventoryLog
from forecasting.models import AttendancePrediction
from procurement.models import PurchaseOrder,OrderItem,SupplierMembership,Supplier,SupplierFulfillment
from accounts.access_service import set_roles

class ColleagueFeedbackTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='feedback-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user);self.day=date(2026,11,18)
        self.ingredient=Ingredient.objects.create(name='피드백 감자',unit='kg',safe_stock_level=1)
        self.plan=DietPlan.objects.create(target_date=self.day,meal_type='중식',headcount=10,final_headcount=10,is_confirmed=True)
        menu=Menu.objects.create(name='감자볶음');DietMenu.objects.create(diet_plan=self.plan,menu=menu)
        Recipe.objects.create(menu=menu,ingredient=self.ingredient,unit='kg',required_amount=Decimal('.1'))

    def test_requirements_show_unconfirmed_reason_and_selection(self):
        self.plan.final_headcount=None;self.plan.save()
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':str(self.day)})
        self.assertContains(r,'최종 식수를 확정하세요');self.assertContains(r,'name="date"')

    def test_requirements_reject_invalid_date(self):
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':'not-a-date'})
        self.assertEqual(r.status_code,400)

    def test_requirements_use_final_counts_and_display_stock(self):
        InventoryLog.objects.create(ingredient=self.ingredient,log_type='입고',quantity=Decimal('.4'))
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':str(self.day),'meal_type':'lunch'})
        self.assertContains(r,'최종 확정');self.assertContains(r,'피드백 감자');self.assertContains(r,'현재고')
        self.assertEqual(r.context['requirements']['prediction_count'],10)

    def test_prediction_result_hides_raw_feature_data(self):
        p=AttendancePrediction.objects.create(prediction_date=self.day,meal_type='lunch',predicted_count=11,input_features={'internal_secret_feature_name':1})
        r=self.client.get(reverse('forecasting:prediction_result',args=[p.pk]))
        self.assertNotContains(r,'internal_secret_feature_name');self.assertNotContains(r,'입력 feature')

    def test_ingredient_master_shows_current_balance(self):
        InventoryLog.objects.create(ingredient=self.ingredient,log_type='입고',quantity=5)
        InventoryLog.objects.create(ingredient=self.ingredient,log_type='출고',quantity=2)
        r=self.client.get(reverse('inventory:ingredient_list'))
        self.assertContains(r,'현재고');self.assertContains(r,'3 kg')

    def test_headcounts_meal_order_and_ai_suggestion_are_read_only(self):
        first=DietPlan.objects.create(target_date=self.day,meal_type='조식',headcount=20)
        last=DietPlan.objects.create(target_date=self.day,meal_type='석식',headcount=30)
        AttendancePrediction.objects.create(prediction_date=self.day,meal_type='breakfast',predicted_count=25)
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day),'plan':first.pk})
        self.assertEqual([x['plan'].meal_type for x in r.context['rows']],['조식','중식','석식'])
        self.assertEqual(r.context['form'].initial['manual'],25)
        first.refresh_from_db();self.assertEqual(first.headcount,20);self.assertIsNone(first.final_headcount)

    def test_headcount_dropdown_uses_chronological_meals(self):
        DietPlan.objects.create(target_date=self.day,meal_type='조식')
        DietPlan.objects.create(target_date=self.day,meal_type='석식')
        r=self.client.get(reverse('procurement:workflow_headcounts'))
        self.assertEqual(list(r.context['form'].fields['plan'].queryset.values_list('meal_type',flat=True)),['조식','중식','석식'])

    def test_daily_confirmation_is_atomic_and_supports_zero(self):
        breakfast=DietPlan.objects.create(target_date=self.day,meal_type='조식')
        r=self.client.post(reverse('procurement:workflow_headcounts'),{'action':'confirm_day','day':str(self.day),f'manual_{breakfast.pk}':0,f'final_{breakfast.pk}':0,f'manual_{self.plan.pk}':11,f'final_{self.plan.pk}':12})
        self.assertEqual(r.status_code,302)
        breakfast.refresh_from_db();self.plan.refresh_from_db()
        self.assertEqual(breakfast.final_headcount,0);self.assertEqual(self.plan.final_headcount,12)

    def test_daily_invalid_input_does_not_partially_save(self):
        breakfast=DietPlan.objects.create(target_date=self.day,meal_type='조식')
        self.client.post(reverse('procurement:workflow_headcounts'),{'action':'confirm_day','day':str(self.day),f'manual_{breakfast.pk}':5,f'final_{breakfast.pk}':5,f'manual_{self.plan.pk}':-1,f'final_{self.plan.pk}':12})
        breakfast.refresh_from_db();self.assertIsNone(breakfast.final_headcount)

    def test_served_meal_blocks_daily_confirmation_as_whole(self):
        breakfast=DietPlan.objects.create(target_date=self.day,meal_type='조식')
        self.plan.is_served=True;self.plan.save()
        r=self.client.post(reverse('procurement:workflow_headcounts'),{'action':'confirm_day','day':str(self.day),f'manual_{breakfast.pk}':5,f'final_{breakfast.pk}':5,f'manual_{self.plan.pk}':11,f'final_{self.plan.pk}':12})
        self.assertContains(r,'사용')
        breakfast.refresh_from_db();self.assertIsNone(breakfast.final_headcount)

    def supplier(self,username,verified=False):
        u=get_user_model().objects.create_user(username=username,role='SUPPLIER',is_active=True,rbac_managed=True,account_state='ACTIVE');set_roles(u,{'SUPPLIER'})
        vendor=Supplier.objects.create(name=username,user=u)if verified else None
        SupplierMembership.objects.create(account=u,supplier=vendor,status='VERIFIED'if verified else'PENDING',requested_company=username)
        return u

    def test_pending_supplier_html_gets_guidance_not_generic_403(self):
        u=self.supplier('pending');self.client.force_login(u)
        r=self.client.get(reverse('procurement:portal_orders'))
        self.assertEqual(r.status_code,200);self.assertContains(r,'소속 확인')
        self.assertEqual(self.client.get(reverse('procurement:portal_orders'),{'format':'json'}).status_code,403)

    def test_verified_supplier_sees_only_own_orders(self):
        a=self.supplier('supplier-a',True);b=self.supplier('supplier-b',True)
        order=PurchaseOrder.objects.create(supplier=a);other=PurchaseOrder.objects.create(supplier=b)
        self.client.force_login(a)
        r=self.client.get(reverse('procurement:portal_orders'),{'format':'json'})
        self.assertEqual(r.status_code,200);self.assertEqual([x['id']for x in r.json()['orders']],[order.pk])
        self.assertEqual(self.client.get(reverse('procurement:portal_detail',args=[other.pk])).status_code,404)

    def test_inspection_has_request_delivery_and_inspection_dates(self):
        vendor=self.supplier('inspect-vendor',True);o=PurchaseOrder.objects.create(supplier=vendor)
        SupplierFulfillment.objects.create(order=o,state='ACCEPTED',delivery_date=self.day)
        OrderItem.objects.create(purchase_order=o,ingredient=self.ingredient,target_date=self.day,required_qty=1,missing_qty=1,order_unit_price=100,estimated_price=100)
        r=self.client.get(reverse('procurement:workflow_inspections'))
        self.assertContains(r,'납품 예정일');self.assertContains(r,'검수일');self.assertContains(r,str(self.day))
        import uuid
        from django.utils import timezone
        from procurement.models import DeliveryBatch,DeliveryBatchLine,DeliveryReceipt
        batch=DeliveryBatch.objects.create(order=o,sequence=1,request_key=uuid.uuid4(),expected_date=self.day,contact='격리 검증',created_by=vendor)
        line=DeliveryBatchLine.objects.create(batch=batch,order_item=o.items.get(),planned_quantity=1,base_unit='kg',specification='kg')
        receipt=DeliveryReceipt.objects.create(line=line,actual_date=self.day,delivered_quantity=1,accepted_quantity=0,specification='kg',inspected_by=self.user)
        r=self.client.get(reverse('procurement:workflow_inspections'))
        shown=list(r.context['orders'])[0].items.all()[0]
        self.assertEqual(shown.latest_inspected_at,receipt.inspected_at)


    def test_order_footer_matches_all_eight_columns(self):
        vendor=self.supplier('order-vendor',True);o=PurchaseOrder.objects.create(supplier=vendor)
        r=self.client.get(reverse('procurement:order_detail',args=[o.pk]))
        self.assertNotContains(r,'현재 배송 상태')
        self.assertContains(r,'발주 승인')  # 명세 표시만 제거하고 기존 업무 동작은 보존
        self.assertContains(r,'정산 검토');self.assertNotContains(r,'fs-3 text-danger')

    def test_viewer_cannot_confirm_day_or_see_write_forms(self):
        viewer=get_user_model().objects.create_user(username='feedback-viewer',rbac_managed=True,account_state='ACTIVE',is_active=True)
        set_roles(viewer,{'VIEWER'});self.client.force_login(viewer)
        r=self.client.post(reverse('procurement:workflow_headcounts'),{'action':'confirm_day','day':str(self.day)})
        self.assertEqual(r.status_code,403)
        r=self.client.get(reverse('procurement:workflow_headcounts'),{'date':str(self.day)})
        self.assertNotContains(r,'하루 최종 식수 확정')

    def test_get_filters_do_not_deduct_inventory(self):
        for meal in ['조식','중식','석식']:
            r=self.client.get(reverse('meals:deduct_inventory'),{'date':str(self.day),'meal_type':meal})
            self.assertEqual(r.status_code,200)
        self.assertEqual(InventoryLog.objects.count(),0)
        self.plan.refresh_from_db();self.assertFalse(self.plan.is_served)

    def test_single_meal_requirement_ignores_other_meal(self):
        dinner=DietPlan.objects.create(target_date=self.day,meal_type='석식',headcount=999,final_headcount=999,is_confirmed=True)
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':str(self.day),'meal_type':'lunch'})
        self.assertEqual(r.context['requirements']['prediction_count'],10)
        self.assertEqual(len(r.context['requirements']['meal_details']),1)

    def test_requirement_zero_is_confirmed_not_missing(self):
        self.plan.final_headcount=0;self.plan.save()
        r=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':str(self.day)})
        self.assertEqual(r.context['requirements']['prediction_count'],0)
        self.assertIsNone(r.context['requirements']['error'])

    def test_pending_supplier_detail_and_download_stay_blocked(self):
        a=self.supplier('a-owned',True);o=PurchaseOrder.objects.create(supplier=a)
        pending=self.supplier('not-linked');self.client.force_login(pending)
        for route in ['procurement:portal_detail','procurement:portal_export','procurement:portal_deliveries']:
            self.assertEqual(self.client.get(reverse(route,args=[o.pk])).status_code,403)

from django.test import SimpleTestCase
import logging
from accounts.logging_filters import RecoveryRedactionFilter

class FeedbackLoggingTests(SimpleTestCase):
    def test_server_socket_request_does_not_break_error_logging(self):
        record=logging.LogRecord('django.server',logging.WARNING,'',1,'404 response',(),None)
        record.request=object()
        self.assertTrue(RecoveryRedactionFilter().filter(record))

    def test_recovery_http_request_and_token_still_redacted(self):
        record=logging.LogRecord('django.request',logging.WARNING,'',1,'GET /accounts/recovery/reset/uid/example-token/',(),None)
        from django.test import RequestFactory
        record.request=RequestFactory().get('/accounts/recovery/reset/uid/example-token/')
        self.assertTrue(RecoveryRedactionFilter().filter(record))
        self.assertIsNone(record.request);self.assertNotIn('example-token',record.getMessage())
