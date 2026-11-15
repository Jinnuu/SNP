"""Explicit synthetic November photo data. Preview only; never a production seed."""
import django
django.setup()
import json,uuid,calendar
from datetime import date,datetime,time,timedelta
from decimal import Decimal as D
from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from accounts.models import User,Announcement,AccessAudit
from inventory.models import Ingredient,IngredientCategory,SupplySpecification,InventoryLog,StockLot
from meals.models import Menu,Recipe,DietPlan,DietMenu,CookingInstruction
from forecasting.models import AttendancePrediction
from procurement.models import PurchaseOrder,OrderItem,SupplierFulfillment,SupplierDeliveryLine
from procurement.workflow import record_inventory,inspect_item,current_stock
BATCH='november-photo-20261111'
assert settings.SNP_UI_PREVIEW and settings.DATABASES['default']['NAME']=='snp_ui_preview' and settings.DATABASES['default']['HOST']=='db'
assert not Announcement.objects.filter(message__contains=BATCH).exists(),'Batch already exists: do not duplicate'
actor=User.objects.get(username='verify-nutritionist');supplier=User.objects.get(username='verify-supplier')
now=timezone.localdate();assert now.year==2026 and now.month==11
models=list(apps.get_models());before={m._meta.label:set(m.objects.values_list('pk',flat=True))for m in models}
# Prices, portion weights and quantities are illustrative, not validated recipes or prices.
items=[('쌀','곡류',50,10,2400),('현미','곡류',20,5,3200),('배추김치','김치류',30,8,4500),('돼지고기','육류',18,5,11000),('닭고기','육류',16,5,7500),('쇠고기','육류',12,4,24000),('고등어','수산물',12,4,6500),('오징어','수산물',10,4,9800),('감자','채소류',2,8,2400),('당근','채소류',1,5,2700),('양파','채소류',3,8,1900),('대파','채소류',1,3,4800),('시금치','채소류',8,3,5500),('애호박','채소류',9,3,3200),('콩나물','채소류',9,3,2000),('무','채소류',12,4,1800),('두부','가공식품',15,4,3500),('달걀','가공식품',12,3,5800),('카레가루','가공식품',6,2,9000),('된장','양념류',8,2,6500),('미역','수산물',4,1,14000),('어묵','가공식품',10,3,4800),('멸치','수산물',5,1,17000),('사과','과일류',18,4,4200)]
with transaction.atomic():
 ing={}
 for index,(name,category,stock,safe,price)in enumerate(items):
  IngredientCategory.objects.get_or_create(name=category)
  item=Ingredient.objects.create(name=name,unit='kg',category=category,unit_price=price,safe_stock_level=safe,supplier=supplier,spec='5kg/봉',description=f'{BATCH} | 촬영용 합성 품목·가격·규격, 실제 납품규격 아님')
  ing[name]=item
  SupplySpecification.objects.create(ingredient=item,supplier=supplier,label='시연 규격 5kg/봉',base_quantity=5,base_unit='kg',order_unit='봉',unit_price=price*5,order_increment=1)
  opening=timezone.make_aware(datetime(2026,11,1,8,0))
  record_inventory(item.pk,'입고',stock,actor,uuid.uuid5(uuid.NAMESPACE_URL,BATCH+':opening:'+name),opening,now+timedelta(days=14),notes=BATCH+' 촬영용 기초 재고')
  if index in [0,1,2,3,4,12,13,14,15,16,17,21]:
   when=timezone.make_aware(datetime(2026,11,10,10,0))
   record_inventory(item.pk,'출고',D('1'),actor,uuid.uuid5(uuid.NAMESPACE_URL,BATCH+':usage:'+name),when,notes=BATCH+' 촬영용 급식 사용 예시')
 dishes={
 '쌀밥':('밥','쌀',.09),'현미밥':('밥','쌀',.07,'현미',.02),'잡곡밥':('밥','현미',.09),
 '쇠고기미역국':('국','쇠고기',.025,'미역',.003),'두부된장국':('국','두부',.04,'된장',.008),'콩나물국':('국','콩나물',.05),'감자양파국':('국','감자',.04,'양파',.02),'어묵국':('국','어묵',.04,'무',.025),'달걀국':('국','달걀',.04),'무채국':('국','무',.06),
 '돼지고기불고기':('주반찬','돼지고기',.12,'양파',.03),'닭볶음탕':('주반찬','닭고기',.13,'감자',.04),'고등어구이':('주반찬','고등어',.12),'쇠고기채소볶음':('주반찬','쇠고기',.10,'당근',.02),'오징어볶음':('주반찬','오징어',.12,'양파',.03),'카레라이스':('주식','쌀',.09,'감자',.05,'당근',.03,'카레가루',.02),'닭살채소볶음':('주반찬','닭고기',.12,'애호박',.03),
 '두부간장조림':('부반찬','두부',.07),'달걀말이':('부반찬','달걀',.07,'당근',.01),'시금치나물':('부반찬','시금치',.06),'애호박볶음':('부반찬','애호박',.07),'콩나물무침':('부반찬','콩나물',.06),'감자채볶음':('부반찬','감자',.07),'멸치볶음':('부반찬','멸치',.015),'어묵채볶음':('부반찬','어묵',.06),'무생채':('부반찬','무',.06),'배추김치':('김치','배추김치',.04),'사과':('후식','사과',.10)}
 menus={}
 for name,parts in dishes.items():
  menu=Menu.objects.create(name=name,category=parts[0],cooking_notes=BATCH+' | 촬영용 예시 배합이며 실제 조리 표준·영양·알레르기 검증 자료가 아닙니다.')
  menus[name]=menu
  for k in range(1,len(parts),2):Recipe.objects.create(menu=menu,ingredient=ing[parts[k]],unit='kg',required_amount=D(str(parts[k+1])))
 soups=['쇠고기미역국','두부된장국','콩나물국','감자양파국','어묵국','달걀국','무채국']
 mains=['돼지고기불고기','닭볶음탕','고등어구이','쇠고기채소볶음','오징어볶음','카레라이스','닭살채소볶음']
 sides=['시금치나물','애호박볶음','콩나물무침','감자채볶음','멸치볶음','어묵채볶음','무생채']
 mealmap=[('조식','breakfast',210),('중식','lunch',350),('석식','dinner',290)]
 for day in range(1,31):
  target=date(2026,11,day)
  for mi,(label,key,base)in enumerate(mealmap):
   count=base+(day%5)*6-(25 if target.weekday()>=5 else 0)
   plan,created=DietPlan.objects.get_or_create(target_date=target,meal_type=label,defaults={'headcount':count,'final_headcount':count,'headcount_confirmed_at':timezone.now(),'is_confirmed':True})
   if created:
    names=[['쌀밥','현미밥','잡곡밥'][(day+mi)%3],soups[(day+mi)%7],mains[(day+mi*2)%7] if mi else ['달걀말이','두부간장조림','멸치볶음'][day%3],sides[(day+mi+2)%7],'배추김치']
    for name in dict.fromkeys(names):DietMenu.objects.create(diet_plan=plan,menu=menus[name])
    if target==now:CookingInstruction.objects.create(diet_plan=plan,instructions='촬영용 예시: 배식 전 수량과 위생 상태를 확인합니다.',inventory_instructions='촬영용 예시: 재고 사용 시 실제 출고 화면에서 별도 확인합니다.')
   if not AttendancePrediction.objects.filter(prediction_date=target,meal_type=key).exists():
    AttendancePrediction.objects.create(prediction_date=target,meal_type=key,predicted_count=count+[-4,6,-3][mi],model_name='촬영용 합성값·실제 모델 추론 아님',input_features={'source':'screenshot_dummy','batch':BATCH,'not_model_inference':True,'note':'AI 참고 열에 표시할 촬영용 합성값. 정확도 평가 사용 금지.'})
 # Three pending orders, three today-arrival orders, two inspected sample orders.
 for index in range(8):
  pending=index<3;complete=index>=6
  delivery=now+timedelta(days=1)if pending else now
  order=PurchaseOrder.objects.create(supplier=supplier,status='대기'if pending else'승인',confirmed_at=None if pending else timezone.now())
  state='NEW'if pending else'DISPATCHED'
  SupplierFulfillment.objects.create(order=order,state=state,delivery_date=delivery,notes=BATCH+' 촬영용 합성 발주·납품',updated_by=supplier)
  total=0; completion=[]
  chosen=[['감자','당근'],['양파','대파'],['쌀','배추김치'],['돼지고기','두부'],['닭고기','애호박'],['고등어','콩나물'],['현미','무'],['달걀','어묵']][index]
  for name in chosen:
   item=ing[name];price=item.unit_price*5
   line=OrderItem.objects.create(purchase_order=order,ingredient=item,required_qty=5,missing_qty=5,package_quantity=1,order_unit='봉',spec_snapshot='촬영용 예시 규격 5kg/봉',target_date=delivery,meal_type='중식',order_unit_price=price,estimated_price=price)
   SupplierDeliveryLine.objects.create(order_item=line,planned_quantity=5)
   total+=price
   if complete:completion.append(line.pk)
  for line_id in completion:inspect_item(line_id,actor,5,5,'정상','촬영용 5kg/봉',notes=BATCH+' 촬영용 검수·합격 입고 예시',expiration=now+timedelta(days=14))
  order.refresh_from_db();order.total_amount=total;order.save(update_fields=['total_amount'])
 Announcement.objects.create(title='11월 급식 운영 안내 · 촬영용 예시',message=BATCH+'\n이 화면의 추가 식단·식수·발주·입고·재고는 촬영용 합성 데이터입니다. AI 참고값 역시 실제 모델 추론값이 아닌 예시 숫자입니다. 실제 업무·영양·위생 판단에 사용하지 마세요.',author=None)
 Announcement.objects.create(title='급식 업무 확인사항 · 시연 안내',message='식수 확정 → 재료 확인 → 발주 → 납품 확인 → 검수 → 재고·조리 순서로 화면을 둘러보세요. 모든 추가 자료는 촬영용 예시입니다. '+BATCH,author=None)
 for viewer in User.objects.filter(username__in=['verify-nutritionist','admin']):
  for action in ['11월 식단 구성','식수 표시 구성','납품·검수 현황 구성','재고 현황 구성']:
   AccessAudit.objects.create(actor=viewer,actor_label='SYSTEM · 촬영용 합성 활동',action='촬영 예시: '+action,result='SUCCESS',before={},after={'batch':BATCH,'synthetic':True},reason='사용자별 대시보드 촬영용 가상 활동입니다. 해당 사용자의 실제 수행 이력이 아닙니다.')
 created={m._meta.label:sorted(set(m.objects.values_list('pk',flat=True))-before[m._meta.label])for m in models}
 created={k:v for k,v in created.items()if v}
 assert DietPlan.objects.filter(target_date__year=2026,target_date__month=11,meal_type__in=['조식','중식','석식']).count()==90
 assert not any(current_stock(x)<0 for x in ing.values())
 for x in ing.values():
  balance=sum((lot.remaining_quantity for lot in StockLot.objects.filter(incoming_log__ingredient=x)),D(0))
  assert balance==current_stock(x)
 manifest={'batch':BATCH,'created':created,'preexisting_rows_modified':False,'cleanup_policy':'Remove only these IDs after checking later references and edits; never bulk-delete by date. Audit and inventory history require guarded reverse-order cleanup or restore rehearsal.','summary':{k:len(v)for k,v in created.items()},'all_november_meals':90,'ai_values':'synthetic dummy where missing; existing predictions untouched','inventory_lot_balance_verified':True}
 print(json.dumps(manifest,ensure_ascii=False))
