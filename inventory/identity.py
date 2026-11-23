"""Read-only duplicate candidates, never an automatic stock/product merge."""
import re
import unicodedata
from collections import defaultdict


def canonical_ingredient_name(name):
    text=re.sub(r'\s+','',unicodedata.normalize('NFKC',name or '')).casefold()
    return {'깐달걀':'깐계란'}.get(text,text)


def duplicate_candidates():
    from .models import Ingredient,StockLot
    from procurement.models import ProcurementPlanLine
    groups=defaultdict(list)
    for ing in Ingredient.objects.select_related('supplier').order_by('pk'):
        groups[canonical_ingredient_name(ing.name)].append({
            'id':ing.pk,'name':ing.name,'unit':ing.unit,'spec':ing.spec or '',
            'supplier_id':ing.supplier_id,'recipes':ing.used_in_recipes.count(),
            'inventory_logs':ing.inventorylog_set.count(),'stock_lots':StockLot.objects.filter(incoming_log__ingredient=ing).count(),
            'specifications':ing.supply_specs.count(),'procurement_plan_lines':ProcurementPlanLine.objects.filter(ingredient=ing).count(),
            'order_items':ing.orderitem_set.count()})
    return [{'canonical_name':key,'candidates':rows,'requires_review':True}for key,rows in groups.items()if len(rows)>1]
