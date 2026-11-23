"""Reference formats are inputs, never supplier seed data."""
from datetime import date
from io import BytesIO
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook
from accounts.models import User
from inventory.models import Ingredient
from procurement.models import Supplier, PurchaseOrder, OrderItem


class ReferenceDocumentTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ref-dietitian', role='NUTRITIONIST')
        self.vendor = User.objects.create_user(username='ref-vendor', role='SUPPLIER', name='가나다 업체')
        self.client.force_login(self.user)
        self.ingredient = Ingredient.objects.create(name='감자', unit='kg', safe_stock_level=0)

    def item(self, day, **kwargs):
        order = PurchaseOrder.objects.create(supplier=self.vendor)
        return OrderItem.objects.create(purchase_order=order, ingredient=self.ingredient,
            target_date=day, required_qty=2, missing_qty=2, estimated_price=6000,
            order_unit_price=3000, spec_snapshot='1kg/kg', **kwargs)

    def test_inspection_date_filter_does_not_leak_other_days_from_same_order(self):
        first = self.item(date(2026,11,23))
        other = OrderItem.objects.create(purchase_order=first.purchase_order, ingredient=self.ingredient,
            target_date=date(2026,11,24), required_qty=1, missing_qty=1, estimated_price=100, order_unit_price=100)
        response = self.client.get(reverse('procurement:workflow_inspections'), {'date':'2026-11-23'})
        self.assertEqual([x['item'].pk for x in response.context['inspection_rows']], [first.pk])

    def test_supplier_xlsx_uses_reference_headers_and_current_registry(self):
        Supplier.objects.create(name='검증 업체', category='농산물', business_items='채소')
        response = self.client.get(reverse('procurement:supplier_list'), {'format':'xlsx', 'q':'검증'})
        self.assertEqual(response.status_code,200)
        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual([sheet.cell(2,c).value for c in range(1,8)], ['구분','상호명','거래품목','전화번호','팩스','핸드폰','비고'])
        self.assertEqual(sheet['B3'].value,'검증 업체')
        self.assertEqual(Supplier.objects.count(),1)
        self.assertEqual(sheet.page_setup.orientation,'portrait')

    def test_supplier_excel_text_cannot_become_formula(self):
        Supplier.objects.create(name='=HYPERLINK("https://example.invalid")', category='기타')
        r = self.client.get(reverse('procurement:supplier_list'), {'format':'xlsx'})
        sheet = load_workbook(BytesIO(r.content)).active
        self.assertEqual(sheet['B3'].data_type, 's')

    def test_inspection_xlsx_reference_columns_preserve_recorded_amount(self):
        self.item(date(2026,11,23))
        response = self.client.get(reverse('procurement:doc_inspection_log'),
            {'date':'2026-11-23','format':'xlsx'})
        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(sheet['A4'].value,'급식물품 검수일지')
        self.assertEqual([sheet.cell(7,c).value for c in range(1,7)],['품목','품명','단위','수량','단가','금액'])
        self.assertEqual([sheet.cell(8,c).value for c in range(7,13)],['수량','신선도','유통기간','온도','반품 및 교환','비고'])
        self.assertEqual(sheet['B10'].value,'감자')
        self.assertEqual(sheet['D10'].value,2)
        self.assertEqual(sheet['E10'].value,3000)
        self.assertEqual(sheet['F10'].value,6000)
        self.assertIsNone(sheet['H10'].value)  # No fabricated freshness rating.
        self.assertEqual(sheet.page_setup.orientation,'portrait')
        self.assertEqual(OrderItem.objects.count(),1)

    def test_supplier_cannot_download_internal_registry_or_inspection(self):
        self.client.force_login(self.vendor)
        for name in ['procurement:supplier_list','procurement:doc_inspection_log']:
            self.assertEqual(self.client.get(reverse(name),{'format':'xlsx'}).status_code,403)
