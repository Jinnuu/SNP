"""Only existing initial-inference interface; no fabricated counts or auto-confirmation."""
import logging
from django.conf import settings
from django.db import transaction, connection
from django.utils import timezone
from meals.models import DietPlan
from forecasting.models import AttendancePrediction, ForecastJob

logger = logging.getLogger(__name__)
MEALS = {'조식':'breakfast','중식':'lunch','석식':'dinner'}


def enqueue_plan(plan_id, *, retry=False):
    plan = DietPlan.objects.filter(pk=plan_id, is_served=False).first()
    if not plan or plan.meal_type not in MEALS or not plan.diet_menus.exists():
        return None
    meal = MEALS[plan.meal_type]
    if AttendancePrediction.objects.current().filter(prediction_date=plan.target_date, meal_type=meal).exists():
        return None  # Existing inference, including confirmed days, is never auto-overwritten.
    job, _ = ForecastJob.objects.get_or_create(prediction_date=plan.target_date, meal_type=meal)
    if retry:
        ForecastJob.objects.filter(pk=job.pk, status='FAILED', attempts__lt=3).update(
            status='QUEUED', error_code='', updated_at=timezone.now())
        job.refresh_from_db()
    return job


def enqueue_after_menu_save(plan_id, using='default'):
    if not getattr(settings, 'SNP_AUTOMATIC_FORECASTING', True):
        return
    # Saving a meal must still succeed if queue infrastructure is unavailable.
    def committed():
        try:
            enqueue_plan(plan_id)
        except Exception:
            logger.error('Initial forecast queue unavailable; manual forecasting remains available.')
    transaction.on_commit(committed, using=using)


def process_one():
    """One transaction per task. A killed worker rolls back to QUEUED.

    Lock only queue rows during inference; skip busy rows on MariaDB. No durable
    RUNNING lease which could replay a still-running inference after timeout.
    """
    with transaction.atomic():
        jobs = ForecastJob.objects.filter(status='QUEUED').order_by('pk')
        jobs = jobs.select_for_update(skip_locked=connection.features.has_select_for_update_skip_locked)
        job = jobs.first()
        if job is None:
            return False
        job.attempts += 1
        try:
            # Nested atomic allows an inference DB failure without poisoning task status save.
            with transaction.atomic():
                if not DietPlan.objects.filter(target_date=job.prediction_date,
                    meal_type=next(k for k,v in MEALS.items() if v==job.meal_type),
                    is_served=False, diet_menus__isnull=False).exists():
                    job.status='FAILED';job.error_code='MEAL_REMOVED_OR_SERVED'
                else:
                    from .prediction_service import run_attendance_prediction
                    run_attendance_prediction(job.prediction_date, job.meal_type, menu_text=None)
                    job.status='SUCCEEDED';job.error_code=''
        except Exception:
            job.status='FAILED';job.error_code='INFERENCE_FAILED'
            logger.warning('Initial forecast job %s failed; use the manual inference screen for diagnosis.', job.pk)
        job.save(update_fields=['status','attempts','error_code','updated_at'])
        return True
