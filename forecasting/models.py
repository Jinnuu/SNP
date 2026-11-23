from django.db import models
from django.conf import settings
from django.db.models import OuterRef, Subquery
from django.utils.dateparse import parse_datetime
from meals.models import DietPlan


class MealForecast(models.Model):
    # 기존 구조 유지
    diet_plan = models.OneToOneField(
        DietPlan,
        on_delete=models.CASCADE,
        related_name="forecast"
    )
    predicted_count = models.IntegerField()
    reference_data = models.JSONField(null=True, blank=True)
    actual_count = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.diet_plan} 예측: {self.predicted_count}명"


class AttendancePredictionQuerySet(models.QuerySet):
    def current(self):
        """Keep legacy history, but expose one effective result per day/meal."""
        latest = self.model._base_manager.filter(
            prediction_date=OuterRef('prediction_date'), meal_type=OuterRef('meal_type')
        ).order_by('-created_at', '-pk').values('pk')[:1]
        return self.filter(pk=Subquery(latest))


class AttendancePrediction(models.Model):
    objects = AttendancePredictionQuerySet.as_manager()
    class MealType(models.TextChoices):
        BREAKFAST = "breakfast", "조식"
        LUNCH = "lunch", "중식"
        DINNER = "dinner", "석식"

    prediction_date = models.DateField(verbose_name="예측 날짜")
    meal_type = models.CharField(
        max_length=20,
        choices=MealType.choices,
        verbose_name="끼니"
    )
    predicted_count = models.IntegerField(verbose_name="예측 인원")
    model_name = models.CharField(max_length=100, verbose_name="모델명")
    input_features = models.JSONField(default=dict, blank=True, verbose_name="입력 feature")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=0)

    @property
    def predicted_at(self):
        value = self.input_features.get('predicted_at') if isinstance(self.input_features, dict) else None
        if not value:
            return self.created_at
        try:
            return parse_datetime(value) or self.created_at
        except (TypeError, ValueError):
            return self.created_at

    class Meta:
        ordering = ["-prediction_date", "-created_at"]

    def __str__(self):
        return f"{self.prediction_date} {self.get_meal_type_display()} - {self.predicted_count}명"


class PredictionRevision(models.Model):
    prediction = models.ForeignKey(AttendancePrediction, on_delete=models.PROTECT, related_name='revisions')
    revision = models.PositiveIntegerField()
    before = models.JSONField()
    after = models.JSONField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['prediction', 'revision'], name='unique_prediction_revision')]


class ForecastJob(models.Model):
    """Durable initial-inference queue; re-prediction stays an explicit user action."""
    prediction_date = models.DateField()
    meal_type = models.CharField(max_length=20, choices=AttendancePrediction.MealType.choices)
    status = models.CharField(max_length=10, default='QUEUED', choices=[
        ('QUEUED','대기'),('SUCCEEDED','완료'),('FAILED','실패')])
    attempts = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['prediction_date','meal_type'], name='unique_initial_forecast_job')]
