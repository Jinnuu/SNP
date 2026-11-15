"""Explicit, reviewed re-prediction never changes confirmed business data."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import Mock, patch
import pandas as pd
from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from accounts.access_service import set_roles
from accounts.models import AccessPolicy
from forecasting.models import AttendancePrediction, MealForecast, PredictionRevision
from forecasting.services.prediction_service import store_prediction, rerun_attendance_prediction, PredictionConflict
from meals.models import DietPlan


class RepredictionTests(TestCase):
    day = date(2026, 11, 12)
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='repredict-dietitian', role='NUTRITIONIST')
        self.client.force_login(self.user)
        self.url = reverse('forecasting:prediction_create')

    def existing(self, meal='breakfast', count=10):
        return AttendancePrediction.objects.create(prediction_date=self.day, meal_type=meal,
            predicted_count=count, model_name='previous.pkl', input_features={'old': True})

    def review(self, meal='breakfast'):
        return self.client.post(self.url, {'prediction_date':str(self.day), 'meal_type':meal, 'action':'review'})

    def confirm(self, token, meal='breakfast', **extra):
        return self.client.post(self.url, dict(prediction_date=str(self.day), meal_type=meal,
            action='repredict', confirmation=token, confirm_overwrite='yes', **extra))

    def pipeline(self, count, rerun=False, revision=None):
        from forecasting.services.prediction_service import run_attendance_prediction
        model=Mock(); model.predict.return_value=[count]
        processor=Mock(); processor.get_data.return_value=pd.DataFrame([{'date':pd.Timestamp(self.day),
            'feature_a':2.5, 'breakfast':0,'lunch':0,'dinner':0,'breakfast_menu':'시험 메뉴'}])
        with patch('forecasting.services.prediction_service.load_prediction_artifact', return_value=({'model':model,'feature_columns':['feature_a']},'new.pkl')), patch('forecasting.services.prediction_service.DataProcessor',return_value=processor):
            result = rerun_attendance_prediction(self.day,'breakfast',expected_revision=revision,actor=self.user) if rerun else run_attendance_prediction(self.day,'breakfast')
        return result, model

    def test_initial_prediction_runs_real_pipeline_boundary(self):
        result, model=self.pipeline(123.4)
        self.assertEqual(result.predicted_count,123); model.predict.assert_called_once()
        self.assertEqual(PredictionRevision.objects.count(),0)

    def test_initial_path_never_overwrites_or_infers_existing(self):
        old=self.existing(); result,model=self.pipeline(200)
        self.assertEqual(result.pk,old.pk); self.assertEqual(result.predicted_count,10)
        model.predict.assert_not_called(); self.assertFalse(PredictionRevision.objects.exists())

    def test_explicit_service_repredicts_preserves_pk_and_records_full_history(self):
        old=self.existing(); created=old.created_at
        result,model=self.pipeline(200,True,0)
        self.assertEqual(result.pk,old.pk);self.assertEqual(result.created_at,created)
        self.assertEqual(result.predicted_count,200); self.assertEqual(result.revision,1)
        self.assertIsNotNone(result.updated_at); model.predict.assert_called_once()
        change=PredictionRevision.objects.get()
        self.assertEqual(change.before['predicted_count'],10);self.assertEqual(change.before['input_features'],{'old':True})
        self.assertEqual(change.after['predicted_count'],200); self.assertEqual(change.after['model_name'],'new.pkl')
        self.assertEqual(change.actor,self.user);self.assertEqual(AttendancePrediction.objects.count(),1)

    def test_repeat_preserves_all_previous_revisions_without_duplicate_predictions(self):
        self.existing();self.pipeline(200,True,0);self.pipeline(300,True,1)
        self.assertEqual(AttendancePrediction.objects.count(),1)
        self.assertEqual(list(PredictionRevision.objects.order_by('revision').values_list('before__predicted_count',flat=True)),[10,200])

    def test_service_missing_result_uses_initial_flow(self):
        result,_=self.pipeline(100,True)
        self.assertEqual(result.revision,0);self.assertFalse(PredictionRevision.objects.exists())

    def test_failed_model_keeps_old_value_and_history(self):
        old=self.existing()
        with patch('forecasting.services.prediction_service.load_prediction_artifact',side_effect=RuntimeError('unavailable')):
            with self.assertRaises(RuntimeError):rerun_attendance_prediction(self.day,'breakfast',expected_revision=0)
        old.refresh_from_db();self.assertEqual(old.predicted_count,10);self.assertFalse(PredictionRevision.objects.exists())

    def test_history_failure_rolls_back_value(self):
        old=self.existing()
        with patch('forecasting.services.prediction_service.PredictionRevision.objects.create',side_effect=RuntimeError('write failed')):
            with self.assertRaises(RuntimeError):store_prediction(self.day,'breakfast',200,'new',{},overwrite=True,expected_revision=0)
        old.refresh_from_db();self.assertEqual((old.predicted_count,old.revision),(10,0))

    def test_stale_revision_cannot_overwrite(self):
        self.existing();self.pipeline(200,True,0)
        with self.assertRaises(PredictionConflict):self.pipeline(300,True,0)
        self.assertEqual(AttendancePrediction.objects.get().predicted_count,200)
        self.assertEqual(PredictionRevision.objects.count(),1)

    def test_review_does_not_infer_and_shows_previous_and_source(self):
        self.existing()
        with patch('forecasting.views.run_attendance_prediction') as run,patch('forecasting.views.rerun_attendance_prediction') as rerun:
            response=self.review()
        self.assertContains(response,'10명');self.assertContains(response,'CSV');self.assertContains(response,'갱신하시겠습니까')
        run.assert_not_called();rerun.assert_not_called();self.assertTrue(response.context['confirmation'])

    def test_confirmed_single_meal_calls_rerun_and_shows_comparison(self):
        self.existing(); token=self.review().context['confirmation']
        with patch('forecasting.views.rerun_attendance_prediction',side_effect=lambda *a,**k:store_prediction(self.day,'breakfast',200,'new',{},overwrite=True,expected_revision=k['expected_revision'],actor=k['actor'])) as rerun:
            response=self.confirm(token)
        self.assertEqual(rerun.call_count,1);self.assertContains(self.client.get(response.url),'기존 10명 → 새 예측 200명')

    def test_legacy_first_post_skips_existing_only(self):
        self.existing()
        with patch('forecasting.views.run_attendance_prediction') as run:
            self.client.post(self.url,{'prediction_date':str(self.day)})
        self.assertEqual([c.kwargs['meal_type']for c in run.call_args_list],['lunch','dinner'])

    def test_confirmation_required_invalid_expired_and_changed_conditions_rejected(self):
        self.existing();token=self.review().context['confirmation']
        with patch('forecasting.views.rerun_attendance_prediction') as rerun:
            self.assertEqual(self.confirm('bad').status_code,409)
            self.assertEqual(self.confirm(token,meal='lunch').status_code,409)
            self.assertEqual(self.client.post(self.url,{'prediction_date':str(self.day),'meal_type':'breakfast','action':'repredict','confirmation':token}).status_code,409)
            with patch('django.core.signing.time.time',return_value=__import__('time').time()+901):
                self.assertEqual(self.confirm(token).status_code,409)
        rerun.assert_not_called()

    def test_token_replay_and_concurrent_changed_record_rejected(self):
        self.existing();token=self.review().context['confirmation'];self.pipeline(200,True,0)
        self.assertEqual(self.confirm(token).status_code,409)
        self.assertEqual(PredictionRevision.objects.count(),1)

    def test_token_bound_to_user(self):
        self.existing();token=self.review().context['confirmation']
        other=get_user_model().objects.create_user(username='other-dietitian',role='NUTRITIONIST');self.client.force_login(other)
        self.assertEqual(self.confirm(token).status_code,409)

    def test_manual_final_actual_and_order_inventory_untouched(self):
        from procurement.models import PurchaseOrder, OrderItem, GoodsInspection
        from inventory.models import Ingredient, InventoryLog
        self.existing(); t=timezone.now()
        plan=DietPlan.objects.create(target_date=self.day,meal_type='중식',headcount=360,final_headcount=351,headcount_confirmed_at=t,is_confirmed=True)
        f=MealForecast.objects.create(diet_plan=plan,predicted_count=15,actual_count=349)
        supplier=get_user_model().objects.create_user(username='isolated-vendor',role='SUPPLIER')
        ing=Ingredient.objects.create(name='격리 감자',unit='kg',safe_stock_level=0)
        order=PurchaseOrder.objects.create(supplier=supplier,status='완료',total_amount=1000)
        item=OrderItem.objects.create(purchase_order=order,ingredient=ing,required_qty=10,missing_qty=10,order_unit_price=100,estimated_price=1000)
        log=InventoryLog.objects.create(ingredient=ing,log_type='입고',quantity=10)
        GoodsInspection.objects.create(order_item=item,inspected_by=self.user,delivered_qty=10,accepted_qty=10,condition='정상',specification='kg',inventory_log=log)
        models=[PurchaseOrder,OrderItem,GoodsInspection,InventoryLog]
        before=[list(model.objects.values())for model in models]
        self.pipeline(200,True,0);plan.refresh_from_db();f.refresh_from_db()
        self.assertEqual((plan.headcount,plan.final_headcount,plan.headcount_confirmed_at,plan.is_confirmed,f.actual_count),(360,351,t,True,349))
        self.assertEqual(before,[list(model.objects.values())for model in models])

    def test_failed_view_keeps_data_and_displays_safe_error(self):
        self.existing();token=self.review().context['confirmation']
        with patch('forecasting.views.rerun_attendance_prediction',side_effect=RuntimeError('private backend text')):
            response=self.confirm(token)
        self.assertEqual(response.status_code,200);self.assertContains(response,'기존 결과는 유지');self.assertNotContains(response,'private backend text')
        self.assertEqual(AttendancePrediction.objects.get().predicted_count,10)

    def test_latest_duplicate_only_and_legacy_history_preserved(self):
        old=self.existing();latest=self.existing(count=20);self.pipeline(200,True,0)
        old.refresh_from_db();self.assertEqual(old.predicted_count,10)
        self.assertEqual(AttendancePrediction.objects.count(),2)
        self.assertEqual(AttendancePrediction.objects.current().get().pk,latest.pk)
        calendar=self.client.get(reverse('forecasting:prediction_calendar'),{'year':2026,'month':11})
        cell=next(c for w in calendar.context['calendar_weeks']for c in w if c and c['date']==self.day)
        self.assertEqual(cell['total_count'],200)

    def test_history_is_readable_in_result(self):
        old=self.existing();self.pipeline(200,True,0)
        r=self.client.get(reverse('forecasting:prediction_result',args=[old.pk]))
        self.assertContains(r,'10명 → 200명');self.assertContains(r,'예측 변경 이력')

    def test_viewer_and_csrf_cannot_run(self):
        viewer=get_user_model().objects.create_user(username='viewer',is_active=True,rbac_managed=True,account_state='ACTIVE');set_roles(viewer,{'VIEWER'})
        self.client.force_login(viewer);self.assertEqual(self.review().status_code,403)
        self.existing();self.assertNotContains(self.client.get(reverse('forecasting:prediction_list')),'>재예측<')
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        self.assertEqual(client.post(self.url,{'prediction_date':str(self.day)}).status_code,403)

    def test_invalid_inputs_and_get_have_no_side_effect(self):
        with patch('forecasting.views.run_attendance_prediction') as run:
            self.client.get(self.url,{'date':str(self.day)})
            for data in [{'prediction_date':'bad'},{'prediction_date':str(self.day),'meal_type':'invalid'}]:
                self.assertEqual(self.client.post(self.url,data).status_code,200)
        run.assert_not_called()


class ConcurrentRepredictionTests(TransactionTestCase):
    def setUp(self):AccessPolicy.objects.get_or_create(pk=1,defaults={'mode':'manual'})
    def race(self,existing):
        day=date(2026,11,12)
        if existing:AttendancePrediction.objects.create(prediction_date=day,meal_type='breakfast',predicted_count=1)
        barrier=Barrier(2)
        def worker(count):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:return store_prediction(day,'breakfast',count,'race',{'count':count},overwrite=existing,expected_revision=0 if existing else None).pk
                except PredictionConflict:return 'conflict'
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2)as pool:values=list(pool.map(worker,[100,200]))
        self.assertEqual(AttendancePrediction.objects.count(),1)
        if existing:
            self.assertEqual(values.count('conflict'),1);self.assertEqual(PredictionRevision.objects.count(),1)
        else:self.assertEqual(values[0],values[1])
    @skipUnlessDBFeature('has_select_for_update')
    def test_concurrent_first_prediction_one_row(self):self.race(False)
    @skipUnlessDBFeature('has_select_for_update')
    def test_concurrent_reprediction_one_winner_one_conflict(self):self.race(True)

class PredictionMigrationTests(TransactionTestCase):
    def test_upgrade_and_unused_rollback_preserve_legacy_prediction(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        old=[('forecasting','0002_attendanceprediction')]
        latest=MigrationExecutor(connection).loader.graph.leaf_nodes()
        MigrationExecutor(connection).migrate(old)
        try:
            apps=MigrationExecutor(connection).loader.project_state(old).apps
            row=apps.get_model('forecasting','AttendancePrediction').objects.create(prediction_date='2026-11-12',meal_type='breakfast',predicted_count=42,model_name='legacy',input_features={'legacy':True})
            pk=row.pk; created=row.created_at
            MigrationExecutor(connection).migrate(latest)
            current=AttendancePrediction.objects.get(pk=pk)
            self.assertEqual((current.predicted_count,current.created_at,current.revision,current.input_features),(42,created,0,{'legacy':True}))
            self.assertIsNone(current.updated_at)
            MigrationExecutor(connection).migrate(old)
            preserved=MigrationExecutor(connection).loader.project_state(old).apps.get_model('forecasting','AttendancePrediction').objects.get(pk=pk)
            self.assertEqual((preserved.predicted_count,preserved.input_features),(42,{'legacy':True}))
        finally:MigrationExecutor(connection).migrate(latest)

    def test_used_history_blocks_destructive_rollback(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        from django.db.migrations.exceptions import IrreversibleError
        row=AttendancePrediction.objects.create(prediction_date='2026-11-12',meal_type='breakfast',predicted_count=10)
        store_prediction(row.prediction_date,row.meal_type,20,'new',{},overwrite=True,expected_revision=0)
        with self.assertRaises(IrreversibleError):
            MigrationExecutor(connection).migrate([('forecasting','0002_attendanceprediction')])
        self.assertEqual(PredictionRevision.objects.count(),1)
        self.assertEqual(AttendancePrediction.objects.get(pk=row.pk).predicted_count,20)
