from datetime import date
from unittest.mock import patch
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature, Client
from django.db import transaction, close_old_connections
from django.urls import reverse
from accounts.models import User
from meals.models import DietPlan, DietMenu, Menu
from forecasting.models import ForecastJob, AttendancePrediction
from forecasting.services.job_queue import enqueue_plan, process_one
from forecasting.services.prediction_service import store_prediction


@override_settings(SNP_AUTOMATIC_FORECASTING=True)
class ForecastQueueTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='queue-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user)
        self.plan=DietPlan.objects.create(target_date='2026-11-27',meal_type='석식',headcount=30,final_headcount=50)
        self.menu=Menu.objects.create(name='카레라이스')
        DietMenu.objects.create(diet_plan=self.plan,menu=self.menu)

    def infer(self, day, meal, menu_text=None):
        return store_prediction(day,meal,41,'isolated-test-double',{})

    def test_queue_is_unique_and_never_confirms_headcounts(self):
        a=enqueue_plan(self.plan.pk);b=enqueue_plan(self.plan.pk)
        self.assertEqual(a.pk,b.pk)
        with patch('forecasting.services.prediction_service.run_attendance_prediction',side_effect=self.infer) as inference:
            self.assertTrue(process_one());self.assertFalse(process_one())
            inference.assert_called_once_with(date(2026,11,27),'dinner',menu_text=None)
        self.plan.refresh_from_db()
        self.assertEqual((self.plan.headcount,self.plan.final_headcount),(30,50))
        self.assertEqual(AttendancePrediction.objects.count(),1)
        self.assertEqual(ForecastJob.objects.get().status,'SUCCEEDED')

    def test_existing_prediction_is_preserved(self):
        store_prediction(self.plan.target_date,'dinner',70,'test-double',{})
        self.assertIsNone(enqueue_plan(self.plan.pk))
        self.assertFalse(ForecastJob.objects.exists())

    def test_model_error_is_visible_and_retry_is_bounded(self):
        enqueue_plan(self.plan.pk)
        for _ in range(3):
            with patch('forecasting.services.prediction_service.run_attendance_prediction',side_effect=ValueError('private diagnostic')):
                self.assertTrue(process_one())
            job=ForecastJob.objects.get()
            self.assertEqual(job.status,'FAILED');self.assertEqual(job.error_code,'INFERENCE_FAILED')
            enqueue_plan(self.plan.pk,retry=True)
        job.refresh_from_db()
        self.assertEqual(job.attempts,3);self.assertEqual(job.status,'FAILED')
        self.assertFalse(process_one());self.assertFalse(AttendancePrediction.objects.exists())

    def test_menu_save_enqueues_after_commit_only(self):
        with self.captureOnCommitCallbacks(execute=True):
            DietMenu.objects.create(diet_plan=self.plan,menu=Menu.objects.create(name='샐러드'))
            self.assertFalse(ForecastJob.objects.exists())
        self.assertEqual(ForecastJob.objects.count(),1)

    def test_rolled_back_menu_does_not_enqueue(self):
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    DietMenu.objects.create(diet_plan=self.plan,menu=Menu.objects.create(name='롤백'))
                    raise ValueError('rollback')
            except ValueError:pass
        self.assertFalse(ForecastJob.objects.exists())

    def test_removed_or_served_meal_is_not_predicted(self):
        enqueue_plan(self.plan.pk)
        self.plan.is_served=True;self.plan.save()
        with patch('forecasting.services.prediction_service.run_attendance_prediction') as inference:
            process_one();inference.assert_not_called()
        self.assertEqual(ForecastJob.objects.get().error_code,'MEAL_REMOVED_OR_SERVED')

    def test_friday_range_covers_weekend_and_monday_but_not_friday_breakfast(self):
        for day,meal in [('2026-11-27','조식'),('2026-11-28','조식'),('2026-11-29','석식'),('2026-11-30','중식'),('2026-11-30','석식')]:
            plan=DietPlan.objects.create(target_date=day,meal_type=meal)
            DietMenu.objects.create(diet_plan=plan,menu=self.menu)
        r=self.client.post(reverse('forecasting:range_jobs'),{'start_date':'2026-11-27','end_date':'2026-11-27','days':['4']})
        self.assertEqual(r.status_code,200)
        self.assertEqual(set(ForecastJob.objects.values_list('prediction_date','meal_type')),
            {(date(2026,11,27),'dinner'),(date(2026,11,28),'breakfast'),(date(2026,11,29),'dinner'),(date(2026,11,30),'lunch')})

    def test_get_is_read_only_and_does_not_queue(self):
        self.client.get(reverse('forecasting:range_jobs'),{'start_date':'2026-11-27','end_date':'2026-11-27'})
        self.assertFalse(ForecastJob.objects.exists())

    def test_invalid_range_and_supplier_access_are_rejected(self):
        url=reverse('forecasting:range_jobs')
        self.assertEqual(self.client.post(url,{'start_date':'2026-01-01','end_date':'2026-12-31'}).status_code,400)
        vendor=User.objects.create_user(username='queue-vendor',role='SUPPLIER')
        self.client.force_login(vendor)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.post(url).status_code,403)

    def test_post_requires_csrf(self):
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        self.assertEqual(client.post(reverse('forecasting:range_jobs'),{}).status_code,403)


@override_settings(SNP_AUTOMATIC_FORECASTING=False)
class ForecastQueueLockTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update_skip_locked')
    def test_two_workers_do_not_execute_same_job(self):
        from threading import Thread,Event
        plan=DietPlan.objects.create(target_date='2026-11-27',meal_type='석식')
        DietMenu.objects.create(diet_plan=plan,menu=Menu.objects.create(name='검증 메뉴'))
        enqueue_plan(plan.pk)
        entered,release=Event(),Event();errors=[]
        def infer(day,meal,menu_text=None):
            entered.set()
            if not release.wait(15):raise RuntimeError('worker synchronization timeout')
            return store_prediction(day,meal,41,'isolated-test-double',{})
        def first():
            close_old_connections()
            try:process_one()
            except Exception as exc:errors.append(type(exc).__name__)
            finally:close_old_connections()
        with patch('forecasting.services.prediction_service.run_attendance_prediction',side_effect=infer) as inference:
            thread=Thread(target=first);thread.start()
            try:
                self.assertTrue(entered.wait(15))
                self.assertFalse(process_one())
            finally:release.set();thread.join(20)
            self.assertFalse(thread.is_alive());self.assertEqual(errors,[])
            self.assertEqual(inference.call_count,1)
        self.assertEqual(AttendancePrediction.objects.count(),1)
