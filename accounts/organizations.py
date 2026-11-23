"""Scoped organization membership; no global admin privilege delegation."""
import hashlib
import secrets
from datetime import timedelta
from functools import wraps
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from .models import User, Organization, OrganizationMembership, OrganizationInvitation, OrganizationScope
from .access_service import policy_lock, audit, AccessRejected, set_roles
from .rbac import is_main, is_admin_identity, roles

FACILITY_ROLES = {'DIETITIAN', 'INVENTORY_MANAGER', 'COOK', 'VIEWER'}


def membership(user):
    if not getattr(user, 'is_authenticated', False):
        return None
    return OrganizationMembership.objects.select_related('organization').filter(user=user).first()


def manager_of(user, organization):
    return bool(user.is_active and (not user.rbac_managed or user.account_state == 'ACTIVE') and
        OrganizationMembership.objects.filter(user=user, organization=organization, is_manager=True,
            status='ACTIVE', organization__status='ACTIVE').exists())


def scoped_capabilities(user, caps):
    """Old users retain old behavior. New org accounts cannot see unscoped data."""
    row = membership(user)
    if row is None:
        return caps
    # Explicit global admin appointments remain global; organization approvals
    # can never assign MAIN_ADMIN/SUB_ADMIN themselves.
    if 'accounts.manage' in caps:
        return caps | {'organization.read'}
    basic = {'account.self', 'organization.read'}
    if row.status != 'ACTIVE' or row.organization.status != 'ACTIVE':
        return basic
    if row.is_manager:
        basic.add('organization.manage')
    if row.organization.kind == 'SUPPLIER':
        return basic | (caps & {'portal.read', 'portal.write'})
    # Exhibition Preview is one explicitly shared internal workspace. Role
    # permissions and account/organization approval remain enforced above.
    if getattr(settings, 'SNP_UI_PREVIEW', False) and getattr(settings, 'SNP_SHARED_WORKSPACE', False):
        return basic | caps
    primary = OrganizationScope.objects.filter(pk=1).values_list('facility_id', flat=True).first()
    # Legacy data belongs to one explicitly selected facility, never all new ones.
    return basic | caps if primary == row.organization_id else basic


def denied_audit(fn):
    @wraps(fn)
    def wrap(actor, *args, **kwargs):
        try:
            return fn(actor, *args, **kwargs)
        except AccessRejected as exc:
            audit(actor, None, 'organization.denied', result='DENIED', reason=exc.code or 'invalid')
            raise
    return wrap


def require_manager(actor, organization):
    if not is_main(actor) and not manager_of(actor, organization):
        raise AccessRejected('해당 조직의 관리자만 처리할 수 있습니다.', code='organization_scope')


@transaction.atomic
def attach_signup(user, *, kind, mode, name='', invitation='', requested_manager=False, reason=''):
    policy_lock()
    if kind not in Organization.Kind.values or mode not in ('CREATE', 'JOIN'):
        raise AccessRejected('가입 유형과 조직 신청 방식을 확인하세요.')
    if mode == 'CREATE':
        if not name.strip():
            raise AccessRejected('조직명을 입력하세요.')
        # Same names do not establish identity; never auto-merge organizations.
        organization = Organization.objects.create(kind=kind, name=name.strip(), requested_by=user)
    else:
        invite = OrganizationInvitation.objects.select_for_update().select_related('organization').filter(token_digest=hashlib.sha256(invitation.encode()).hexdigest()).first()
        if not invite or invite.revoked or invite.used_by_id or invite.expires_at <= timezone.now() or invite.organization.status != 'ACTIVE' or invite.organization.kind != kind:
            raise AccessRejected('초대 코드가 유효하지 않습니다. 조직 관리자에게 다시 요청하세요.')
        organization = invite.organization
        invite.used_by = user
        invite.save(update_fields=['used_by'])
    from .rbac import preview_dietitian_auto_approval
    automatic = (kind == 'FACILITY' and user.is_active and
                 user.account_state == 'ACTIVE' and preview_dietitian_auto_approval())
    if automatic and mode == 'CREATE':
        organization.status = 'ACTIVE'
        organization.save(update_fields=['status'])
        audit(user, user, 'organization.preview_auto_approved',
              after={'organization': organization.pk, 'manager_granted': False})
    row = OrganizationMembership.objects.create(user=user, organization=organization,
        status='ACTIVE' if automatic else 'PENDING',
        requested_manager=bool(requested_manager), reason=reason.strip())
    audit(user, user, 'organization.membership_requested', after={'organization': organization.pk, 'manager_requested': row.requested_manager})
    return row


