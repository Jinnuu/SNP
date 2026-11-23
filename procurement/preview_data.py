"""Explicit, audited Preview-only data preparation. Never a production seed."""
import hashlib
import json
import uuid
from collections import Counter
from datetime import date,datetime,time,timedelta
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection,transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import User,AccessAudit
from accounts.access_service import policy_lock,audit
from accounts.rbac import can
from .portal_services import verified_membership
from inventory.models import Ingredient,SupplySpecification,InventoryLog,StockLot,StockAllocation
from meals.models import Menu,Recipe,DietPlan
from forecasting.models import MealForecast


def guard():
    db=connection.settings_dict
    live=(getattr(settings,'SNP_UI_PREVIEW',False) and db['NAME']=='snp_ui_preview' and db['HOST']=='db')
    rehearsal=getattr(settings,'SNP_EXHIBITION_REHEARSAL',False) and (db.get('HOST')=='auth-db' or db['ENGINE']=='django.db.backends.sqlite3')
    if not(live or rehearsal):raise ValidationError('명시적인 Preview 또는 격리 복원 DB에서만 실행할 수 있습니다.')


def actors(nutrition='nutrition_admin',supplier='procurement_admin'):
    actor=User.objects.get(username=nutrition)
    if not can(actor,'inventory.write') or not can(actor,'meals.write'):raise ValidationError('영양사 업무 권한이 필요합니다.')
    login=User.objects.get(username=supplier)
    company=verified_membership(login).supplier
    if not company or not company.user_id or not company.user.is_active:raise ValidationError('확인된 발주용 업체 계정이 필요합니다.')
    return actor,company.user


