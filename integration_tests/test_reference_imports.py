from datetime import date
from io import BytesIO, StringIO
import json
import zipfile
from pathlib import Path
from unittest.mock import patch
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import load_workbook
from integration_tests import test_colleague_feedback as feedback
from meals.hangul_import import read_hangul_mealplan, _inflate
from meals.upload_tables import recipe_csv_rows, standard_recipe_template


class ReferenceImportTests(SimpleTestCase):
    def hwpx(self):
        cells = [(0,0,'11.16(월)'),(0,1,'11.17(화)'),(1,0,'조식'),(1,1,'중식'),(2,0,'흰밥'),(2,1,'카레라이스')]
        rows = []
        for r in range(3):
            body=''.join(f'<tc><cellAddr rowAddr="{rr}" colAddr="{c}"/><p><t>{v}</t></p></tc>' for rr,c,v in cells if rr==r)
            rows.append('<tr>'+body+'</tr>')
        xml='<section><p><t>2026.11.16 식단표</t></p><tbl>'+''.join(rows)+'</tbl></section>'
        out=BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr('Contents/section0.xml',xml)
        return SimpleUploadedFile('식단.hwpx',out.getvalue())

    def test_hwpx_uses_cell_coordinates_and_explicit_year(self):
        rows=read_hangul_mealplan(self.hwpx())
        self.assertEqual(rows,[{'날짜':'2026-11-16','끼니':'조식','메뉴명':'흰밥'}, {'날짜':'2026-11-17','끼니':'중식','메뉴명':'카레라이스'}])

    def test_corrupt_hwp_is_rejected(self):
        with self.assertRaises(Exception):read_hangul_mealplan(SimpleUploadedFile('bad.hwp',b'not a document'))

    def test_csv_utf8_and_cp949(self):
        for encoding in ['utf-8-sig','cp949']:
            rows=recipe_csv_rows(SimpleUploadedFile('recipe.csv','메뉴명,식재료명,사용량,단위\n감자국,감자,0.05,kg'.encode(encoding)))
            self.assertEqual(rows[1],['감자국','감자','0.05','kg'])

    def test_real_hwp_when_reference_present(self):
        source=Path('temp/식단표 11.16~11.22.hwp')
        if not source.exists():self.skipTest('사용자 제공 비공개 참고 파일 없음')
        with source.open('rb') as f:rows=read_hangul_mealplan(f)
        self.assertEqual(len(rows),77)
        self.assertEqual(rows[0],{'날짜':'2026-11-16','끼니':'조식','메뉴명':'흰밥'})
        self.assertTrue(all('2026-11-16'<=r['날짜']<='2026-11-20' for r in rows))
        self.assertFalse(any('04.29' in r['메뉴명'] or '사정에 따라' in r['메뉴명'] for r in rows))

    def test_reference_recipe_conversion_preserves_unknown_quantities(self):
        source=Path('temp/레시피(2018.03.05~03.11).xls')
        if not source.exists():self.skipTest('사용자 제공 비공개 참고 파일 없음')
        with source.open('rb') as f:content=standard_recipe_template(f)
        wb=load_workbook(BytesIO(content));rows=list(wb.active.values)
        self.assertGreater(len(rows),100)
        self.assertTrue(all(row[3] is None and row[4] is None for row in rows[1:]))
        self.assertTrue(any('레시피 (2)!' in row[6] for row in rows[1:]))

    def test_actual_cooking_reference_has_same_six_visible_headers(self):
        from meals.cooking_export import HEADERS
        source=Path('temp/(2015.2.24~3.1) 조리지시서.xlsx')
        if not source.exists():self.skipTest('사용자 제공 비공개 참고 파일 없음')
        wb=load_workbook(source)
        self.assertEqual(len(wb.sheetnames),8)
        for ws in wb.worksheets[:6]:
            self.assertEqual([str(ws.cell(2,c).value).replace(' ','') for c in range(1,7)],HEADERS)


