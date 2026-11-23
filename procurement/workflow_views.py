from .money import recorded_amount, accepted_amount
import calendar
import uuid
from collections import defaultdict
from datetime import date, timedelta, datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum, Q, Max, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from forecasting.models import AttendancePrediction
from inventory.models import Ingredient, IngredientCategory, InventoryLog, SupplySpecification, StockLot
from meals.models import DietPlan, Menu, Recipe
from accounts.supplier_identity import eligible_order_accounts
from accounts.access_service import protect_supplier_target, supplier_account_change
from .templatetags.qty_tags import qty
from .models import ProcurementPlan, GoodsInspection, PurchaseOrder, OrderItem, DeliveryReceipt
from .workflow import (build_preview, create_plan, confirm_orders, inspect_item, record_inventory,
                       save_headcount, invalidate_plans, current_stock)
from .workflow_forms import (DailyHeadcountForm, ordered_diet_plans, HeadcountForm, PreviewForm, SpecificationForm, SupplierForm,
                             CategoryForm, InspectionForm, TransactionForm, RecipeDetailForm)


def _errors(form, exc):
    for error in exc.messages:
        form.add_error(None,error)


@login_required
@require_http_methods(['GET', 'POST'])
def hub(request):
    # Preserve old integrations/bookmarks: POST still reaches the original service.
    if request.method == 'POST':
        return headcounts(request)
    from .tutorial import steps_for
    return render(request, 'workflow/tutorial.html', {
        'steps': steps_for(request.user),
        'progress_key': f'snp.guide.nutritionist.v1.{request.user.pk}',
    })


@login_required
@require_http_methods(['GET', 'POST'])
def headcounts(request):
    from django.urls import reverse
    from .workflow import confirm_daily_headcounts
    selected_date=request.GET.get('date','')
    selected_meal=request.GET.get('meal_type','')
    invalid=False
    try:
        day=date.fromisoformat(request.POST.get('day','')) if request.method=='POST' and request.POST.get('action')=='confirm_day' else date.fromisoformat(selected_date) if selected_date else timezone.localdate()
        if selected_meal and selected_meal not in ['조식','중식','석식','기타']:raise ValueError()
    except ValueError:
        messages.error(request,'날짜와 식사 구분을 확인하세요.')
        day=timezone.localdate();invalid=True
    plans=ordered_diet_plans()
    if selected_date:plans=plans.filter(target_date=day)
    if selected_meal:plans=plans.filter(meal_type=selected_meal)
    if invalid:plans=plans.none()
    displayed=list(plans.order_by('-target_date','_meal_order','pk')[:90])
    predictions={(p.prediction_date,p.meal_type):p for p in AttendancePrediction.objects.current().filter(prediction_date__in={p.target_date for p in displayed})}
    mealkeys={'조식':'breakfast','중식':'lunch','석식':'dinner'}
    rows=[{'plan':p,'prediction':predictions.get((p.target_date,mealkeys.get(p.meal_type)))}for p in displayed]
    initial={};suggestion=None
    selected=plans.filter(pk=request.GET.get('plan')).first() if request.GET.get('plan','').isdigit() else None
    selected=selected or (displayed[0]if displayed else None)
    if selected:
        suggestion=AttendancePrediction.objects.current().filter(prediction_date=selected.target_date,meal_type=mealkeys.get(selected.meal_type)).first()
        initial={'plan':selected.pk,'manual':suggestion.predicted_count if suggestion else selected.headcount,'final':selected.final_headcount}
    daily_plans=list(ordered_diet_plans().filter(target_date=day).order_by('_meal_order','pk')) if not invalid else []
    daily_post=request.method=='POST'and request.POST.get('action')=='confirm_day'
    day_predictions = {p.meal_type: p.predicted_count for p in AttendancePrediction.objects.current().filter(prediction_date=day)}
    proposals = {p.pk: day_predictions[mealkeys[p.meal_type]] for p in daily_plans if mealkeys.get(p.meal_type) in day_predictions and (request.GET.get('use_ai') == '1' or (p.final_headcount is None and p.headcount == 0))}
    day_form=DailyHeadcountForm(request.POST if daily_post else None,plans=daily_plans,day=day,proposals=proposals)
    headcount=HeadcountForm(request.POST if request.method=='POST'and not daily_post else None,initial=initial)
    if daily_post and not invalid and day_form.is_valid():
        values={p.pk:(day_form.cleaned_data[f'manual_{p.pk}'],day_form.cleaned_data[f'final_{p.pk}'])for p in daily_plans}
        try:
            confirm_daily_headcounts(day_form.cleaned_data['day'],values)
            messages.success(request,'등록된 하루 식사의 최종 인원을 함께 확정했습니다. 변경된 발주예정서를 재검토하세요.')
            return redirect(reverse('procurement:workflow_headcounts')+'?date='+str(day))
        except ValidationError as exc:_errors(day_form,exc)
    elif request.method=='POST'and not daily_post and headcount.is_valid():
        data=headcount.cleaned_data
        try:
            save_headcount(data['plan'].pk,data['manual'],data['final'] if data['confirm'] else None)
            messages.success(request,'식수를 저장했습니다. 변경된 발주예정서는 다시 생성하세요.')
            return redirect('procurement:workflow_headcounts')
        except ValidationError as exc:_errors(headcount,exc)
    return render(request,'workflow/headcounts.html',{'form':headcount,'rows':rows,'day_form':day_form,'daily_date':day,'daily_plans':daily_plans,'selected_date':selected_date,'selected_meal':selected_meal,'suggestion':suggestion,'selected_plan':selected,'daily_prediction_total':sum(day_predictions[mealkeys[p.meal_type]] for p in daily_plans if mealkeys.get(p.meal_type) in day_predictions),'daily_prediction_meals':sum(mealkeys.get(p.meal_type) in day_predictions for p in daily_plans),'daily_manual_total':sum(p.headcount for p in daily_plans),'daily_final_total':sum(p.final_headcount or 0 for p in daily_plans),'daily_final_meals':sum(p.final_headcount is not None for p in daily_plans)})



