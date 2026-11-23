"""Synthetic, idempotent demo data for the capstone exhibition walkthrough.

Creates only clearly fictional records (suppliers, ingredients, menus, one dinner
plan, a reference prediction and opening rice stock). It never deletes or resets
anything and refuses to run against a database that is not a throwaway SQLite file
under /tmp, so it cannot touch the preview/production databases.

    DJANGO_SETTINGS_MODULE=config.test_settings \
      python manage.py seed_exhibition_demo --date 2026-11-20

Demo flow (matches docs/presentation/08_final_demo_scenario.md):
    headcount -> requirement preview -> purchase plan/order -> inspection
    -> stock ledger -> cooking instruction.
"""
import os
import secrets
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from forecasting.models import AttendancePrediction
from inventory.models import Ingredient, IngredientCategory, InventoryLog, SupplySpecification
from meals.models import DietMenu, DietPlan, Menu, Recipe
from procurement import workflow

DEMO_TAG = "[시연용 가상 데이터]"

# name, category, unit, unit price per kg (fictional), supplier key, spec label, pack size kg, pack unit, price per pack
INGREDIENTS = [
    ("참치", "수산물", "kg", 9000, "ganada", "5kg/캔", Decimal("5"), "캔", Decimal("45000")),
    ("쌀", "곡류", "kg", 2600, "ganada", "20kg/포대", Decimal("20"), "포대", Decimal("52000")),
    ("두부", "두류", "kg", 3000, "daon", "3kg/판", Decimal("3"), "판", Decimal("9000")),
]
SUPPLIERS = {
    "ganada": ("demo_ganada", "가나유통(가상)"),
    "daon": ("demo_daon", "다온식품(가상)"),
}
# menu name, category, [(ingredient, kg per person)]
MENUS = [
    ("참치비빔밥", "밥", [("참치", Decimal("0.100")), ("쌀", Decimal("0.100"))]),
    ("두부구이", "반찬", [("두부", Decimal("0.100"))]),
]


class Command(BaseCommand):
    help = "시연용 가상 데이터를 격리된 임시 SQLite DB에만 생성한다(비파괴·멱등)."

    def add_arguments(self, parser):
        parser.add_argument("--date", default=None, help="시연 식단일 YYYY-MM-DD (기본: 오늘)")
        parser.add_argument("--password-env", default="SNP_DEMO_PASSWORD",
                            help="영양사 시연 계정 비밀번호를 읽을 환경변수. 없으면 무작위 생성 후 한 번만 출력")

    def handle(self, *args, **opts):
        db = connection.settings_dict
        if db["ENGINE"] != "django.db.backends.sqlite3" or not str(db["NAME"]).startswith("/tmp/"):
            raise CommandError("격리된 /tmp SQLite DB에서만 실행할 수 있습니다. 기존 DB에는 시드하지 않습니다.")
        target = date.fromisoformat(opts["date"]) if opts["date"] else date.today()

        User = get_user_model()
        password = os.environ.get(opts["password_env"]) or secrets.token_urlsafe(9)
        generated = not os.environ.get(opts["password_env"])
        with transaction.atomic():
            dietitian, created = User.objects.get_or_create(
                username="demo_dietitian",
                defaults=dict(name="시연 영양사(가상)", role="NUTRITIONIST", is_active=True, account_state="ACTIVE"),
            )
            if created:
                dietitian.set_password(password)
                dietitian.save()
            suppliers = {}
            for key, (username, label) in SUPPLIERS.items():
                suppliers[key], new = User.objects.get_or_create(
                    username=username,
                    defaults=dict(name=label, role="SUPPLIER", is_active=True, account_state="ACTIVE"),
                )
                if new:
                    suppliers[key].set_unusable_password()
                    suppliers[key].save()

            ingredients = {}
            for name, category, unit, price, skey, label, size, pack_unit, pack_price in INGREDIENTS:
                IngredientCategory.objects.get_or_create(name=category)
                ing, _ = Ingredient.objects.get_or_create(
                    name=name,
                    defaults=dict(unit=unit, unit_price=price, safe_stock_level=Decimal("0"), category=category,
                                  supplier=suppliers[skey], description=DEMO_TAG),
                )
                SupplySpecification.objects.get_or_create(
                    ingredient=ing, supplier=suppliers[skey],
                    defaults=dict(label=label, base_quantity=size, base_unit="kg", order_unit=pack_unit,
                                  order_increment=Decimal("1"), unit_price=pack_price),
                )
                ingredients[name] = ing

            menus = {}
            for mname, category, recipe in MENUS:
                menu, _ = Menu.objects.get_or_create(name=mname, defaults=dict(category=category))
                for iname, per_person in recipe:
                    Recipe.objects.get_or_create(
                        menu=menu, ingredient=ingredients[iname],
                        defaults=dict(unit="kg", required_amount=per_person),
                    )
                menus[mname] = menu

            plan, _ = DietPlan.objects.get_or_create(
                target_date=target, meal_type="석식",
                defaults=dict(headcount=0, is_confirmed=False, is_served=False),
            )
            for menu in menus.values():
                DietMenu.objects.get_or_create(diet_plan=plan, menu=menu)

            AttendancePrediction.objects.get_or_create(
                prediction_date=target, meal_type="dinner",
                defaults=dict(predicted_count=320, model_name="시연용 참고값(가상, 실제 모델 출력 아님)",
                              input_features={"note": DEMO_TAG}),
            )

            rice = ingredients["쌀"]
            if not InventoryLog.objects.filter(ingredient=rice).exists():
                # Ledger/FIFO use real clock time: opening stock must predate any usage
                # the demo records today, even when the demo meal date is in the future.
                when = timezone.now() - timedelta(days=1)
                workflow.record_inventory(
                    rice.pk, "입고", Decimal("50"), dietitian, uuid.uuid4(), when,
                    expiration=max(target, date.today()) + timedelta(days=180), notes=f"{DEMO_TAG} 기초 재고",
                )

        self.stdout.write(self.style.SUCCESS(f"시연 데이터 준비 완료 (식단일 {target}, 석식 DietPlan id={plan.pk})"))
        self.stdout.write(f"영양사 계정: demo_dietitian  (공급업체 계정 2개는 로그인 불가 상태)")
        if created:
            self.stdout.write("비밀번호: " + (password if generated else f"(환경변수 {opts['password_env']} 값)"))
        else:
            self.stdout.write("영양사 계정이 이미 있어 비밀번호는 변경하지 않았습니다.")
