from datetime import date,timedelta
from unittest.mock import patch
from types import SimpleNamespace
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from meals.models import DietPlan,DietMenu,Menu,Recipe
from inventory.models import Ingredient

class SmartOrderScheduleTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='schedule-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user)
        ing=Ingredient.objects.create(name='일정 감자',unit='kg',safe_stock_level=0)
        menu=Menu.objects.create(name='일정 카레')
        Recipe.objects.create(menu=menu,ingredient=ing,required_amount='.1',unit='kg')
        for offset in range(5):
            for meal in ['조식','중식','석식']:
                p=DietPlan.objects.create(target_date=date(2026,11,19)+timedelta(days=offset),meal_type=meal,headcount=100,final_headcount=100)
                DietMenu.objects.create(diet_plan=p,menu=menu)
    def get(self,day,weekday):
        return self.client.get(reverse('procurement:order_from_mealplan'),{'start_date':day,'end_date':day,'days':weekday})

    def test_weekday_is_order_day_and_next_day_meals_are_preserved(self):
        r=self.get('2026-11-19','3')
        plans=r.context['grouped_orders'][0]['plans']
        self.assertEqual([(str(p['target_date']),p['meal_type']) for p in plans],[('2026-11-19','석식'),('2026-11-20','조식'),('2026-11-20','중식')])
        self.assertContains(r,'급식일이 아닌')
        self.assertContains(r,reverse('forecasting:ingredient_requirement')+'?date=2026-11-19')
        self.assertContains(r,'name="days" value="3"')
        all_day=self.client.get(reverse('forecasting:ingredient_requirement'),{'date':'2026-11-19'})
        self.assertTrue(all_day.context['is_all_day'])
        self.assertEqual(all_day.context['requirements']['items']['일정 감자']['total_needed'],30)

    def test_friday_preserves_all_weekend_and_monday_morning_meals(self):
        plans=self.get('2026-11-20','4').context['grouped_orders'][0]['plans']
        self.assertEqual(len(plans),9)
        self.assertEqual([(str(p['target_date']),p['meal_type']) for p in plans][-2:],[('2026-11-23','조식'),('2026-11-23','중식')])
        self.assertEqual(sum(p['target_date'].weekday() in [5,6] for p in plans),6)

    def test_weekday_selection_is_forwarded_when_saving(self):
        with patch('procurement.workflow.create_plan',return_value=SimpleNamespace(pk=123)) as create:
            r=self.client.post(reverse('procurement:order_from_mealplan'),{'order_start_date':'2026-11-19','order_end_date':'2026-11-20','days':['3'],'request_key':'test-key'})
        self.assertEqual(r.status_code,302)
        self.assertEqual(create.call_args.args[-1],['3'])
