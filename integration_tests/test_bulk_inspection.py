from decimal import Decimal
from django.test import TestCase,Client
from django.urls import reverse
from django.core.exceptions import ValidationError,PermissionDenied
from accounts.models import User
from accounts.access_service import set_roles
from inventory.models import Ingredient,InventoryLog,StockLot
from procurement.models import PurchaseOrder,OrderItem,GoodsInspection
from procurement.workflow import inspect_items,current_stock

class BulkInspectionTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username='bulk-dietitian',role='NUTRITIONIST')
        self.vendor=User.objects.create_user(username='bulk-vendor',role='SUPPLIER',rbac_managed=True,account_state='ACTIVE')
        set_roles(self.vendor,{'SUPPLIER'})
        self.order=PurchaseOrder.objects.create(supplier=self.vendor)
        self.items=[]
        for name in ['일괄 감자','일괄 당근']:
            ing=Ingredient.objects.create(name=name,unit='kg',safe_stock_level=0)
            self.items.append(OrderItem.objects.create(purchase_order=self.order,ingredient=ing,required_qty=3,missing_qty=3,order_unit_price=100,estimated_price=300,spec_snapshot='1kg/kg'))
        self.url=reverse('procurement:workflow_bulk_inspection',args=[self.order.pk])
        self.client.force_login(self.user)
    def rows(self):
        return [dict(item_id=i.pk,delivered=Decimal(3),accepted=Decimal(3),condition='정상',specification='1kg/kg',notes='',expiration=None) for i in self.items]
    def payload(self,indices=(0,1)):
        p={'selected_items':[str(self.items[n].pk) for n in indices]}
        for n in indices:
            for key,value in self.rows()[n].items():
                if key not in ['item_id','expiration']:p[f'item-{self.items[n].pk}-{key}']=str(value)
        return p

    def test_selected_rows_receive_once_and_retries_are_idempotent(self):
        for _ in range(2):inspect_items(self.order.pk,self.user,self.rows())
        self.assertEqual(GoodsInspection.objects.count(),2)
        self.assertEqual(InventoryLog.objects.filter(log_type='입고').count(),2)
        self.assertEqual(StockLot.objects.count(),2)
        self.assertEqual(current_stock(self.items[0].ingredient),3)

    def test_late_row_failure_rolls_back_all_inspections_and_stock(self):
        rows=self.rows();rows[1]['accepted']=4
        with self.assertRaises(ValidationError):inspect_items(self.order.pk,self.user,rows)
        self.assertFalse(GoodsInspection.objects.exists());self.assertFalse(InventoryLog.objects.exists());self.assertFalse(StockLot.objects.exists())

    def test_partial_acceptance_only_receives_accepted_quantity(self):
        rows=self.rows();rows[0].update(accepted=1,notes='2kg 상태 불량')
        inspect_items(self.order.pk,self.user,rows)
        self.assertEqual(current_stock(self.items[0].ingredient),1)

    def test_other_order_or_duplicate_selection_is_rejected(self):
        other=PurchaseOrder.objects.create(supplier=self.vendor)
        with self.assertRaises(ValidationError):inspect_items(other.pk,self.user,self.rows())
        with self.assertRaises(ValidationError):inspect_items(self.order.pk,self.user,[self.rows()[0]]*2)
        self.assertFalse(InventoryLog.objects.exists())

    def test_get_is_readonly_and_selection_post_only_receives_checked_rows(self):
        self.assertContains(self.client.get(self.url),'전체 선택/해제')
        self.assertFalse(InventoryLog.objects.exists())
        p=self.payload((0,));p[f'item-{self.items[1].pk}-accepted']='99999'
        self.assertEqual(self.client.post(self.url,p).status_code,302)
        self.assertEqual(GoodsInspection.objects.count(),1)
        self.assertEqual(GoodsInspection.objects.get().order_item_id,self.items[0].pk)

    def test_supplier_viewer_and_anonymous_cannot_bulk_receive(self):
        with self.assertRaises(PermissionDenied):inspect_items(self.order.pk,self.vendor,self.rows())
        self.client.force_login(self.vendor);self.assertEqual(self.client.post(self.url,self.payload()).status_code,403)
        viewer=User.objects.create_user(username='bulk-viewer',rbac_managed=True,account_state='ACTIVE')
        set_roles(viewer,{'VIEWER'});self.client.force_login(viewer)
        self.assertEqual(self.client.post(self.url,self.payload()).status_code,403)
        self.client.logout();self.assertEqual(self.client.post(self.url,self.payload()).status_code,302)
        self.assertFalse(InventoryLog.objects.exists())

    def test_validation_errors_preserve_values_and_do_not_partially_receive(self):
        p=self.payload();p[f'item-{self.items[1].pk}-accepted']='4'
        r=self.client.post(self.url,p);self.assertContains(r,'합격량')
        self.assertFalse(GoodsInspection.objects.exists())
        self.assertEqual(r.context['rows'][1]['form']['accepted'].value(),'4')

    def test_empty_or_foreign_selection_has_no_effect(self):
        r=self.client.post(self.url,{})
        self.assertContains(r,'품목을 선택하세요')
        p=self.payload();p['selected_items']=['99999999']
        self.assertEqual(self.client.post(self.url,p).status_code,400)
        self.assertFalse(InventoryLog.objects.exists())

    def test_csrf_required_and_valid_token_works(self):
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        self.assertEqual(client.post(self.url,self.payload()).status_code,403)
        self.assertFalse(InventoryLog.objects.exists())
        client.get(self.url)
        p=self.payload();p['csrfmiddlewaretoken']=client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.url,p).status_code,302)
        self.assertEqual(GoodsInspection.objects.count(),2)


