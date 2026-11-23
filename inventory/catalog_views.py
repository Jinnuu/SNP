"""Deletion is only for unused masters, never historical stock movements."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404,redirect
from django.views.decorators.http import require_POST
from accounts.rbac import can
from .models import Ingredient


def has_references(ingredient):
    return any(relation.related_model._base_manager.filter(**{relation.field.name:ingredient}).exists()
               for relation in ingredient._meta.related_objects)


@login_required
@require_POST
def ingredient_delete(request,pk):
    if not can(request.user,'inventory.write'):
        raise PermissionDenied
    try:
        with transaction.atomic():
            ingredient=get_object_or_404(Ingredient.objects.select_for_update(),pk=pk)
            if has_references(ingredient):
                messages.error(request,'레시피·발주·재고 또는 규격 이력이 연결된 품목은 삭제할 수 없습니다. 연결 정보를 확인하세요.')
            else:
                ingredient.delete()
                messages.success(request,'사용 이력이 없는 식자재 기준정보를 삭제했습니다.')
    except (ProtectedError,IntegrityError):
        messages.error(request,'연결 데이터가 있어 삭제하지 않았습니다. 다시 조회하세요.')
    return redirect('inventory:ingredient_list')
