from datetime import timedelta
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.models import User, Organization, OrganizationMembership, OrganizationInvitation, OrganizationScope, AccessAudit
from accounts.access_service import set_roles, AccessRejected
from accounts.organizations import attach_signup, approve_organization, review_member, issue_invitation
from accounts.rbac import can, roles
from procurement.models import Supplier, SupplierMembership, PurchaseOrder
from procurement.portal_services import verified_membership

PW='Isolated-Org-Test-Only-56!x'

class OrganizationRolesTests(TestCase):
    def user(self, name, supplier=False):
        u=User.objects.create_user(username=name,password=PW,name=name,role='SUPPLIER' if supplier else 'NUTRITIONIST',account_state='ACTIVE',is_active=True,rbac_managed=True)
        set_roles(u,{'SUPPLIER'} if supplier else {'DIETITIAN'})
        if supplier:SupplierMembership.objects.create(account=u,requested_company=name,contact_name='테스트',contact_phone='000')
        return u

    def setUp(self):
        self.main=self.user('org-main');set_roles(self.main,{'MAIN_ADMIN'})
        self.sub=self.user('org-sub');set_roles(self.sub,{'SUB_ADMIN'})
        self.owner=self.user('org-owner')
        self.org=Organization.objects.create(name='시설A',kind='FACILITY',requested_by=self.owner)
        self.member=OrganizationMembership.objects.create(user=self.owner,organization=self.org,requested_manager=True)

    def approve(self, primary=True):
        approve_organization(self.main,self.org.pk,self.org.revision,designate_primary=primary)
        review_member(self.main,self.member.pk,0,'ACTIVE',manager=True)
        self.member.refresh_from_db();self.org.refresh_from_db()

    def payload(self, **extra):
        return {'username':'org-new','email':'org@example.invalid','password1':PW,'password2':PW,
            'signup_type':'DIETITIAN','organization_flow':'1','organization_mode':'CREATE',
            'organization_name':'신규시설','request_organization_manager':'on','organization_reason':'시설 운영 책임자 신청',**extra}

    @override_settings(ACCOUNT_APPROVAL_MODE='auto',ACCOUNT_PUBLIC_SIGNUP_REQUIRES_APPROVAL=False)
    def test_signup_manager_is_only_pending_request_even_in_auto_mode(self):
        r=self.client.post(reverse('signup'),self.payload(role='MAIN_ADMIN',is_staff='1',is_superuser='1',is_manager='1'))
        self.assertEqual(r.status_code,302)
        u=User.objects.get(username='org-new');m=u.organization_membership
        self.assertFalse(u.is_active);self.assertEqual(u.account_state,'PENDING')
        self.assertFalse(u.is_staff);self.assertFalse(u.is_superuser)
        self.assertTrue(m.requested_manager);self.assertFalse(m.is_manager)
        self.assertEqual(roles(u),{'DIETITIAN'})

    def test_signup_requires_organization_selection(self):
        r=self.client.post(reverse('signup'),self.payload(organization_mode=''))
        self.assertEqual(r.status_code,200);self.assertFalse(User.objects.filter(username='org-new').exists())

    def test_organization_approval_requires_main(self):
        with self.assertRaises(AccessRejected):approve_organization(self.sub,self.org.pk,0,designate_primary=True)
        self.assertTrue(AccessAudit.objects.filter(action='organization.denied').exists())

    def test_first_facility_business_access_requires_explicit_designation(self):
        self.approve(primary=False)
        self.assertTrue(can(self.owner,'organization.manage'));self.assertFalse(can(self.owner,'meals.read'))
        self.assertFalse(can(self.owner,'accounts.manage'));self.assertFalse(can(self.owner,'admins.manage'))

    def test_primary_facility_role_access(self):
        self.approve();self.assertTrue(can(self.owner,'meals.write'));self.assertTrue(can(self.owner,'organization.manage'))
        self.assertFalse(can(self.owner,'accounts.manage'))

    def test_second_facility_cannot_get_legacy_business_data(self):
        self.approve()
        u=self.user('other-facility');org=Organization.objects.create(name='시설B',kind='FACILITY',requested_by=u)
        row=OrganizationMembership.objects.create(user=u,organization=org)
        with self.assertRaises(AccessRejected):approve_organization(self.main,org.pk,0,designate_primary=True)
        org.refresh_from_db();self.assertEqual(org.status,'PENDING')
        approve_organization(self.main,org.pk,0);review_member(self.main,row.pk,0,'ACTIVE',manager=True)
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse('inventory:ingredient_list')).status_code,403)
        self.assertEqual(self.client.get(reverse('organization_detail',args=[self.org.pk])).status_code,404)

    def test_org_manager_cannot_grant_system_or_org_manager(self):
        self.approve();u=self.user('staff');m=OrganizationMembership.objects.create(user=u,organization=self.org)
        with self.assertRaises(AccessRejected):review_member(self.owner,m.pk,0,'ACTIVE',manager=True)
        with self.assertRaises(AccessRejected):review_member(self.owner,m.pk,0,'ACTIVE',staff_roles={'MAIN_ADMIN'})
        self.assertNotIn('MAIN_ADMIN',roles(u))

    def test_manager_approves_own_staff_and_roles_apply_immediately(self):
        self.approve();u=self.user('staff');m=OrganizationMembership.objects.create(user=u,organization=self.org)
        review_member(self.owner,m.pk,0,'ACTIVE',staff_roles={'COOK'})
        self.assertTrue(can(u,'cooking.write'));self.assertFalse(can(u,'inventory.write'))
        review_member(self.owner,m.pk,1,'SUSPENDED',note='소속 확인 필요')
        self.assertFalse(can(u,'cooking.read'))

    def test_manager_cannot_modify_other_organization_members(self):
        self.approve();u=self.user('other');org=Organization.objects.create(name='시설B',kind='FACILITY',requested_by=u,status='ACTIVE')
        m=OrganizationMembership.objects.create(user=u,organization=org)
        with self.assertRaises(AccessRejected):review_member(self.owner,m.pk,0,'ACTIVE')

    def test_last_organization_manager_protected(self):
        self.approve()
        with self.assertRaises(AccessRejected):review_member(self.main,self.member.pk,1,'SUSPENDED',note='정지')
        self.member.refresh_from_db();self.assertEqual(self.member.status,'ACTIVE')

    def test_manager_cannot_change_self(self):
        self.approve()
        with self.assertRaises(AccessRejected):review_member(self.owner,self.member.pk,1,'ACTIVE',manager=True)

    def test_stale_revision_rolls_back(self):
        self.approve();u=self.user('staff');m=OrganizationMembership.objects.create(user=u,organization=self.org)
        review_member(self.owner,m.pk,0,'ACTIVE',staff_roles={'COOK'})
        with self.assertRaises(AccessRejected):review_member(self.owner,m.pk,0,'ACTIVE',staff_roles={'DIETITIAN'})
        self.assertEqual(roles(u),{'COOK'})

    def test_suspended_account_not_reactivated_by_membership(self):
        self.approve();u=self.user('staff');u.account_state='SUSPENDED';u.is_active=False;u.save()
        m=OrganizationMembership.objects.create(user=u,organization=self.org)
        with self.assertRaises(AccessRejected):review_member(self.owner,m.pk,0,'ACTIVE')
        u.refresh_from_db();self.assertFalse(u.is_active)

    def test_invitation_stores_hash_and_has_one_use(self):
        self.approve();code=issue_invitation(self.owner,self.org.pk)
        invite=OrganizationInvitation.objects.get();self.assertNotEqual(invite.token_digest,code)
        u=self.user('invited');attach_signup(u,kind='FACILITY',mode='JOIN',invitation=code)
        other=self.user('other-invited')
        with self.assertRaises(AccessRejected):attach_signup(other,kind='FACILITY',mode='JOIN',invitation=code)
        self.assertFalse(other.organization_membership if OrganizationMembership.objects.filter(user=other).exists() else False)

    def test_expired_invitation_does_not_create_signup_user(self):
        self.approve();code=issue_invitation(self.owner,self.org.pk)
        OrganizationInvitation.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        r=self.client.post(reverse('signup'),self.payload(organization_mode='JOIN',invitation_code=code))
        self.assertEqual(r.status_code,200);self.assertFalse(User.objects.filter(username='org-new').exists())

    def test_invitation_does_not_grant_manager(self):
        self.approve();code=issue_invitation(self.owner,self.org.pk);u=self.user('invited')
        row=attach_signup(u,kind='FACILITY',mode='JOIN',invitation=code,requested_manager=True)
        self.assertFalse(row.is_manager);self.assertFalse(can(u,'organization.manage'))

    def test_same_name_never_auto_links(self):
        u=self.user('same-name');m=attach_signup(u,kind='FACILITY',mode='CREATE',name='시설A')
        self.assertNotEqual(m.organization_id,self.org.pk)

    def test_supplier_manager_is_scoped_to_canonical_company(self):
        canonical=self.user('vendor',supplier=True);company=Supplier.objects.create(name='업체A',category='식품',user=canonical)
        u=self.user('vendor-manager',supplier=True);org=Organization.objects.create(name='업체A',kind='SUPPLIER',requested_by=u)
        m=OrganizationMembership.objects.create(user=u,organization=org)
        approve_organization(self.main,org.pk,0,supplier_id=company.pk)
        review_member(self.main,m.pk,0,'ACTIVE',manager=True)
        self.assertTrue(can(u,'organization.manage'));self.assertTrue(can(u,'portal.read'));self.assertFalse(can(u,'inventory.read'))
        self.assertEqual(verified_membership(u).supplier_id,company.pk)
        other=self.user('vendorB',supplier=True);b=Supplier.objects.create(name='업체B',category='식품',user=other)
        order=PurchaseOrder.objects.create(supplier=other)
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse('procurement:portal_detail',args=[order.pk])).status_code,404)

    def test_anonymous_and_nonmanager_posts_blocked(self):
        self.assertEqual(self.client.get(reverse('organization_home')).status_code,302)
        self.approve();u=self.user('staff');m=OrganizationMembership.objects.create(user=u,organization=self.org,status='ACTIVE')
        self.client.force_login(u)
        self.assertEqual(self.client.post(reverse('organization_detail',args=[self.org.pk]),{'action':'invite'}).status_code,403)

    def test_manager_cannot_access_global_admin_routes(self):
        self.approve();self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('account_admin_users')).status_code,403)
        self.assertEqual(self.client.get(reverse('organization_home')).status_code,200)

    def test_signup_cannot_bypass_organization_by_removing_hidden_field(self):
        data=self.payload();data.pop('organization_flow');data.pop('organization_mode');data.pop('organization_name')
        r=self.client.post(reverse('signup'),data)
        self.assertEqual(r.status_code,200);self.assertFalse(User.objects.filter(username='org-new').exists())

    def test_organization_manager_route_enforces_csrf(self):
        from django.test import Client
        self.approve();c=Client(enforce_csrf_checks=True);c.force_login(self.owner)
        self.assertEqual(c.post(reverse('organization_detail',args=[self.org.pk]),{'action':'invite'}).status_code,403)

    def test_nonempty_organization_migration_cannot_drop_history(self):
        import importlib
        from django.apps import apps
        from django.db import connection
        from django.db.migrations.exceptions import IrreversibleError
        fn=importlib.import_module('accounts.migrations.0005_organization_organizationinvitation_and_more').protect_organization_history
        class Editor:pass
        editor=Editor();editor.connection=connection
        with self.assertRaises(IrreversibleError):fn(apps,editor)

    def test_global_account_console_cannot_bypass_last_org_manager(self):
        from accounts.access_service import change_access
        self.approve()
        with self.assertRaises(AccessRejected):change_access(self.main,self.owner.pk,state='SUSPENDED')
        with self.assertRaises(AccessRejected):change_access(self.sub,self.owner.pk,state='SUSPENDED')
        self.owner.refresh_from_db();self.assertTrue(self.owner.is_active)

    def test_primary_facility_can_be_confirmed_after_organization_approval(self):
        from accounts.organizations import designate_facility
        self.approve(primary=False);self.assertFalse(can(self.owner,'meals.read'))
        designate_facility(self.main,self.org.pk,self.org.revision)
        self.assertTrue(can(self.owner,'meals.read'))

    def test_legacy_supplier_review_cannot_reassign_organization_account(self):
        from procurement.portal_services import review_membership
        canonical=self.user('canonical',supplier=True)
        company=Supplier.objects.create(name='업체A',category='식품',user=canonical)
        u=self.user('employee',supplier=True)
        org=Organization.objects.create(name='업체A',kind='SUPPLIER',requested_by=u,status='ACTIVE',supplier=company)
        OrganizationMembership.objects.create(user=u,organization=org,status='ACTIVE')
        portal=u.portal_membership
        with self.assertRaises(AccessRejected):review_membership(self.main,portal.pk,company.pk,portal.revision,note='연결 변경')
        self.assertTrue(AccessAudit.objects.filter(action='organization.denied',result='DENIED').exists())

    def test_explicit_global_admin_role_keeps_existing_semantics(self):
        from accounts.access_service import change_access
        self.approve()
        change_access(self.main,self.owner.pk,new_roles={'DIETITIAN','SUB_ADMIN'})
        self.assertTrue(can(self.owner,'accounts.manage'))
        self.assertTrue(can(self.owner,'organization.read'))
        self.assertFalse(can(self.owner,'admins.manage'))

    def test_membership_audit_captures_before_and_after_roles(self):
        self.approve();u=self.user('audit-staff');m=OrganizationMembership.objects.create(user=u,organization=self.org)
        review_member(self.owner,m.pk,0,'ACTIVE',staff_roles={'COOK'})
        event=AccessAudit.objects.get(action='organization.member_reviewed',target=u)
        self.assertEqual(event.before['roles'],['DIETITIAN'])
        self.assertEqual(event.after['roles'],['COOK'])
        self.assertEqual(event.before['status'],'PENDING');self.assertEqual(event.after['status'],'ACTIVE')


