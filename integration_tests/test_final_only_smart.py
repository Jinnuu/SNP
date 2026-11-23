from django.test import TestCase
from django.urls import reverse
from integration_tests import test_late_feedback as late
from forecasting.models import AttendancePrediction
from inventory.models import InventoryLog

class FinalOnlySmartTests(TestCase):
    setUp=late.LateFeedbackTests.setUp
    make_plan=late.LateFeedbackTests.make_plan
    def payload(self,plan,value):
        return {'start_date':'2026-11-20','end_date':'2026-11-20','days':'4','action':'confirm',f'final_{plan.pk}':value}
    def test_final_confirmation_preserves_legacy_expert_and_ai(self):
        p=self.make_plan();p.headcount=120;p.save()
        prediction=AttendancePrediction.objects.create(prediction_date=p.target_date,meal_type='dinner',predicted_count=95,model_name='isolated-test')
        body=self.payload(p,100);body[f'manual_{p.pk}']=999
        self.client.post(reverse('procurement:smart_headcounts'),body)
        p.refresh_from_db();prediction.refresh_from_db()
        self.assertEqual((p.headcount,p.final_headcount,prediction.predicted_count),(120,100,95))
        self.assertFalse(InventoryLog.objects.exists())
    def test_final_zero_supported_and_no_expert_input_or_demo_link(self):
        p=self.make_plan();self.client.post(reverse('procurement:smart_headcounts'),self.payload(p,0))
        p.refresh_from_db();self.assertEqual(p.final_headcount,0)
        r=self.client.get(reverse('procurement:order_from_mealplan'),{'start_date':'2026-11-20','end_date':'2026-11-20','days':'4'})
        self.assertNotContains(r,'name="manual_')
        self.assertNotContains(r,'expert-demo.csv')
        self.assertNotContains(r,'batchServingInput" placeholder')
        self.assertContains(r,'AI 예측값 가져오기')
    def test_missing_final_does_not_use_legacy_estimate_as_confirmation(self):
        p=self.make_plan();p.headcount=120;p.save()
        body=self.payload(p,'');self.client.post(reverse('procurement:smart_headcounts'),body)
        p.refresh_from_db();self.assertIsNone(p.final_headcount);self.assertEqual(p.headcount,120)
    def test_synthetic_download_is_no_longer_published(self):
        self.assertEqual(self.client.get('/forecasting/expert-demo.csv').status_code,404)

    def test_unconfirmed_legacy_estimate_is_not_used_for_smart_order_preview(self):
        p=self.make_plan();p.headcount=120;p.save()
        r=self.client.get(reverse('procurement:order_from_mealplan'),{'start_date':'2026-11-20','end_date':'2026-11-20','days':'4'})
        plan=r.context['grouped_orders'][0]['plans'][0]
        self.assertEqual(plan['serving_count'],0)
        self.assertTrue(all(ing['needed_qty']==0 for menu in plan['menus']for ing in menu['ingredients']))
        p.refresh_from_db();self.assertEqual(p.headcount,120)