@login_required
@require_GET
def saved_plans(request):
    return render(request, 'workflow/saved_plans.html', {'plans': ProcurementPlan.objects.order_by('-id')[:30]})


@login_required
def preview(request):
    today=timezone.localdate()
    form=PreviewForm(request.POST or request.GET or None,initial={'start_date':today,'end_date':today,'request_key':uuid.uuid4()})
    result=None
    if form.is_bound and form.is_valid():
        data=form.cleaned_data
        try:
            result=build_preview(data['start_date'],data['end_date'],data['days'])
            if request.method=='POST' and request.POST.get('save'):
                plan=create_plan(data['start_date'],data['end_date'],request.user,data['request_key'],data['days'])
                return redirect('procurement:workflow_plan',pk=plan.pk)
        except ValidationError as exc:
            _errors(form,exc)
    return render(request,'workflow/preview.html',{'form':form,'result':result})


@login_required
def plan_detail(request,pk):
    plan=get_object_or_404(ProcurementPlan,pk=pk)
    if request.method=='POST':
        try:
            with transaction.atomic():
                plan=ProcurementPlan.objects.select_for_update().get(pk=pk)
                for index,detail in enumerate(plan.details):
                    detail['notes']=request.POST.get(f'note_{index}',detail.get('notes',''))[:1000]
                plan.save(update_fields=['details'])
                adjustments={str(line.pk):request.POST.get(f'quantity_{line.pk}',line.package_quantity) for line in plan.lines.all()}
                orders=confirm_orders(plan.pk,request.user,adjustments)
            messages.success(request,f'업체별 구매발주서 {len(orders)}건을 생성했습니다.')
            return redirect('procurement:workflow_plan',pk=pk)
        except ValidationError as exc:
            messages.error(request,' / '.join(exc.messages))
    lines=list(plan.lines.select_related('ingredient','supplier').order_by('order_date','supplier__name','ingredient__category','ingredient__name'))
    for line in lines:
        issued=OrderItem.objects.filter(purchase_order__workflow_plan=plan,ingredient_id=line.ingredient_id,target_date=line.order_date).first()
        line.confirmed_quantity=issued.package_quantity if issued else line.package_quantity
    return render(request,'workflow/plan.html',{'plan':plan,'blank_inputs':request.GET.get('blank')=='1','lines':lines})


