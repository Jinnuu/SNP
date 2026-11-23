from datetime import date
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from accounts.rbac import can
from meals.models import DietPlan
from .models import ForecastJob, AttendancePrediction
from .services.job_queue import enqueue_plan, MEALS


class RangeForm(forms.Form):
    start_date = forms.DateField()
    end_date = forms.DateField()
    days = forms.MultipleChoiceField(choices=[(str(i),str(i)) for i in range(7)], required=False)

    def clean(self):
        data = super().clean()
        start, end = data.get('start_date'), data.get('end_date')
        if start and end and (end < start or (end-start).days > 62):
            raise forms.ValidationError('주문일 조회 기간은 시작일부터 63일 이내로 선택하세요.')
        return data


def scoped_plans(data):
    # Same Friday/weekend/next-Monday scope as procurement; calculation errors
    # do not prevent forecasting missing headcounts.
    from procurement.workflow import build_preview
    preview = build_preview(data['start_date'], data['end_date'], data.get('days') or None)
    return DietPlan.objects.filter(pk__in=preview['meal_ids']).order_by('target_date','pk')


@login_required
@require_http_methods(['GET','POST'])
def range_jobs(request):
    if not can(request.user,'forecast.write' if request.method=='POST' else 'forecast.read'):
        raise PermissionDenied
    form = RangeForm(request.POST if request.method=='POST' else request.GET)
    if not form.is_valid():
        return JsonResponse({'error':'조회 날짜와 요일을 확인하세요.'}, status=400)
    try:
        plans = list(scoped_plans(form.cleaned_data))
    except ValidationError:
        return JsonResponse({'error':'조회 범위를 확인하세요.'}, status=400)
    if request.method=='POST':
        for plan in plans:
            enqueue_plan(plan.pk, retry=True)
    rows=[]
    for plan in plans:
        meal=MEALS.get(plan.meal_type)
        if not meal:continue
        prediction=AttendancePrediction.objects.current().filter(prediction_date=plan.target_date,meal_type=meal).first()
        job=ForecastJob.objects.filter(prediction_date=plan.target_date,meal_type=meal).first()
        rows.append({'plan_id':plan.pk,'predicted_count':prediction.predicted_count if prediction else None,
            'status':'EXISTS' if prediction else job.status if job else 'NOT_QUEUED',
            'attempts':job.attempts if job else 0})
    return JsonResponse({'rows':rows,'note':'AI는 참고값입니다. 최종 인원은 직접 확정하세요. 대기 작업은 별도 worker 실행이 필요합니다.'})


class CalendarRangeForm(forms.Form):
    start_date=forms.DateField(label='급식 시작일',widget=forms.DateInput(attrs={'type':'date'}))
    end_date=forms.DateField(label='급식 종료일',widget=forms.DateInput(attrs={'type':'date'}))
    meal_type=forms.ChoiceField(label='식사',required=False,choices=[('','전체 식사')]+list(AttendancePrediction.MealType.choices))

    def clean(self):
        data=super().clean()
        if data.get('start_date') and data.get('end_date'):
            if not 0 <= (data['end_date']-data['start_date']).days <= 62:
                raise forms.ValidationError('급식 기간은 시작일부터 63일 이내로 선택하세요.')
        return data


@login_required
@require_http_methods(['GET','POST'])
def calendar_jobs(request):
    from django.shortcuts import render
    from django.contrib import messages
    if not can(request.user,'forecast.write' if request.method=='POST' else 'forecast.read'):
        raise PermissionDenied
    form=CalendarRangeForm(request.POST if request.method=='POST' else request.GET or None)
    rows=[]
    if form.is_bound and form.is_valid():
        data=form.cleaned_data
        plans=DietPlan.objects.filter(target_date__range=(data['start_date'],data['end_date']),meal_type__in=MEALS)
        if data['meal_type']:plans=plans.filter(meal_type=next(k for k,v in MEALS.items() if v==data['meal_type']))
        for plan in plans.order_by('target_date','pk'):
            if request.method=='POST':enqueue_plan(plan.pk,retry=True)
            prediction=AttendancePrediction.objects.current().filter(prediction_date=plan.target_date,meal_type=MEALS[plan.meal_type]).first()
            job=ForecastJob.objects.filter(prediction_date=plan.target_date,meal_type=MEALS[plan.meal_type]).first()
            rows.append({'plan':plan,'prediction':prediction,'job':job})
        if request.method=='POST':messages.info(request,'등록된 식단의 초기 예측 작업을 요청했습니다. 기존 예측·최종 인원은 유지됩니다. 대기는 별도 worker가 처리합니다.')
    return render(request,'forecasting/period_prediction.html',{'form':form,'rows':rows})
