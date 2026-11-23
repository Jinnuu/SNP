"""Prepare additive shared fixtures without changing accounts or existing rows."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
from django.apps import apps
from django.db.models import Max
from accounts.models import User
from accounts.rbac import can

ALLOWED = {'inventory.ingredient', 'meals.menu', 'meals.recipe', 'meals.dietplan',
    'meals.dietmenu', 'procurement.supplier', 'procurement.purchaseorder',
    'procurement.orderitem', 'procurement.procurementplan', 'procurement.procurementplanline',
    'forecasting.mealforecast', 'forecasting.attendanceprediction'}


def prepare_shared_fixture(paths, nutrition_username, supplier_username, *, keep_existing_meals=False):
    nutrition = User.objects.get(username=nutrition_username)
    supplier = User.objects.get(username=supplier_username)
    if not nutrition.is_active or not can(nutrition, 'meals.write'):
        raise ValueError('활성 영양사 업무 관리자를 지정하세요.')
    if not supplier.is_active or supplier.role != 'SUPPLIER' or not can(supplier, 'portal.read'):
        raise ValueError('활성 공급업체 업무 관리자를 지정하세요.')
    rows, digests = [], []
    for path in paths:
        raw = Path(path).read_bytes()
        digests.append(hashlib.sha256(raw).hexdigest())
        data = json.loads(raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'))
        if not isinstance(data, list):
            raise ValueError('Django fixture 목록이 필요합니다.')
        rows.extend(data)
    rows = copy.deepcopy(rows)
    keys = [(row['model'], row['pk']) for row in rows]
    if len(keys) != len(set(keys)) or any(label not in ALLOWED for label, _ in keys):
        raise ValueError('중복 PK 또는 허용되지 않은 모델입니다.')
    skipped, existing_meals = [], {}
    if keep_existing_meals:
        for row in rows:
            if row['model'] == 'meals.dietplan':
                fields = row['fields']
                existing = apps.get_model('meals.DietPlan').objects.filter(target_date=fields['target_date'], meal_type=fields['meal_type']).first()
                if existing:
                    existing_meals[row['pk']] = existing.pk
        kept = []
        for row in rows:
            plan_id = row['pk'] if row['model'] == 'meals.dietplan' else row['fields'].get('diet_plan')
            if row['model'] in {'meals.dietplan','meals.dietmenu','forecasting.mealforecast'} and plan_id in existing_meals:
                skipped.append({'model':row['model'],'source_pk':row['pk'],'reason':'기존 날짜·끼니와 해당 메뉴/식수 보존'})
            else:
                kept.append(row)
        rows = kept
        keys = [(row['model'], row['pk']) for row in rows]
    mapping, counters = {('meals.dietplan', old): new for old,new in existing_meals.items()}, {}
    for label, pk in keys:
        if label not in counters:
            counters[label] = apps.get_model(label).objects.aggregate(m=Max('pk'))['m'] or 0
        counters[label] += 1
        mapping[(label, pk)] = counters[label]
    provenance, collisions = [], []
    for row in rows:
        label, old_pk = row['model'], row['pk']
        model = apps.get_model(label)
        row['pk'] = mapping[(label, old_pk)]
        for name, value in list(row['fields'].items()):
            field = model._meta.get_field(name)
            if value is None and not field.null and field.blank and field.get_internal_type() in ('CharField', 'TextField'):
                row['fields'][name] = ''
            if not (field.many_to_one or field.one_to_one) or value is None:
                continue
            target = field.related_model._meta.label_lower
            if target == 'accounts.user':
                provenance.append({'model': label, 'source_pk': old_pk, 'field': name, 'source_user': value})
                # Preserve seven historical company profiles, without violating the
                # one-account/one-profile relation. Orders use the canonical admin.
                row['fields'][name] = (None if label == 'procurement.supplier' else
                    nutrition.pk if name == 'created_by' else supplier.pk)
            else:
                if (target, value) not in mapping:
                    raise ValueError(f'파일 내부 참조 누락: {label}.{name} -> {target}:{value}')
                row['fields'][name] = mapping[(target, value)]
        if label == 'procurement.purchaseorder':
            row['fields']['needs_review'] = True
        if label == 'meals.dietplan':
            f = row['fields']
            if model.objects.filter(target_date=f['target_date'], meal_type=f['meal_type']).exists():
                collisions.append({'date': f['target_date'], 'meal': f['meal_type'], 'source_pk': old_pk})
        if label == 'procurement.procurementplan':
            meal_ids = row['fields'].get('meal_ids') or []
            if any(('meals.dietplan', pk) not in mapping for pk in meal_ids):
                raise ValueError('발주계획 meal_ids의 원본 식단 참조가 누락됐습니다.')
            row['fields']['meal_ids'] = [mapping[('meals.dietplan', pk)] for pk in meal_ids]
            # Source fingerprints/details are historical snapshots, not a current
            # authorization to dispatch orders against the target database.
            row['fields']['needs_review'] = True
            if model.objects.filter(request_key=row['fields'].get('request_key')).exists():
                collisions.append({'model': label, 'source_pk': old_pk, 'reason': 'request_key exists'})
    report = {'source_sha256': digests, 'counts': dict(Counter(r['model'] for r in rows)),
        'nutrition_user': nutrition.username, 'supplier_user': supplier.username,
        'source_user_references': provenance,
        'pk_mapping': {f'{label}:{old}': new for (label, old), new in mapping.items()},
        'conflicts': collisions, 'skipped_existing_meals': skipped, 'keep_existing_meals': keep_existing_meals, 'ready_for_isolated_load': not collisions,
        'scope': '기존 역할/조직 권한 유지; 새 권한 또는 타 업체 접근 권한 부여 없음',
        'supplier_profiles': '원본 업체 이력은 user=NULL로 보존; 주문/식재료는 지정 공급업체 관리자 연결'}
    return rows, report