@login_required
def inspections(request):
    if request.method=='POST':
        from accounts.rbac import can
        from django.core.exceptions import PermissionDenied
        from django import forms
        from .workflow import inspect_selected_items
        if not can(request.user,'inspection.write'):
            raise PermissionDenied('검수 확정 권한이 없습니다.')
        expiry=forms.DateField(required=False)
        try:
            if request.POST.get('action')!='quick_bulk' or request.POST.get('confirm_full_acceptance')!='1':
                raise ValidationError('전량 납품·정상 확인 후 일괄 검수를 실행하세요.')
            expiration=expiry.clean(request.POST.get('expiration'))
            result=inspect_selected_items(request.user,request.POST.getlist('selected_items'),expiration)
            messages.success(request,f'{len(result)}개 품목 일괄 검수 완료. 전량 합격 입고를 반영했습니다.')
        except ValidationError as exc:
            messages.error(request,' / '.join(exc.messages)+' 선택 품목은 모두 저장되지 않았습니다.')
        from urllib.parse import urlencode
        from django.urls import reverse
        params={key:request.GET[key] for key in ['date','supplier'] if request.GET.get(key)}
        return redirect(reverse('procurement:workflow_inspections')+('?' + urlencode(params) if params else ''))
    items=OrderItem.objects.select_related('ingredient','inspection').annotate(last_round_inspected_at=Max('batch_lines__receipt__inspected_at'))
    orders=PurchaseOrder.objects.prefetch_related(Prefetch('items',queryset=items)).select_related('supplier','fulfillment').order_by('supplier__name','id')
    target=request.GET.get('date','')
    if target:
        try:
            selected_date=date.fromisoformat(target)
            items=items.filter(target_date=selected_date)
            orders=orders.filter(items__target_date=selected_date).distinct()
            orders=orders.prefetch_related(None).prefetch_related(Prefetch('items',queryset=items))
        except ValueError:
            messages.error(request,'검수 대상 날짜가 올바르지 않습니다.')
            orders=orders.none()
    supplier=request.GET.get('supplier','')
    if supplier:
        orders=orders.filter(supplier_id=int(supplier)) if supplier.isdigit() else orders.none()
    from .deliveries import progress
    inspection_rows=[]
    for order in orders:
        for item in order.items.all():
            item.quick_inspection_available=(not getattr(item,'inspection',None) and not item.batch_lines.exists() and not order.needs_review and order.status!='완료' and bool(item.spec_snapshot or item.ingredient.spec))
            item.delivery_progress=progress(item)
            item.latest_inspected_at=item.last_round_inspected_at or getattr(getattr(item,'inspection',None),'inspected_at',None)
            inspection_rows.append({'order':order,'item':item})
    inspection_rows.sort(key=lambda row:(row['item'].latest_inspected_at is not None,
        -(row['item'].target_date or timezone.localdate(row['order'].created_at)).toordinal(),
        row['order'].supplier.name,row['order'].pk,row['item'].pk))
    return render(request,'workflow/inspections.html',{'orders':orders,'inspection_rows':inspection_rows,'target_date':target,'selected_supplier':supplier,'suppliers':get_user_model().objects.filter(purchase_orders__isnull=False).distinct().order_by('name')})


@login_required
def inspection(request,pk):
    item=get_object_or_404(OrderItem.objects.select_related('ingredient','purchase_order__supplier'),pk=pk)
    if item.batch_lines.exists():
        return redirect('procurement:delivery_order',pk=item.purchase_order_id)
    existing=GoodsInspection.objects.filter(order_item=item).first()
    initial={'delivered':qty(item.required_qty),'accepted':qty(item.required_qty),'specification':item.spec_snapshot or item.ingredient.spec or ''}
    if existing:
        initial.update(delivered=qty(existing.delivered_qty),accepted=qty(existing.accepted_qty),specification=existing.specification,notes=existing.notes,condition=existing.condition,expiration=existing.expiration_date)
    form=InspectionForm(request.POST or None,initial=initial)
    if request.method=='POST' and form.is_valid():
        try:
            inspect_item(item.pk,request.user,**form.cleaned_data)
            messages.success(request,'합격 수량만 입고 반영했습니다.')
            return redirect('procurement:workflow_inspections')
        except ValidationError as exc:
            _errors(form,exc)
    return render(request,'workflow/form.html',{'title':f'급식물품 검수 기록 · {item.ingredient.name} ({item.ingredient.unit})','form':form,'inspection':existing,'supplier_fulfillment':getattr(item.purchase_order,'fulfillment',None),'supplier_delivery':getattr(item,'delivery_plan',None),'supplier_base_unit':item.ingredient.unit,'order_date':item.purchase_order.created_at,'requested_date':item.target_date,'inspected_at':existing.inspected_at if existing else None})