from django.test import TransactionTestCase, skipUnlessDBFeature
class OrganizationConcurrencyTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_duplicate_member_approval_commits_once(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        from django.db import close_old_connections
        from accounts.models import AccessPolicy
        AccessPolicy.objects.get_or_create(pk=1)
        actor=User.objects.create_user(username='org-parallel-main',is_active=True,rbac_managed=True,account_state='ACTIVE')
        set_roles(actor,{'MAIN_ADMIN'})
        target=User.objects.create_user(username='org-parallel-target',is_active=False,rbac_managed=True,account_state='PENDING')
        org=Organization.objects.create(name='동시성 시설',kind='FACILITY',status='ACTIVE',requested_by=target)
        row=OrganizationMembership.objects.create(user=target,organization=org)
        barrier=threading.Barrier(2)
        def submit(_):
            close_old_connections()
            try:
                user=User.objects.get(pk=actor.pk);barrier.wait(timeout=10)
                review_member(user,row.pk,0,'ACTIVE',manager=True)
                return 'changed'
            except AccessRejected:return 'conflict'
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(submit,[1,2]))
        self.assertEqual(sorted(result),['changed','conflict'])
        row.refresh_from_db();self.assertEqual(row.revision,1)
        self.assertEqual(AccessAudit.objects.filter(action='organization.member_reviewed',target=target).count(),1)
