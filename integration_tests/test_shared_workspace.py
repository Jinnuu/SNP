from django.test import TestCase, override_settings
from django.urls import reverse
from accounts.models import User, Organization, OrganizationMembership
from accounts.access_service import set_roles
from accounts.rbac import can
from meals.models import Menu
from inventory.models import Ingredient

@override_settings(SNP_UI_PREVIEW=True, SNP_SHARED_WORKSPACE=True)
class SharedWorkspaceTests(TestCase):
    def member(self, name, roles=('DIETITIAN',), kind='FACILITY', status='ACTIVE'):
        u=User.objects.create_user(username=name,role='SUPPLIER' if kind=='SUPPLIER' else 'NUTRITIONIST',rbac_managed=True,account_state='ACTIVE')
        set_roles(u,set(roles))
        org=Organization.objects.create(name=name,kind=kind,status='ACTIVE',requested_by=u)
        OrganizationMembership.objects.create(user=u,organization=org,status=status)
        return u

    def test_different_approved_facilities_see_same_menu_and_ingredient(self):
        Menu.objects.create(name='공유테스트카레')
        Ingredient.objects.create(name='공유테스트감자',unit='kg',safe_stock_level=0)
        for username in ('shared-a','shared-b'):
            u=self.member(username)
            self.assertTrue(can(u,'meals.write'))
            self.assertTrue(can(u,'inventory.read'))
            self.assertFalse(can(u,'accounts.manage'))
            self.client.force_login(u)
            self.assertContains(self.client.get(reverse('meals:menu_list')),'공유테스트카레')
            self.assertContains(self.client.get(reverse('inventory:ingredient_list'),{'search':'공유테스트감자'}),'공유테스트감자')

    def test_shared_data_does_not_grant_viewer_write_access(self):
        u=self.member('shared-viewer',roles=('VIEWER',))
        self.assertTrue(can(u,'meals.read'))
        self.assertFalse(can(u,'meals.write'))
        self.assertFalse(can(u,'inventory.write'))
        self.assertFalse(can(u,'accounts.manage'))

    def test_pending_or_suspended_members_remain_blocked(self):
        for status in ('PENDING','SUSPENDED'):
            u=self.member('shared-'+status,status=status)
            self.assertFalse(can(u,'meals.read'))
        u=self.member('shared-account')
        u.account_state='SUSPENDED';u.save()
        self.assertFalse(can(u,'inventory.read'))

    def test_supplier_keeps_portal_only_even_in_shared_workspace(self):
        u=self.member('shared-supplier',roles=('SUPPLIER',),kind='SUPPLIER')
        self.assertTrue(can(u,'portal.read'))
        self.assertFalse(can(u,'meals.read'))
        self.assertFalse(can(u,'inspection.write'))
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse('inventory:ingredient_list')).status_code,403)

    @override_settings(SNP_UI_PREVIEW=False)
    def test_operational_scope_is_unchanged_outside_preview(self):
        u=self.member('shared-outside-preview')
        self.assertFalse(can(u,'meals.read'))

    @override_settings(SNP_DIETITIAN_AUTO_APPROVAL=True,ACCOUNT_APPROVAL_MODE='manual',ACCOUNT_PUBLIC_SIGNUP_REQUIRES_APPROVAL=True)
    def test_new_dietitian_signup_approved_without_administrator_privilege(self):
        response=self.client.post(reverse('signup'),{
            'username':'shared-new-dietitian','email':'new@example.invalid',
            'password1':'Isolated-Shared-Test-49!only','password2':'Isolated-Shared-Test-49!only',
            'signup_type':'DIETITIAN','organization_flow':'1','organization_mode':'CREATE',
            'organization_name':'전시 신규 시설','request_organization_manager':'on',
            'organization_reason':'일반 영양사 체험',
            'role':'MAIN_ADMIN','is_superuser':'1','is_staff':'1',
        })
        self.assertEqual(response.status_code,302)
        u=User.objects.get(username='shared-new-dietitian')
        self.assertTrue(u.is_active);self.assertEqual(u.account_state,'ACTIVE')
        self.assertEqual(u.organization_membership.status,'ACTIVE')
        self.assertEqual(u.organization_membership.organization.status,'ACTIVE')
        self.assertFalse(u.organization_membership.is_manager)
        self.assertTrue(can(u,'meals.write'))
        self.assertFalse(can(u,'accounts.manage'));self.assertFalse(u.is_superuser);self.assertFalse(u.is_staff)
        self.assertTrue(self.client.login(username=u.username,password='Isolated-Shared-Test-49!only'))

    @override_settings(SNP_DIETITIAN_AUTO_APPROVAL=True,ACCOUNT_APPROVAL_MODE='manual')
    def test_supplier_signup_still_requires_approval(self):
        from accounts.access_service import register
        u=User(username='shared-new-supplier',role='SUPPLIER')
        register(u,'SUPPLIER',force_pending=True)
        self.assertFalse(u.is_active);self.assertEqual(u.account_state,'PENDING')
