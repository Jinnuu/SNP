"""Regression tests for exhibition-quality polish: quantity display and demo seed."""
import io
import re
import uuid
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import SimpleTestCase, TestCase

from inventory.models import Ingredient, InventoryLog
from meals.models import DietPlan
from procurement.models import ProcurementPlan
from procurement.templatetags.qty_tags import qty
from procurement.workflow import current_stock, save_headcount

TARGET = "2026-11-20"
SIX_DECIMALS = re.compile(r"\d+\.\d{6}\b")


def visible_six_decimals(html):
    """Six-decimal numbers a user can see: body text and input values (not step/min attrs)."""
    text = re.sub(r"<[^>]+>", " ", html)
    values = " ".join(re.findall(r'value="([^"]*)"', html))
    return SIX_DECIMALS.findall(text + " " + values)


class QtyFilterTests(SimpleTestCase):
    def test_trims_only_meaningless_zeros(self):
        cases = {
            Decimal("32.500000"): "32.5", "7.000000": "7", Decimal("0.100000"): "0.1",
            "1.625000": "1.625", Decimal("10.833333"): "10.833333", 0: "0",
            Decimal("-0.000000"): "0", Decimal("100"): "100", 2.5: "2.5",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(qty(value), expected)

    def test_non_numeric_input_is_returned_unchanged(self):
        for value in (None, "", "미확정", "abc", "NaN", Decimal("Infinity")):
            with self.subTest(value=value):
                self.assertEqual(qty(value), value)


class ExhibitionSeedTests(TestCase):
    def seed(self):
        if connection.vendor != 'sqlite':
            self.skipTest('This demo command intentionally supports throwaway SQLite only; refusal is tested on every backend.')
        out = io.StringIO()
        # The command only runs against throwaway /tmp SQLite files; the test DB is
        # in-memory SQLite, so present it as one without touching any real database.
        with patch.dict(connection.settings_dict, {"NAME": "/tmp/snp-seed-test.sqlite3"}):
            call_command("seed_exhibition_demo", date=TARGET, stdout=out)
        return out.getvalue()

    def test_refuses_non_isolated_database(self):
        with self.assertRaises(CommandError):
            call_command("seed_exhibition_demo", date=TARGET, stdout=io.StringIO())
        self.assertFalse(Ingredient.objects.exists())

    def test_seed_is_idempotent_and_does_not_overwrite_account(self):
        first = self.seed()
        self.assertIn("비밀번호:", first)
        user = get_user_model().objects.get(username="demo_dietitian")
        password_hash = user.password
        counts = (Ingredient.objects.count(), InventoryLog.objects.count(), DietPlan.objects.count())
        second = self.seed()
        self.assertNotIn("비밀번호:", second)
        user.refresh_from_db()
        self.assertEqual(user.password, password_hash)
        self.assertEqual(counts, (Ingredient.objects.count(), InventoryLog.objects.count(), DietPlan.objects.count()))
        self.assertEqual(counts, (3, 1, 1))
        self.assertTrue(get_user_model().objects.get(username="demo_ganada").has_usable_password() is False)

    def test_opening_stock_is_usable_by_same_day_deduction(self):
        """Regression: opening lot dated after 'now' made FIFO reject the deduction."""
        self.seed()
        rice = Ingredient.objects.get(name="쌀")
        self.assertEqual(current_stock(rice), Decimal("50"))
        log = rice.inventorylog_set.get()
        from django.utils import timezone
        self.assertLess(log.transaction_date, timezone.now())

    def test_demo_flow_screens_show_clean_numbers_and_korean_status(self):
        self.seed()
        user = get_user_model().objects.get(username="demo_dietitian")
        plan = DietPlan.objects.get(target_date=TARGET, meal_type="석식")
        save_headcount(plan.pk, 330, 325)
        self.client.force_login(user)
        key = uuid.uuid4()
        response = self.client.post("/procurement/workflow/preview/", {
            "start_date": TARGET, "end_date": TARGET, "days": ["4"], "request_key": str(key), "save": "1"})
        self.assertEqual(response.status_code, 302)
        saved = ProcurementPlan.objects.get()
        page = self.client.get(f"/procurement/workflow/plans/{saved.pk}/")
        html = page.content.decode()
        self.assertEqual(self.client.post(f"/procurement/workflow/plans/{saved.pk}/", {}).status_code, 302)
        html = self.client.get(f"/procurement/workflow/plans/{saved.pk}/").content.decode()
        self.assertEqual(visible_six_decimals(html), [])
        self.assertIn("발주 완료", html)
        self.assertNotIn(" ordered", html)
        self.assertIn(f"<title>발주예정서 #{saved.pk}</title>", html)
        # 325 persons x 0.1 kg = 32.5 kg -> 6.5 cans rounds up to 7, tofu 10.83 -> 11 packs.
        self.assertIn("32.5", html)
        for page_url in ("/procurement/workflow/inspections/", "/procurement/workflow/ledger/",
                         "/procurement/workflow/recipes/"):
            body = self.client.get(page_url).content.decode()
            self.assertEqual(visible_six_decimals(body), [], page_url)