def fixture(path):
    raw=Path(path).read_bytes()
    if len(raw)>32*1024*1024:raise ValidationError('파일은32MB 이하여야 합니다.')
    rows=json.loads(raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'))
    if not isinstance(rows,list):raise ValidationError('Django fixture 목록이 필요합니다.')
    return rows,hashlib.sha256(raw).hexdigest()


@transaction.atomic
def import_masters(ingredient_path,shared_path,nutrition='nutrition_admin',supplier='procurement_admin'):
    guard();policy_lock();actor,vendor=actors(nutrition,supplier)
    ir,ih=fixture(ingredient_path);sr,sh=fixture(shared_path)
    digest=hashlib.sha256(('shared-masters-v1:'+ih+sh).encode()).hexdigest()
    previous=AccessAudit.objects.filter(action='shared.masters_imported',after__digest=digest).first()
    if previous:return dict(previous.after,repeated=True)
    counts=Counter();ingredients={};menus={};new_menus=set();pending={}
    for row in ir:
        if row.get('model')!='inventory.ingredient':continue
        fields=row['fields'];name=str(fields['name']).strip();unit=str(fields['unit']).strip();spec=fields.get('spec') or ''
        matches=Ingredient.objects.select_for_update().filter(name=name,unit=unit)
        matches=matches.filter(Q(spec='')|Q(spec__isnull=True)) if not spec else matches.filter(spec=spec)
        existing=list(matches)
        if len(existing)>1:counts['ambiguous_ingredients_skipped']+=1;continue
        if existing:ing=existing[0];counts['ingredients_reused']+=1
        else:
            allowed={f.name for f in Ingredient._meta.fields}-{'id','supplier'}
            data={k:v for k,v in fields.items() if k in allowed};data.update(name=name,unit=unit,spec=spec,supplier=vendor)
            ing=Ingredient.objects.create(**data);counts['ingredients_created']+=1
        ingredients[row['pk']]=ing.pk
    for row in sr:
        if row.get('model')!='meals.menu':continue
        fields=row['fields'];existing=list(Menu.objects.filter(name=fields['name']))
        if len(existing)>1:counts['ambiguous_menus_skipped']+=1;continue
        if existing:menu=existing[0];counts['menus_reused']+=1
        else:
            menu=Menu.objects.create(name=fields['name'],category=fields.get('category'),cooking_notes=fields.get('cooking_notes') or '')
            new_menus.add(menu.pk);counts['menus_created']+=1
        menus[row['pk']]=menu.pk
    for row in sr:
        if row.get('model')!='meals.recipe':continue
        f=row['fields'];menu_id=menus.get(f['menu']);ing_id=ingredients.get(f['ingredient'])
        if not menu_id or not ing_id:counts['unresolved_recipes_skipped']+=1;continue
        # Existing menus/issued historical documents are not silently expanded.
        if menu_id not in new_menus:counts['existing_menu_recipes_preserved']+=1;continue
        raw=f.get('required_amount');unit=f.get('unit') or '';amount=None
        try:
            n=Decimal(str(raw))
            if unit and n.is_finite() and n.as_tuple().exponent >= -6 and 0<n<=Decimal('99999999.999999'):
                from .workflow import convert
                convert(n,unit,Ingredient.objects.get(pk=ing_id).unit);amount=n
        except (ValueError,ArithmeticError,ValidationError):pass
        recipe,created=Recipe.objects.get_or_create(menu_id=menu_id,ingredient_id=ing_id,defaults={'required_amount':amount,'unit':unit})
        counts['recipes_created' if created else 'duplicate_recipes_preserved']+=1
        if created and amount is None:
            counts['recipes_pending_unit_or_amount']+=1
            pending[str(recipe.pk)]={'source_pk':row['pk'],'source_amount':raw,'source_unit':f.get('unit')}
    result={'digest':digest,'counts':dict(counts),'ingredient_mapping':ingredients,'menu_mapping':menus,'pending_source_quantities':pending,'canonical_supplier_user':vendor.pk,'excluded':'식단·예측·발주·검수·재고 이력은 가져오지 않음'}
    audit(actor,None,'shared.masters_imported',after=result)
    return result

# Explicit training examples; these are not validated institutional recipes.
EXAMPLES={
 '차조밥':[('쌀','.09'),('차조','.01')],
 '돈등뼈감자탕':[('돈등뼈','.14'),('감자','.04'),('대파','.006'),('된장','.008')],
 '갈치조림':[('갈치','.10'),('무','.04'),('양파','.015')],
 '소시지케첩볶음':[('소시지','.06'),('양파','.02'),('토마토케첩','.012')],
 '어묵볶음':[('어묵','.05'),('양파','.015')],
 '훈제오리볶음밥':[('쌀','.09'),('훈제오리','.055'),('당근','.015'),('양파','.02')],
 '김치전':[('배추김치','.05'),('밀가루','.035'),('양파','.01')],
 '초콜릿맛아이스크림':[('초콜릿아이스크림','.075')],
}


@transaction.atomic
def prepare_exhibition(anchor,nutrition='nutrition_admin',supplier='procurement_admin'):
    guard();policy_lock();actor,vendor=actors(nutrition,supplier)
    tag='exhibition-ready-v1-'+str(anchor)
    previous=AccessAudit.objects.filter(action='preview.exhibition_prepared',after__batch=tag).first()
    if previous:return dict(previous.after,repeated=True)
    counts=Counter();changes=[]
    plans=list(DietPlan.objects.select_for_update().filter(target_date__year=anchor.year,target_date__month=anchor.month).prefetch_related('diet_menus__menu'))
    used_menu_ids={dm.menu_id for p in plans for dm in p.diet_menus.all()}
    for name,rows in EXAMPLES.items():
        for menu in Menu.objects.filter(pk__in=used_menu_ids,name=name):
            if menu.recipes.exists() or DietPlan.objects.filter(diet_menus__menu=menu,is_served=True).exists():continue
            for ing_name,portion in rows:
                candidates=list(Ingredient.objects.filter(name=ing_name,unit='kg').order_by('pk'))
                ing=next((i for i in candidates if 'november-photo-' in (i.description or '')),None) or (candidates[0] if len(candidates)==1 else None)
                if ing is None:
                    ing=Ingredient.objects.create(name=ing_name,unit='kg',safe_stock_level=0,supplier=vendor,category='전시 기준정보',description=tag+' 교육용 레시피·규격, 실제 제품 검증 아님')
                Recipe.objects.create(menu=menu,ingredient=ing,unit='kg',required_amount=Decimal(portion));counts['example_recipe_lines_created']+=1
            menu.cooking_notes=(menu.cooking_notes or '')+'\n'+tag+' 교육용 배합 예시 (영양·알레르기 검증 자료 아님)';menu.save(update_fields=['cooking_notes'])
    referenced=Ingredient.objects.filter(used_in_recipes__menu_id__in=used_menu_ids).distinct()
    for ing in referenced:
        if ing.supplier_id is None:
            changes.append({'ingredient':ing.pk,'supplier_before':None,'supplier_after':vendor.pk})
            ing.supplier=vendor;ing.save(update_fields=['supplier']);counts['missing_supplier_assigned']+=1
        if SupplySpecification.objects.filter(ingredient=ing,supplier_id=ing.supplier_id).exists():continue
        u=ing.unit.lower()
        if u in ('kg','g'):base_unit='kg';order_unit='kg';increment=Decimal('.1')
        elif u in ('l','ml'):base_unit='L';order_unit='L';increment=Decimal('.1')
        elif u in ('개','ea'):base_unit=ing.unit;order_unit='개';increment=Decimal('1')
        else:counts['unsupported_unit_specs_skipped']+=1;continue
        SupplySpecification.objects.create(ingredient=ing,supplier_id=ing.supplier_id,label=f'전시 단위 거래: 1{base_unit}/{order_unit} (실제 납품규격 확인 필요)',base_quantity=1,base_unit=base_unit,order_unit=order_unit,order_increment=increment,unit_price=max(1000,ing.unit_price or 0));counts['example_supply_specs_created']+=1
    meal_index={'조식':0,'중식':1,'석식':2}
    for plan in plans:
        if plan.final_headcount is None and not plan.is_served:
            count=plan.headcount or [180,320,260][meal_index.get(plan.meal_type,1)]
            from .workflow import save_headcount
            save_headcount(plan.pk,count,count);plan.refresh_from_db();counts['pending_headcounts_confirmed']+=1
        if plan.target_date>=anchor or plan.final_headcount is None:continue
        f=MealForecast.objects.filter(diet_plan=plan).first()
        if f and f.actual_count is not None:continue
        actual=max(0,plan.final_headcount-(plan.target_date.day%7)) if plan.final_headcount else 0
        if not f:f=MealForecast(diet_plan=plan,predicted_count=plan.final_headcount)
        f.actual_count=actual;ref=dict(f.reference_data) if isinstance(f.reference_data,dict) else {}
        ref.update(actual_source='exhibition_synthetic',batch=tag,entered_by=actor.pk,entered_at=timezone.now().isoformat())
        f.reference_data=ref;f.save();counts['synthetic_past_actual_counts_added']+=1
    # Add a modest, explicitly synthetic reserve only for stable dry goods.
    for name,target in [('쌀',Decimal(60)),('현미',Decimal(25)),('양파',Decimal(15)),('당근',Decimal(8)),('밀가루',Decimal(10))]:
        ing=next((i for i in referenced.filter(name=name,unit='kg') if 'november-photo-' in (i.description or '')),None)
        if not ing:continue
        from .workflow import current_stock,record_inventory
        extra=max(Decimal(0),target-current_stock(ing))
        if extra:
            record_inventory(ing.pk,'입고',extra,actor,uuid.uuid5(uuid.NAMESPACE_URL,tag+':'+str(ing.pk)),timezone.make_aware(datetime.combine(anchor,time(8))),expiration=anchor+timedelta(days=21),notes=tag+' 합성 선입고 (실제 납품 아님)');counts['synthetic_stock_topups']+=1
    result={'batch':tag,'counts':dict(counts),'supplier_changes':changes,'canonical_supplier_user':vendor.pk,'synthetic':True,'existing_accounts_changed':False}
    audit(actor,None,'preview.exhibition_prepared',after=result)
    return result