class QuickListInspectionTests(TestCase):
    setUp=BulkInspectionTests.setUp

    def data(self, ids=None):
        return {'action':'quick_bulk','confirm_full_acceptance':'1','selected_items':ids or [str(i.pk) for i in self.items]}

    def test_list_checks_and_one_button_receive_all_selected_without_detail_form(self):
        url=reverse('procurement:workflow_inspections')
        self.assertContains(self.client.get(url),'id="quick-select-all"')
        self.assertContains(self.client.get(url),'id="quick-inspection-submit"')
        r=self.client.post(url+'?supplier='+str(self.vendor.pk),self.data())
        self.assertEqual(r.status_code,302);self.assertIn('supplier=',r.url)
        self.assertEqual(GoodsInspection.objects.count(),2)
        for i in self.items:self.assertEqual(current_stock(i.ingredient),3)
        self.client.post(url,self.data())
        self.assertEqual(InventoryLog.objects.count(),2)

    def test_multiple_orders_selected_together_and_atomic_rollback(self):
        from procurement.workflow import inspect_selected_items
        other=PurchaseOrder.objects.create(supplier=self.vendor,needs_review=True)
        OrderItem.objects.filter(pk=self.items[1].pk).update(purchase_order=other)
        with self.assertRaises(ValidationError):
            inspect_selected_items(self.user,[i.pk for i in self.items])
        self.assertFalse(GoodsInspection.objects.exists());self.assertFalse(InventoryLog.objects.exists())
        other.needs_review=False;other.save()
        inspect_selected_items(self.user,[i.pk for i in self.items])
        self.assertEqual(GoodsInspection.objects.count(),2)

    def test_no_selection_or_missing_spec_receives_nothing(self):
        from procurement.workflow import inspect_selected_items
        with self.assertRaises(ValidationError):inspect_selected_items(self.user,[])
        self.items[1].spec_snapshot='';self.items[1].save()
        with self.assertRaises(ValidationError):inspect_selected_items(self.user,[i.pk for i in self.items])
        self.assertFalse(InventoryLog.objects.exists())

    def test_unauthorized_or_without_csrf_cannot_quick_receive(self):
        url=reverse('procurement:workflow_inspections')
        self.client.force_login(self.vendor)
        self.assertEqual(self.client.post(url,self.data()).status_code,403)
        client=Client(enforce_csrf_checks=True);client.force_login(self.user)
        self.assertEqual(client.post(url,self.data()).status_code,403)
        self.assertFalse(InventoryLog.objects.exists())

    def test_expiration_and_explicit_full_acceptance_are_required_as_applicable(self):
        url=reverse('procurement:workflow_inspections')
        p=self.data();p.pop('confirm_full_acceptance')
        self.client.post(url,p);self.assertFalse(InventoryLog.objects.exists())
        p=self.data();p['expiration']='2000-01-01'
        self.client.post(url,p);self.assertFalse(InventoryLog.objects.exists())
