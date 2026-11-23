"""Synthetic expert proposals only. Never model output or observed attendance."""
import csv
from datetime import date,timedelta
from io import StringIO

def expert_proposal(day, meal):
    if day.year!=2026 or day.month not in [11,12]:return None
    base={'조식':180,'중식':320,'석식':260}.get(meal)
    if base is None:return None
    return base+((day.day%5)-2)*3-({'조식':20,'중식':40,'석식':30}[meal] if day.weekday()>=5 else 0)

def csv_data():
    stream=StringIO();writer=csv.writer(stream)
    writer.writerow(['date','breakfast_max','lunch_max','dinner_max','source'])
    day=date(2026,11,1)
    while day<date(2027,1,1):
        writer.writerow([day.isoformat(),*[expert_proposal(day,m)for m in ['조식','중식','석식']],'synthetic_expert_demo_not_observed'])
        day+=timedelta(days=1)
    return stream.getvalue().encode('utf-8-sig')


from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.http import HttpResponse

@login_required
@require_GET
def download(request):
    response=HttpResponse(csv_data(),content_type='text/csv; charset=utf-8')
    response['Content-Disposition']='attachment; filename="synthetic_expert_max_2026_11_12.csv"'
    return response