@login_required
def stock_transaction(request):
    form=TransactionForm(request.POST or None,initial={'request_key':uuid.uuid4()})
    if request.method=='POST' and form.is_valid():
        data=dict(form.cleaned_data);data['ingredient_id']=data.pop('ingredient').pk
        try:
            record_inventory(actor=request.user,**data)
            messages.success(request,'재고 거래를 저장했습니다.')
            return redirect('procurement:workflow_ledger')
        except ValidationError as exc:
            _errors(form,exc)
    from meals.release_patch_views import _build_deduct_preview
    try:
        selected_day=date.fromisoformat(request.GET.get('date') or str(timezone.localdate()))
        selected_meal=request.GET.get('meal_type','')
        if selected_meal and selected_meal not in ['조식','중식','석식']:raise ValueError()
    except ValueError:
        selected_day=timezone.localdate();selected_meal=''
        messages.error(request,'날짜와 식사 구분을 확인하세요.')
    rows,plan_rows,warnings=_build_deduct_preview(selected_day,selected_meal or None)
    return render(request,'workflow/stock_transaction.html',{'title':'식단 기반 입고·사용 등록','form':form,'target_date':selected_day,'meal_type':selected_meal,'rows':rows,'plan_rows':plan_rows,'warnings':warnings})


def _can_manage(user):
    from accounts.rbac import can
    return can(user, 'catalog.write')


@login_required
@user_passes_test(_can_manage)
def specifications(request,pk=None):
    instance=get_object_or_404(SupplySpecification,pk=pk) if pk else None
    form=SpecificationForm(request.POST or None,instance=instance)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            spec=form.save()
            Ingredient.objects.filter(pk=spec.ingredient_id).update(supplier=spec.supplier)
            invalidate_plans()
        messages.success(request,'납품규격을 저장했습니다. 기존 발주예정서를 재계산하세요.')
        return redirect('procurement:workflow_specs')
    return render(request,'workflow/master.html',{'title':'업체·납품규격 관리','form':form,'specs':SupplySpecification.objects.select_related('ingredient','supplier').order_by('supplier__name','ingredient__name')})


@login_required
@user_passes_test(_can_manage)
def suppliers(request,pk=None):
    from accounts.supplier_identity import eligible_order_accounts
    user=get_object_or_404(eligible_order_accounts().filter(role='SUPPLIER'),pk=pk) if pk else None
    if user and request.method != 'POST':
        protect_supplier_target(request.user, user)
    initial={name:getattr(user,name) for name in ['username','name','phone_number']} if user else {}
    form=SupplierForm(request.POST or None,initial=initial)
    if request.method=='POST' and form.is_valid():
        data=form.cleaned_data
        if get_user_model().objects.filter(username=data['username']).exclude(pk=user.pk if user else None).exists():
            form.add_error('username','중복된 업체 식별자입니다.')
        else:
            with supplier_account_change(request.user, user.pk if user else None) as locked:
                user=locked or get_user_model()(role='SUPPLIER')
                for key,value in data.items():setattr(user,key,value)
                if not user.pk:user.set_unusable_password()
                user.save()
            return redirect('procurement:workflow_suppliers')
    return render(request,'workflow/master.html',{'title':'업체 관리','form':form,'suppliers':eligible_order_accounts().filter(role='SUPPLIER').order_by('name')})