@denied_audit
@transaction.atomic
def issue_invitation(actor, organization_id):
    policy_lock()
    actor = User.objects.select_for_update().get(pk=actor.pk)
    organization = Organization.objects.select_for_update().get(pk=organization_id)
    require_manager(actor, organization)
    if organization.status != 'ACTIVE':
        raise AccessRejected('확인 완료된 조직만 초대할 수 있습니다.')
    token = secrets.token_urlsafe(32)
    OrganizationInvitation.objects.create(organization=organization, token_digest=hashlib.sha256(token.encode()).hexdigest(),
        created_by=actor, expires_at=timezone.now() + timedelta(days=3))
    audit(actor, None, 'organization.invitation_created', after={'organization': organization.pk})
    return token


@denied_audit
@transaction.atomic
def approve_organization(actor, pk, revision, *, supplier_id=None, designate_primary=False):
    policy_lock()
    actor = User.objects.select_for_update().get(pk=actor.pk)
    if not is_main(actor):
        raise AccessRejected('최고관리자만 조직을 확인할 수 있습니다.', code='main_only')
    organization = Organization.objects.select_for_update().get(pk=pk)
    if organization.revision != revision or organization.status != 'PENDING':
        raise AccessRejected('조직 상태가 변경됐습니다. 다시 조회하세요.', code='conflict')
    if organization.kind == 'SUPPLIER':
        from procurement.models import Supplier
        company = Supplier.objects.filter(pk=supplier_id, user__role='SUPPLIER').first()
        if not company or Organization.objects.filter(supplier=company).exists():
            raise AccessRejected('연결 가능한 기존 공급업체를 선택하세요.')
        organization.supplier = company
    elif supplier_id:
        raise AccessRejected('급식시설에 공급업체를 연결할 수 없습니다.')
    if designate_primary:
        if organization.kind != 'FACILITY':
            raise AccessRejected('급식시설만 기존 내부 업무에 연결할 수 있습니다.')
        scope, _ = OrganizationScope.objects.get_or_create(pk=1)
        if scope.facility_id and scope.facility_id != organization.pk:
            raise AccessRejected('이미 다른 시설에 연결되어 있습니다. 시설별 업무 데이터 분리가 선행되어야 합니다.')
        scope.facility = organization
        scope.save()
    organization.status = 'ACTIVE'
    organization.revision += 1
    organization.save()
    audit(actor, None, 'organization.approved', after={'organization': organization.pk, 'kind': organization.kind, 'primary': bool(designate_primary)})
    return organization


