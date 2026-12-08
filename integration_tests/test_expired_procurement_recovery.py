from datetime import timedelta
from decimal import Decimal
import uuid
from django.test import TestCase
from django.utils import timezone
from django.core.exceptions import ValidationError
from accounts.models import User
from inventory.models import Ingredient,SupplySpecification,StockLot,InventoryLog
from meals.models import Menu,Recipe,DietPlan,DietMenu
from procurement.workflow import build_preview,record_inventory


class ExpiredProcurementRecoveryTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='expiry-buyer',role='NUTRITIONIST')
        self.vendor=User.objects.create_user(username='expiry-vendor',role='SUPPLIER')
        self.today=timezone.localdate();self.day=self.today+timedelta(days=(4-self.today.weekday())%7)
        self.ing=Ingredient.objects.create(name='테스트 감자',unit='kg',safe_stock_level=0,supplier=self.vendor)
        SupplySpecification.objects.create(ingredient=self.ing,supplier=self.vendor,label='1kg',base_quantity=1,base_unit='kg',order_unit='kg',unit_price=1000)
        menu=Menu.objects.create(name='감자국');Recipe.objects.create(menu=menu,ingredient=self.ing,required_amount='.1',unit='kg')
        p=DietPlan.objects.create(target_date=self.day,meal_type='석식',headcount=100,final_headcount=100)
        DietMenu.objects.create(diet_plan=p,menu=menu)
        now=timezone.now()
        self.expired=record_inventory(self.ing.pk,'입고',7,self.user,uuid.uuid4(),now-timedelta(days=3),expiration=self.today-timedelta(days=1))
        self.valid=record_inventory(self.ing.pk,'입고',3,self.user,uuid.uuid4(),now,expiration=self.day+timedelta(days=10))

    def test_expired_stock_is_excluded_but_new_purchase_is_allowed(self):
        before=list(StockLot.objects.order_by('pk').values_list('pk','remaining_quantity'))
        result=build_preview(self.day,self.day)
        self.assertEqual(result['errors'],[])
        line=next(x for x in result['lines'] if x['ingredient'].pk==self.ing.pk)
        self.assertEqual(line['needed_qty'],Decimal(10))
        self.assertEqual(line['shortage_qty'],Decimal(7))
        self.assertEqual(len(result['warnings']),1)
        self.assertEqual(before,list(StockLot.objects.order_by('pk').values_list('pk','remaining_quantity')))
        self.assertEqual(InventoryLog.objects.count(),2)

    def test_expired_stock_still_cannot_be_issued(self):
        with self.assertRaises(ValidationError):
            record_inventory(self.ing.pk,'출고',4,self.user,uuid.uuid4(),timezone.now())
        self.expired.refresh_from_db();self.assertEqual(self.expired.stock_lot.remaining_quantity,7)
        self.assertEqual(InventoryLog.objects.count(),2)
