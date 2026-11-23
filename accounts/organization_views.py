from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import Organization, OrganizationMembership
from .rbac import is_main
from .access_service import AccessRejected
from .organizations import approve_organization, review_member, issue_invitation, manager_of, designate_facility


def visible_organizations(user):
    records = Organization.objects.all()
    return records if is_main(user) else records.filter(memberships__user=user)


@never_cache
@require_http_methods(['GET'])
def home(request):
    return render(request, 'accounts/organizations.html', {'organizations': visible_organizations(request.user), 'main': is_main(request.user)})


@never_cache
@require_http_methods(['GET', 'POST'])
def detail(request, pk):
    organization = get_object_or_404(visible_organizations(request.user), pk=pk)
    main = is_main(request.user)
    manager = main or manager_of(request.user, organization)
    invite = None
    status = 200
    if request.method == 'POST':
        if not manager:
            from .access_service import audit
            audit(request.user, None, 'organization.denied', result='DENIED', reason='not_manager')
            raise PermissionDenied('소속 관리 권한이 없습니다.')
        try:
            action = request.POST.get('action')
            if action == 'invite':
                invite = issue_invitation(request.user, pk)
            elif action == 'designate_facility':
                designate_facility(request.user, pk, int(request.POST.get('revision', '')))
            elif action == 'approve_organization':
                approve_organization(request.user, pk, int(request.POST.get('revision', '')),
                    supplier_id=int(request.POST['supplier']) if request.POST.get('supplier') else None,
                    designate_primary=request.POST.get('primary') == 'yes')
            elif action == 'member':
                member = get_object_or_404(OrganizationMembership, pk=request.POST.get('member'), organization=organization)
                review_member(request.user, member.pk, int(request.POST.get('revision', '')), request.POST.get('decision'),
                    manager=request.POST.get('manager') == 'yes', staff_roles=request.POST.getlist('roles') or None,
                    note=request.POST.get('note', ''))
            else:
                return HttpResponseBadRequest('알 수 없는 작업입니다.')
            if not invite:
                messages.success(request, '조직 설정을 처리했습니다.')
                return redirect('organization_detail', pk=pk)
        except (ValueError, AccessRejected) as exc:
            messages.error(request, '입력값을 확인하세요.' if isinstance(exc, ValueError) else ' / '.join(exc.messages))
            status = 409 if getattr(exc, 'code', '') == 'conflict' else 400
    organization.refresh_from_db()
    members = organization.memberships.select_related('user')
    if not manager:
        members = members.filter(user=request.user)
    from procurement.models import Supplier
    from .models import AccessAudit
    history = AccessAudit.objects.filter(action__startswith='organization.', after__organization=pk)[:30] if manager else []
    return render(request, 'accounts/organization_detail.html', {'organization': organization, 'members': members,
        'main': main, 'manager': manager, 'invitation': invite, 'history': history,
        'suppliers': Supplier.objects.filter(user__role='SUPPLIER', organization__isnull=True) if main else [],
        'facility_roles': [('DIETITIAN','영양사'),('INVENTORY_MANAGER','재고 담당자'),('COOK','조리 담당자'),('VIEWER','조회 전용')]}, status=status)