# Reuse setup without inheriting the old test methods (avoid counting them twice).
from django.test import TestCase
class ReferenceUploadViews(TestCase):
    setUp=feedback.ColleagueFeedbackTests.setUp

    def test_hangul_preview_does_not_save_then_confirm_saves(self):
        from meals.models import DietPlan
        source=ReferenceImportTests().hwpx()
        before=DietPlan.objects.count()
        response=self.client.post(reverse('meals:mealplan_bulk_upload'),{'file':source})
        self.assertEqual(response.status_code,200)
        self.assertEqual(DietPlan.objects.count(),before)
        self.assertContains(response,'한글 식단 미리보기')
        token=response.context['token']
        response=self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':token,'confirm':'yes'})
        self.assertEqual(response.status_code,302)
        self.assertEqual(DietPlan.objects.count(),before+2)

    def test_tampered_preview_cannot_save(self):
        from meals.models import DietPlan
        count=DietPlan.objects.count()
        self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':'invalid','confirm':'yes'})
        self.assertEqual(DietPlan.objects.count(),count)

    def test_other_user_token_cannot_save(self):
        from meals.models import DietPlan
        count=DietPlan.objects.count()
        token=signing.dumps({'user':self.user.pk+1,'rows':[]},salt='hangul-mealplan')
        self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':token,'confirm':'yes'})
        self.assertEqual(DietPlan.objects.count(),count)

    def test_csv_api_saves_real_quantity(self):
        from meals.models import Recipe
        # Real supported headers, no fallback assumptions.
        f=SimpleUploadedFile('r.csv','메뉴명,식재료명,사용량,단위\n감자국,피드백 감자,0.05,kg'.encode())
        response=self.client.post(reverse('meals:recipe_upload_api'),{'excel_file':f})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['processed_count'],1)
        self.assertEqual(str(Recipe.objects.get(menu__name='감자국').required_amount),'0.050000')

    def test_expired_preview_cannot_save(self):
        from meals.models import DietPlan
        count=DietPlan.objects.count()
        with patch('django.core.signing.time.time', return_value=1):
            token=signing.dumps({'user':self.user.pk,'rows':[]},salt='hangul-mealplan')
        self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':token,'confirm':'yes'})
        self.assertEqual(DietPlan.objects.count(),count)

    def test_served_plan_rolls_back_entire_hangul_upload(self):
        from meals.models import DietPlan
        self.plan.is_served=True;self.plan.save()
        rows=[{'날짜':'2026-11-16','끼니':'조식','메뉴명':'추가금지'}, {'날짜':str(self.day),'끼니':'중식','메뉴명':'교체금지'}]
        token=signing.dumps({'user':self.user.pk,'rows':rows},salt='hangul-mealplan')
        before=DietPlan.objects.count()
        self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':token,'confirm':'yes'})
        self.assertEqual(DietPlan.objects.count(),before)
        self.assertFalse(DietPlan.objects.filter(target_date='2026-11-16').exists())

    def test_preview_requires_explicit_confirmation(self):
        from meals.models import DietPlan
        rows=[{'날짜':'2026-11-16','끼니':'조식','메뉴명':'등록금지'}]
        token=signing.dumps({'user':self.user.pk,'rows':rows},salt='hangul-mealplan')
        before=DietPlan.objects.count()
        self.client.post(reverse('meals:mealplan_bulk_upload'),{'hangul_preview':token})
        self.assertEqual(DietPlan.objects.count(),before)

    def test_shared_fixture_audit_has_no_writes(self):
        import tempfile
        from meals.models import Menu
        source=[{'model':'meals.menu','pk':Menu.objects.first().pk,'fields':{'name':'충돌'}}]
        with tempfile.NamedTemporaryFile(suffix='.json') as f:
            f.write(json.dumps(source).encode());f.flush()
            out=StringIO();call_command('audit_shared_fixture',f.name,stdout=out)
        result=json.loads(out.getvalue())
        self.assertTrue(result['read_only']);self.assertFalse(result['safe_to_load'])
        self.assertNotEqual(Menu.objects.first().name,'충돌')
