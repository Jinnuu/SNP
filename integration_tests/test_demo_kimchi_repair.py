from io import StringIO
from decimal import Decimal
from django.test import TestCase,override_settings
from django.core.management import call_command,CommandError
from django.core.exceptions import ValidationError
from accounts.models import User
from inventory.models import Ingredient,SupplySpecification,InventoryLog
from meals.models import Menu,Recipe,DietPlan,DietMenu


@override_settings(SNP_UI_PREVIEW=True)
class DemoKimchiRepairTests(TestCase):
    def setUp(self):
        self.actor=User.objects.create_superuser(username='repair-admin',password='isolated-only')
        self.vendor=User.objects.create_user(username='repair-vendor',role='SUPPLIER')
        self.ing=Ingredient.objects.create(name='배추김치',unit='kg',safe_stock_level=0,supplier=self.vendor,description='november-photo- test synthetic')
        SupplySpecification.objects.create(ingredient=self.ing,supplier=self.vendor,label='시험1kg',base_quantity=1,base_unit='kg',order_unit='kg',unit_price=1000)
        self.menu=Menu.objects.create(name='김치')
        self.plan=DietPlan.objects.create(target_date='2026-11-30',meal_type='조식',headcount=200,final_headcount=210)
        DietMenu.objects.create(diet_plan=self.plan,menu=self.menu)
    def run_repair(self,apply=False):
        call_command('repair_demo_kimchi',menu_id=self.menu.pk,ingredient_id=self.ing.pk,actor=self.actor.username,apply=apply,stdout=StringIO())
    def test_dry_run_does_not_create_recipe(self):
        self.run_repair();self.assertFalse(Recipe.objects.exists())
    def test_apply_is_idempotent_and_preserves_stock_and_final_counts(self):
        self.run_repair(True);self.run_repair(True)
        r=Recipe.objects.get(menu=self.menu);self.assertEqual(r.required_amount,Decimal('.04'))
        self.assertFalse(InventoryLog.objects.exists());self.plan.refresh_from_db();self.assertEqual(self.plan.final_headcount,210)
        self.menu.refresh_from_db();self.assertIn('시연용 합성',self.menu.cooking_notes)
    def test_existing_recipe_never_overwritten(self):
        Recipe.objects.create(menu=self.menu,ingredient=self.ing,required_amount='.05',unit='kg')
        with self.assertRaises(CommandError):self.run_repair(True)
        self.assertEqual(Recipe.objects.get().required_amount,Decimal('.05'))
    def test_real_ingredient_and_served_meal_are_protected(self):
        self.ing.description='실제 품목';self.ing.save()
        with self.assertRaises(CommandError):self.run_repair(True)
        self.ing.description='november-photo- test';self.ing.save()
        self.plan.is_served=True;self.plan.save()
        with self.assertRaises(ValidationError):self.run_repair(True)
        self.assertFalse(Recipe.objects.exists())
    @override_settings(SNP_UI_PREVIEW=False)
    def test_non_preview_is_rejected(self):
        with self.assertRaises(CommandError):self.run_repair(True)