@login_required
@user_passes_test(_can_manage)
def categories(request):
    form=CategoryForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        data=form.cleaned_data
        with transaction.atomic():
            category,created=IngredientCategory.objects.get_or_create(name=data['name'])
            if not created and not data['ingredients'] and not data['rename_from']:
                form.add_error('name','이미 존재하는 분류입니다.')
            else:
                if data['rename_from']:
                    Ingredient.objects.filter(category=data['rename_from']).update(category=category.name)
                    IngredientCategory.objects.filter(name=data['rename_from']).exclude(pk=category.pk).delete()
                data['ingredients'].update(category=category.name)
                invalidate_plans()
                messages.success(request,'카테고리와 품목 분류를 저장했습니다.')
                return redirect('procurement:workflow_categories')
    names=sorted(set(IngredientCategory.objects.values_list('name',flat=True))|set(Ingredient.objects.exclude(category__isnull=True).exclude(category='').values_list('category',flat=True)))
    return render(request,'workflow/master.html',{'title':'식자재 카테고리·오분류 정정','form':form,'categories':names})


@login_required
def recipe_detail(request,pk=None):
    recipe=get_object_or_404(Recipe,pk=pk) if pk else None
    form=RecipeDetailForm(request.POST or None,instance=recipe)
    if request.method=='POST' and form.is_valid():
        from meals.change_policy import guard_menu_change, mark_menu_change
        try:
            with transaction.atomic():
                affected = {form.cleaned_data['menu'].pk}
                if recipe:
                    affected.add(recipe.menu_id)
                guard_menu_change(affected)
                saved=form.save()
                notes=request.POST.get('cooking_notes','')
                Menu.objects.filter(pk=saved.menu_id).update(cooking_notes=notes)
                mark_menu_change(affected)
            return redirect('procurement:workflow_recipes')
        except ValidationError as exc:
            _errors(form, exc)
    return render(request,'workflow/recipes.html',{'title':'레시피 단위·조리 정보','form':form,'recipe':recipe,'recipes':Recipe.objects.select_related('menu','ingredient').order_by('menu__name','ingredient__name')})


@login_required
def ledger(request):
    try:
        start=date.fromisoformat(request.GET.get('start_date',str(timezone.localdate()-timedelta(days=timezone.localdate().weekday()))))
        end=date.fromisoformat(request.GET.get('end_date',str(start+timedelta(days=6))))
        if end<start or (end-start).days>366:raise ValueError()
    except ValueError:
        messages.error(request,'올바른 조회 기간을 입력하세요.');start=timezone.localdate();end=start+timedelta(days=6)
    query=request.GET.get('q','').strip()
    category=request.GET.get('category','').strip()
    scope=request.GET.get('scope','activity')
    if scope not in ['activity','stock','all']:scope='activity'
    sort=request.GET.get('sort','recent')
    if sort not in ['recent','name','category']:sort='recent'
    ingredients=Ingredient.objects.select_related('supplier').all()
    if query:ingredients=ingredients.filter(Q(name__icontains=query)|Q(spec__icontains=query)|Q(supplier__name__icontains=query))
    if category:ingredients=ingredients.filter(category=category)
    def aggregate(logs):
        totals=defaultdict(lambda:defaultdict(lambda:Decimal('0')));recent={}
        for result in logs.values('ingredient_id','log_type').annotate(qty=Sum('quantity'),last=Max('transaction_date')):
            totals[result['ingredient_id']][result['log_type']]=result['qty']
            value=result['last'];old=recent.get(result['ingredient_id'])
            if value and (old is None or value>old):recent[result['ingredient_id']]=value
        return totals,recent
    opening,_=aggregate(InventoryLog.objects.filter(transaction_date__date__lt=start))
    inside,recent=aggregate(InventoryLog.objects.filter(transaction_date__date__range=(start,end)))
    ordered={}
    for result in OrderItem.objects.filter(purchase_order__created_at__date__range=(start,end)).values('ingredient_id').annotate(last=Max('purchase_order__created_at')):
        ordered[result['ingredient_id']]=result['last']
    rows=[]
    for ing in ingredients:
        before=opening[ing.pk];current=inside[ing.pk]
        initial=before['입고']-before['출고']-before['폐기']+before['조정']
        closing=initial+current['입고']-current['출고']-current['폐기']+current['조정']
        if scope=='activity' and ing.pk not in recent and ing.pk not in ordered:continue
        if scope=='stock' and closing==0:continue
        if request.GET.get('include_zero')!='1' and not any([initial,closing,*current.values()]) and ing.pk not in ordered:continue
        last=max([value for value in [recent.get(ing.pk),ordered.get(ing.pk)] if value],default=None)
        rows.append({'ingredient':ing,'opening':initial,'incoming':current['입고'],'outgoing':current['출고'],'waste':current['폐기'],'adjustment':current['조정'],'closing':closing,'warning':closing<0,'recent':last,'new_order':ing.pk in ordered})
    if sort=='recent':rows.sort(key=lambda row:(-(row['recent'].timestamp() if row['recent'] else 0),row['ingredient'].name,row['ingredient'].pk))
    else:rows.sort(key=lambda row:((row['ingredient'].category or '') if sort=='category' else '',row['ingredient'].name,row['ingredient'].pk))
    lots=StockLot.objects.select_related('incoming_log__ingredient').filter(remaining_quantity__gt=0,incoming_log__ingredient_id__in=[row['ingredient'].pk for row in rows]).order_by('incoming_log__transaction_date')
    return render(request,'workflow/ledger.html',{'rows':rows,'start':start,'end':end,'lots':lots,'q':query,'category':category,'categories':Ingredient.objects.exclude(category__isnull=True).exclude(category='').values_list('category',flat=True).distinct().order_by('category'),'scope':scope,'sort':sort,'include_zero':request.GET.get('include_zero')=='1','show_adjustment':any(row['adjustment']!=0 for row in rows)})