@denied_audit
@transaction.atomic
def review_member(actor, pk, revision, decision, *, manager=False, staff_roles=None, note=''):
    policy_lock()
    actor = User.objects.select_for_update().get(pk=actor.pk)
    row = OrganizationMembership.objects.select_for_update().select_related('organization').get(pk=pk)
    target = User.objects.select_for_update().get(pk=row.user_id)
    before = {'organization': row.organization_id, 'status': row.status, 'manager': row.is_manager, 'roles': sorted(roles(target))}
    require_manager(actor, row.organization)
    if actor.pk == target.pk or is_admin_identity(target) or target.role == 'ADMIN':
        raise AccessRejected('자신이나 시스템 관리자 계정은 조직 관리에서 변경할 수 없습니다.', code='protected_identity')
    if row.revision != revision:
        raise AccessRejected('다른 관리자가 변경했습니다. 다시 조회하세요.', code='conflict')
    if decision not in ('ACTIVE', 'REJECTED', 'SUSPENDED') or len(note) > 500:
        raise AccessRejected('처리 상태·사유를 확인하세요.')
    if not is_main(actor) and (row.is_manager or manager):
        raise AccessRejected('조직 관리자 임명·변경은 최고관리자만 가능합니다.', code='main_only')
    if decision != 'ACTIVE' and not note.strip():
        raise AccessRejected('거절·정지 사유를 입력하세요.')
    if row.is_manager and (not manager or decision != 'ACTIVE') and row.status == 'ACTIVE':
        if not row.organization.memberships.filter(is_manager=True, status='ACTIVE', user__is_active=True, user__account_state='ACTIVE').exclude(pk=row.pk).exists():
            raise AccessRejected('마지막 활성 조직 관리자는 먼저 후임자를 승인해야 합니다.', code='last_manager')
    if decision == 'ACTIVE':
        if row.organization.status != 'ACTIVE':
            raise AccessRejected('조직 확인을 먼저 완료하세요.')
        if target.account_state not in ('PENDING', 'ACTIVE') or (target.account_state == 'ACTIVE' and not target.is_active):
            raise AccessRejected('정지·탈퇴·비활성 계정은 별도 시스템 관리자 확인이 필요합니다.')
        desired = set(staff_roles or ({'SUPPLIER'} if row.organization.kind == 'SUPPLIER' else {'DIETITIAN'}))
        allowed = {'SUPPLIER'} if row.organization.kind == 'SUPPLIER' else FACILITY_ROLES
        if not desired or not desired <= allowed:
            raise AccessRejected('이 조직에 허용되지 않은 업무 역할입니다.', code='role_escalation')
        if (row.organization.kind == 'SUPPLIER') != (target.role == 'SUPPLIER'):
            raise AccessRejected('가입 유형과 조직 종류가 다릅니다.')
        set_roles(target, desired)
        target.rbac_managed = True
        target.account_state = 'ACTIVE'
        target.is_active = True
        target.access_revision += 1
        target.save(update_fields=['rbac_managed','account_state','is_active','access_revision'])
        if row.organization.kind == 'SUPPLIER':
            from procurement.models import SupplierMembership
            member = SupplierMembership.objects.select_for_update().get(account=target)
            member.supplier = row.organization.supplier
            member.status = 'VERIFIED'
            member.verified_by = actor
            member.reviewed_at = timezone.now()
            member.revision += 1
            member.save()
    row.status = decision
    row.is_manager = bool(manager) if decision == 'ACTIVE' else row.is_manager
    row.decision_note = note.strip()
    row.reviewed_by = actor
    row.reviewed_at = timezone.now()
    row.revision += 1
    row.save()
    audit(actor, target, 'organization.member_reviewed', before=before, after={'organization': row.organization_id, 'status': row.status, 'manager': row.is_manager, 'roles': sorted(roles(target))}, reason='organization_member_review')
    return row


@denied_audit
@transaction.atomic
def designate_facility(actor, pk, revision):
    policy_lock()
    actor = User.objects.select_for_update().get(pk=actor.pk)
    if not is_main(actor):
        raise AccessRejected('최고관리자만 기존 업무의 소속 시설을 확인할 수 있습니다.', code='main_only')
    organization = Organization.objects.select_for_update().get(pk=pk)
    if organization.status != 'ACTIVE' or organization.kind != 'FACILITY' or organization.revision != revision:
        raise AccessRejected('확인 완료된 급식시설인지 다시 조회하세요.', code='conflict')
    scope, _ = OrganizationScope.objects.get_or_create(pk=1)
    if scope.facility_id and scope.facility_id != pk:
        raise AccessRejected('기존 업무의 소속 시설을 임의로 변경할 수 없습니다.')
    scope.facility = organization
    scope.save()
    organization.revision += 1
    organization.save(update_fields=['revision'])
    audit(actor, None, 'organization.facility_designated', after={'organization': pk})
    return organization
