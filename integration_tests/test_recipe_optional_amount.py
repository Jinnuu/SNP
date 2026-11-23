from datetime import date
from decimal import Decimal
from io import BytesIO
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.core.exceptions import ValidationError
from openpyxl import Workbook
from meals.models import Menu, Recipe, DietPlan, DietMenu
from meals.recipe_amounts import resolve_upload_amount
from meals.cooking import cooking_sheet
from meals.release_patch_views import _build_deduct_preview
from inventory.models import Ingredient


class OptionalRecipeAmountTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='optional-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user)

    def upload(self, text, api=False):
        f=SimpleUploadedFile('r.csv',text.encode())
        return self.client.post(reverse('meals:recipe_upload_api' if api else 'meals:recipe_upload_page'),{'excel_file' if api else 'file':f})

    def test_resolves_only_explicit_total_and_count(self):
        self.assertEqual(resolve_upload_amount(None,5,100)[0],Decimal('.050000'))
        self.assertIsNone(resolve_upload_amount(None)[0])
        for value in ['-1','0','nan','inf','틀린값']:
            with self.assertRaises(ValidationError):resolve_upload_amount(value)

    def test_page_registers_missing_column_as_pending(self):
        r=self.upload('메뉴명,식재료명,단위\n감자국,감자,kg')
        self.assertEqual(r.status_code,200)
        self.assertIsNone(Recipe.objects.get().required_amount)
        self.assertContains(r,'기준량 미입력')

    def test_api_accepts_missing_amount_column(self):
        r=self.upload('메뉴명,식재료명,단위\n감자국,감자,kg',True)
        self.assertEqual(r.json()['processed_count'],1)
        self.assertEqual(r.json()['pending_count'],1)

    def test_both_paths_derive_and_do_not_erase_existing_quantity(self):
        for api in (False,True):
            self.upload('메뉴명,식재료명,총량,예상식수,단위\n감자국,감자,5,100,kg',api)
            self.assertEqual(Recipe.objects.get().required_amount,Decimal('.05'))
            self.upload('메뉴명,식재료명,단위\n감자국,감자,kg',api)
            self.assertEqual(Recipe.objects.get().required_amount,Decimal('.05'))

    def test_xlsx_pending_registration(self):
        b=Workbook();b.active.append(['메뉴명','식재료명','사용량','단위']);b.active.append(['감자국','감자',None,'kg'])
        out=BytesIO();b.save(out)
        r=self.client.post(reverse('meals:recipe_upload_page'),{'file':SimpleUploadedFile('r.xlsx',out.getvalue())})
        self.assertEqual(r.status_code,200);self.assertIsNone(Recipe.objects.get().required_amount)

    def test_pending_is_not_zero_in_cooking_or_inventory_deduction(self):
        self.upload('메뉴명,식재료명,단위\n감자국,감자,kg')
        p=DietPlan.objects.create(target_date=date(2026,11,23),meal_type='중식',final_headcount=100,is_confirmed=True)
        DietMenu.objects.create(diet_plan=p,menu=Menu.objects.get())
        sheet=cooking_sheet(p)
        self.assertIsNone(sheet['rows'][0]['total']);self.assertTrue(sheet['warnings'])
        result=_build_deduct_preview(p.target_date)
        self.assertTrue(result[2])

    def test_invalid_explicit_quantity_does_not_replace_valid(self):
        self.upload('메뉴명,식재료명,使用量,단위\n감자국,감자,,kg')
        self.upload('메뉴명,식재료명,사용량,단위\n감자국,감자,-1,kg')
        self.assertIsNone(Recipe.objects.get().required_amount)

    def test_day_week_month_share_calendar_and_keep_legacy_urls(self):
        for name,params in [('mealplan_create',{'date':'2026-11-23'}),('weekly_mealplan_create',{'start_date':'2026-11-23'}),('monthly_mealplan_create',{})]:
            r=self.client.get(reverse('meals:'+name),params)
            self.assertEqual(r.status_code,200)
            self.assertTemplateUsed(r,'meals/mealplan_list.html')
            self.assertContains(r,'선택 날짜 편집')

    def test_real_legacy_xls_registers_rows_without_invented_amounts(self):
        from pathlib import Path
        path=Path('temp/레시피(2018.03.05~03.11).xls')
        if not path.exists():self.skipTest('사용자 예시 XLS 없음')
        r=self.client.post(reverse('meals:recipe_upload_page'),{'file':SimpleUploadedFile(path.name,path.read_bytes())})
        self.assertEqual(r.status_code,200, [str(m) for m in r.wsgi_request._messages])
        self.assertGreater(Recipe.objects.count(),0)
        self.assertTrue(Recipe.objects.filter(required_amount__isnull=True).exists())