@login_required
def settlement(request):
    try:
        month=request.GET.get('month',timezone.localdate().strftime('%Y-%m'))
        start=datetime.strptime(month,'%Y-%m').date();end=date(start.year,start.month,calendar.monthrange(start.year,start.month)[1])
    except ValueError:
        messages.error(request,'올바른 연월을 선택하세요.');start=timezone.localdate().replace(day=1);end=date(start.year,start.month,calendar.monthrange(start.year,start.month)[1])
    rows=[]
    suppliers=get_user_model().objects.filter(Q(purchase_orders__items__target_date__range=(start,end))|Q(purchase_orders__items__inspection__inspected_at__date__range=(start,end))|Q(purchase_orders__delivery_batches__lines__receipt__inspected_at__date__range=(start,end))).distinct().order_by('name')
    selected=request.GET.get('supplier')
    if selected and selected.isdigit():suppliers=suppliers.filter(pk=int(selected))
    for supplier in suppliers:
        items=OrderItem.objects.filter(purchase_order__supplier=supplier,target_date__range=(start,end))
        inspections=GoodsInspection.objects.filter(order_item__purchase_order__supplier=supplier,inspected_at__date__range=(start,end)).select_related('order_item')
        ordered=sum((recorded_amount(item) for item in items), Decimal('0'))
        inspected_value=sum((accepted_amount(x.order_item, x.accepted_qty) for x in inspections if x.order_item.required_qty),Decimal('0'))
        receipts=DeliveryReceipt.objects.filter(line__batch__order__supplier=supplier,inspected_at__date__range=(start,end)).select_related('line__order_item')
        inspected_value+=sum((accepted_amount(x.line.order_item,x.accepted_quantity) for x in receipts),Decimal('0'))
        from .deliveries import progress
        incomplete=sum(1 for item in items if progress(item)['remaining']>0)
        rows.append({'supplier':supplier,'ordered_amount':ordered,'inspected_amount':inspected_value,'uninspected':incomplete})
    return render(request,'workflow/settlement.html',{'rows':rows,'start':start,'end':end,'suppliers':eligible_order_accounts().filter(role='SUPPLIER').order_by('name')})


