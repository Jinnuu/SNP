import json
import tempfile
from pathlib import Path
from io import StringIO
from django.core.management import call_command
from django.test import TestCase
from accounts.models import User
from meals.models import Menu, DietPlan
from meals.shared_fixture import prepare_shared_fixture
from inventory.models import Ingredient


class SharedFixtureTests(TestCase):
    def setUp(self):
        self.nutrition = User.objects.create(username='nutrition_admin', name='영양사 관리자', is_superuser=True)
        self.supplier = User.objects.create(username='procurement_admin', name='공급 관리자', role='SUPPLIER',rbac_managed=True,account_state='ACTIVE')
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'source.json'
        self.rows = [
            {'model':'inventory.ingredient','pk':1,'fields':{'name':'감자','unit':'kg','safe_stock_level':'0','supplier':38}},
            {'model':'meals.menu','pk':1,'fields':{'name':'감자국','cooking_notes':None}},
            {'model':'meals.recipe','pk':1,'fields':{'menu':1,'ingredient':1,'required_amount':'.05','unit':'kg'}},
        ]

    def prepare(self):
        self.path.write_text(json.dumps(self.rows), encoding='utf-16')
        return prepare_shared_fixture([self.path], 'nutrition_admin', 'procurement_admin')

    def test_additive_remapping_null_and_supplier_mapping(self):
        old = Menu.objects.create(pk=1, name='기존 메뉴')
        rows, report = self.prepare()
        self.assertFalse(report['conflicts'])
        self.assertEqual(Menu.objects.count(), 1)  # preparation has no DB writes
        output = Path(self.tmp.name) / 'output.json'
        output.write_text(json.dumps(rows), encoding='utf-8')
        call_command('loaddata', str(output), stdout=StringIO())
        old.refresh_from_db()
        self.assertEqual(old.name, '기존 메뉴')
        self.assertIsNone(Menu.objects.get(name='감자국').cooking_notes)
        self.assertEqual(Ingredient.objects.get(name='감자').supplier_id, self.supplier.pk)

    def test_missing_ingredient_is_not_accidentally_linked_to_existing_pk(self):
        self.rows = [self.rows[-1]]
        with self.assertRaisesMessage(ValueError, '파일 내부 참조 누락'):
            self.prepare()

    def test_duplicate_fixture_keys_rejected(self):
        self.rows.append(self.rows[0])
        with self.assertRaisesMessage(ValueError, '중복 PK'):
            self.prepare()

    def test_existing_dated_plan_is_reported_without_overwrite(self):
        DietPlan.objects.create(target_date='2026-11-10',meal_type='중식',headcount=100)
        self.rows.append({'model':'meals.dietplan','pk':8,'fields':{'target_date':'2026-11-10','meal_type':'중식'}})
        rows, report = self.prepare()
        self.assertEqual(len(report['conflicts']),1)
        self.assertFalse(report['ready_for_isolated_load'])
        self.assertEqual(DietPlan.objects.get().headcount,100)

    def test_company_history_kept_without_one_to_one_account_collision(self):
        self.rows = [{'model':'procurement.supplier','pk':i,'fields':{'user':i+30,'name':f'원본 업체{i}','category':'부식'}} for i in (1,2)]
        rows, report = self.prepare()
        self.assertTrue(all(r['fields']['user'] is None for r in rows))
        self.assertEqual(len(report['source_user_references']),2)

    def test_no_privilege_or_account_changes(self):
        before = list(User.objects.values())
        self.prepare()
        self.assertEqual(list(User.objects.values()),before)

    def test_nullable_optional_recipe_unit_is_normalized_without_quantity_fabrication(self):
        self.rows[-1]['fields']['unit'] = None
        rows, _ = self.prepare()
        recipe = next(r for r in rows if r['model'] == 'meals.recipe')
        self.assertEqual(recipe['fields']['unit'], '')
        self.assertEqual(recipe['fields']['required_amount'], '.05')

    def test_utf16_source_file_is_preserved(self):
        self.prepare()
        self.assertTrue(self.path.read_bytes().startswith((b'\xff\xfe', b'\xfe\xff')))

    def test_keep_existing_meal_does_not_mix_incoming_menus(self):
        plan=DietPlan.objects.create(target_date='2026-11-10',meal_type='중식',headcount=100)
        self.rows.extend([
            {'model':'meals.dietplan','pk':8,'fields':{'target_date':'2026-11-10','meal_type':'중식'}},
            {'model':'meals.dietmenu','pk':9,'fields':{'diet_plan':8,'menu':1}},
            {'model':'procurement.procurementplan','pk':1,'fields':{'meal_ids':[8],'created_by':44}},
        ])
        self.path.write_text(json.dumps(self.rows),encoding='utf-16')
        rows, report=prepare_shared_fixture([self.path],'nutrition_admin','procurement_admin',keep_existing_meals=True)
        self.assertFalse(report['conflicts'])
        self.assertEqual(len(report['skipped_existing_meals']),2)
        self.assertFalse(any(r['model']=='meals.dietmenu' for r in rows))
        imported=next(r for r in rows if r['model']=='procurement.procurementplan')
        self.assertEqual(imported['fields']['meal_ids'],[plan.pk])
        self.assertTrue(imported['fields']['needs_review'])
        self.assertEqual(DietPlan.objects.get().headcount,100)
