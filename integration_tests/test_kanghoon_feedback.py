from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from django.core.exceptions import ValidationError
from openpyxl import Workbook,load_workbook
from accounts.models import User
from inventory.models import Ingredient,InventoryLog
from meals.models import Menu,Recipe,DietPlan,DietMenu
from meals.views_extra import _collect_mealplan_rows
from procurement.models import Supplier
from procurement.supplier_reference import import_contacts
from forecasting.models import ForecastJob


class KanghoonFeedbackTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='feedback-dietitian',role='NUTRITIONIST')
        self.client.force_login(self.user)
        self.ing=Ingredient.objects.create(name='등록 감자',unit='kg',safe_stock_level=0)

    def test_import_groups_sort_dates_before_meals(self):
        rows=[{'날짜':'2026-11-24','끼니':'조식','메뉴명':'밥'}, {'날짜':'2026-11-23','끼니':'석식','메뉴명':'국'}, {'날짜':'2026-11-23','끼니':'조식','메뉴명':'밥'}]
        grouped,_=_collect_mealplan_rows(rows)
        self.assertEqual(list(grouped),[(date(2026,11,23),'조식'),(date(2026,11,23),'석식'),(date(2026,11,24),'조식')])

    def test_hwpx_is_real_package_without_sample_meals(self):
        from zipfile import ZipFile
        response=self.client.get(reverse('meals:upload_template'),{'kind':'mealplan','format':'hwpx'})
        self.assertEqual(response.status_code,200)
        with ZipFile(BytesIO(response.content)) as z:
            self.assertEqual(z.testzip(),None)
            self.assertEqual(z.infolist()[0].filename,'mimetype')
            self.assertIn('Contents/section0.xml',z.namelist())
        self.assertFalse(DietPlan.objects.exists())

    def test_ingredient_template_uses_existing_importer_headers(self):
        from inventory.services import COLUMN_MAPPING
        response=self.client.get(reverse('meals:upload_template'),{'kind':'ingredient','format':'xlsx'})
        sheet=load_workbook(BytesIO(response.content)).active
        self.assertEqual(sheet.max_row,1)
        self.assertTrue(all(v in COLUMN_MAPPING for v in next(sheet.values)))

    def test_only_unreferenced_ingredient_can_be_deleted(self):
        url=reverse('inventory:ingredient_delete',args=[self.ing.pk])
        self.assertEqual(self.client.get(url).status_code,405)
        InventoryLog.objects.create(ingredient=self.ing,quantity=1,log_type='입고')
        self.client.post(url)
        self.assertTrue(Ingredient.objects.filter(pk=self.ing.pk).exists())
        unused=Ingredient.objects.create(name='미사용 품목',unit='kg',safe_stock_level=0)
        self.client.post(reverse('inventory:ingredient_delete',args=[unused.pk]))
        self.assertFalse(Ingredient.objects.filter(pk=unused.pk).exists())
        self.assertEqual(InventoryLog.objects.count(),1)

    def test_recipe_link_also_blocks_deletion_and_supplier_is_forbidden(self):
        menu=Menu.objects.create(name='감자국');Recipe.objects.create(menu=menu,ingredient=self.ing,required_amount=1,unit='kg')
        url=reverse('inventory:ingredient_delete',args=[self.ing.pk]);self.client.post(url)
        self.assertTrue(Ingredient.objects.filter(pk=self.ing.pk).exists())
        vendor=User.objects.create_user(username='feedback-vendor',role='SUPPLIER')
        self.client.force_login(vendor);self.assertEqual(self.client.post(url).status_code,403)

    def test_period_forecast_uses_meal_dates_not_order_grouping(self):
        for day,meal in [('2026-11-23','조식'),('2026-11-24','석식'),('2026-11-25','中식')]:
            p=DietPlan.objects.create(target_date=day,meal_type=meal);DietMenu.objects.create(diet_plan=p,menu=Menu.objects.create(name=day))
        url=reverse('forecasting:calendar_jobs')
        self.client.get(url,{'start_date':'2026-11-23','end_date':'2026-11-24'})
        self.assertFalse(ForecastJob.objects.exists())
        self.client.post(url,{'start_date':'2026-11-23','end_date':'2026-11-24'})
        self.assertEqual(set(ForecastJob.objects.values_list('prediction_date','meal_type')),{(date(2026,11,23),'breakfast'),(date(2026,11,24),'dinner')})
        self.assertTrue(all(p.final_headcount is None for p in DietPlan.objects.all()))

    def contacts(self):
        book=Workbook();s=book.active;s.title='2019.2학기'
        s.append(['구분','상호명','거래품목','전화번호','팩스','핸드폰','비고']);s.append(['부\n식\n업체','검증 거래처','농산물','','','',''])
        s.append(['','다른 거래처','곡류','','','',''])
        out=BytesIO();book.save(out);return out

    def test_supplier_import_preview_apply_and_reexecution(self):
        before=User.objects.count()
        result=import_contacts(self.contacts(),sheet='2019.2학기')
        self.assertEqual(result['create_count'],2);self.assertFalse(Supplier.objects.exists())
        import_contacts(self.contacts(),sheet='2019.2학기',apply=True)
        again=import_contacts(self.contacts(),sheet='2019.2학기',apply=True)
        self.assertEqual(again['create_count'],0);self.assertEqual(Supplier.objects.count(),2)
        self.assertEqual(User.objects.count(),before)
        self.assertEqual(Supplier.objects.get(name='다른 거래처').category,'부식업체')
        self.assertTrue(all(s.user_id is None for s in Supplier.objects.all()))

    def test_existing_supplier_contacts_are_not_overwritten(self):
        Supplier.objects.create(name='검증 거래처',category='기존 분류',phone_number='existing')
        import_contacts(self.contacts(),sheet='2019.2학기',apply=True)
        self.assertEqual(Supplier.objects.get(name='검증 거래처').phone_number,'existing')