@login_required
@require_http_methods(['GET','POST'])
def bulk_inspection(request, pk):
    from accounts.rbac import can
    from django.core.exceptions import PermissionDenied
    from django.http import HttpResponseBadRequest
    from .workflow import inspect_items
    if not can(request.user,'inspection.write' if request.method=='POST' else 'inspection.read'):
        raise PermissionDenied('검수 권한이 없습니다.')
    order=get_object_or_404(PurchaseOrder.objects.select_related('supplier'),pk=pk)
    selected=request.POST.getlist('selected_items') if request.method=='POST' else []
    if len(selected)>100 or len(set(selected))!=len(selected) or any(not value.isdigit() for value in selected):
        return HttpResponseBadRequest('품목 선택값을 확인하세요. 한 번에 최대100개입니다.')
    if request.method=='POST' and selected:
        items=list(order.items.filter(pk__in=selected).select_related('ingredient').order_by('pk'))
        if len(items)!=len(selected):
            return HttpResponseBadRequest('해당 발주의 품목만 선택하세요.')
    else:
        items=list(order.items.filter(inspection__isnull=True,batch_lines__isnull=True).select_related('ingredient').distinct().order_by('pk')[:100])
    rows=[];payload=[];valid=True
    for item in items:
        initial={'delivered':qty(item.required_qty),'accepted':qty(item.required_qty),'condition':'정상','specification':item.spec_snapshot or item.ingredient.spec or ''}
        form=InspectionForm(request.POST if request.method=='POST' and selected else None,prefix=f'item-{item.pk}',initial=initial)
        rows.append({'item':item,'form':form,'selected':str(item.pk) in selected})
        if request.method=='POST':
            if form.is_valid():payload.append(dict(form.cleaned_data,item_id=item.pk))
            else:valid=False
    error=''
    if request.method=='POST':
        if not selected:error='검수할 품목을 선택하세요.'
        elif valid:
            try:
                inspect_items(order.pk,request.user,payload)
                messages.success(request,f'{len(payload)}개 품목 검수 완료. 합격량만 입고 반영했습니다.')
                return redirect('procurement:workflow_inspections')
            except ValidationError as exc:error=' / '.join(exc.messages)
    return render(request,'workflow/bulk_inspection.html',{'order':order,'rows':rows,'bulk_error':error})


@login_required
@require_http_methods(['POST'])
def smart_headcounts(request):
    from accounts.rbac import can
    from django.core.exceptions import PermissionDenied
    from .workflow_forms import SmartHeadcountForm
    from urllib.parse import urlencode
    from django.urls import reverse
    if not can(request.user,'forecast.write'):raise PermissionDenied('식수 입력·확정 권한이 없습니다.')
    query={key:request.POST.get(key,'') for key in ['start_date','end_date']}
    days=request.POST.getlist('days')
    if days:query['days']=days
    redirect_url=reverse('procurement:order_from_mealplan')+'?'+urlencode(query,doseq=True)
    try:
        start=date.fromisoformat(query['start_date']);end=date.fromisoformat(query['end_date'])
        preview=build_preview(start,end,days or None)
        plans=list(DietPlan.objects.filter(pk__in=preview['meal_ids']).order_by('target_date','pk'))
        if not plans:raise ValidationError('선택한 주문일에 연결된 식단이 없습니다.')
        if request.POST.get('action')!='confirm':raise ValidationError('입력 화면이 변경되었습니다. 최종 발주 기준 인원만 확정하세요.')
        form=SmartHeadcountForm(request.POST,plans=plans,confirm=True)
        if not form.is_valid():raise ValidationError('최종 발주 기준 인원을 모두 0~1,000,000 정수로 입력하세요.')
        with transaction.atomic():
            locked=list(DietPlan.objects.select_for_update().filter(pk__in=[p.pk for p in plans]).order_by('pk'))
            changed=[]
            for plan in locked:
                final=form.cleaned_data[f'final_{plan.pk}']
                if plan.is_served:
                    if final!=plan.final_headcount:raise ValidationError('사용 완료된 식단의 인원은 변경할 수 없습니다.')
                    continue
                # Legacy expert values remain stored unchanged, even if posted by an old client.
                save_headcount(plan.pk,plan.headcount,final)
                changed.append(plan.pk)
            from accounts.access_service import audit
            audit(request.user,None,'headcount.smart_confirmed',after={'meal_ids':changed,'input_origin':'dietitian_final_confirmation','legacy_estimates_preserved':True})
        messages.success(request,'발주 기준 인원을 확정했습니다. 발주 수량을 다시 계산했습니다.')
    except (ValidationError,ValueError) as exc:
        messages.error(request,' / '.join(exc.messages) if isinstance(exc,ValidationError) else '조회 날짜를 확인하세요.')
    return redirect(redirect_url)
