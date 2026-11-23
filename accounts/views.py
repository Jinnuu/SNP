from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy
from django.urls import reverse
from django.views.generic import CreateView
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib import messages
from django import forms
from .auth_forms import ApprovalAuthenticationForm


class CustomLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = ApprovalAuthenticationForm

    def get_success_url(self):
        explicit = self.get_redirect_url()
        if explicit:
            return explicit
        from .workspaces import landing_url
        return landing_url(self.request.user)

class CustomLogoutView(LogoutView):
    # next_page=reverse("home")
    next_page=reverse_lazy("home")

User=get_user_model()

class SignUpForm(UserCreationForm):
    email = forms.EmailField(label="이메일", required=True, max_length=254, widget=forms.EmailInput(attrs={"class":"form-control","autocomplete":"email"}))

    signup_type = forms.ChoiceField(label='가입 유형', choices=[('DIETITIAN','영양사로 가입'),('SUPPLIER','공급업체로 가입')], required=False, initial='DIETITIAN', widget=forms.RadioSelect)
    company_name = forms.CharField(label='업체명', max_length=100, required=False)
    contact_name = forms.CharField(label='담당자', max_length=50, required=False)
    contact_phone = forms.CharField(label='연락처', max_length=30, required=False)

    organization_mode = forms.ChoiceField(label='소속 신청 방식', required=False, choices=[('', '선택하세요'), ('CREATE', '새 조직 등록 신청'), ('JOIN', '기존 조직에 초대 코드로 가입')])
    organization_name = forms.CharField(label='급식시설·업체 이름', max_length=100, required=False)
    invitation_code = forms.CharField(label='조직 초대 코드', max_length=100, required=False, widget=forms.PasswordInput(render_value=False))
    request_organization_manager = forms.BooleanField(label='이 조직의 관리자 권한도 신청합니다', required=False)
    organization_reason = forms.CharField(label='소속·관리자 신청 사유', max_length=500, required=False, widget=forms.Textarea(attrs={'rows':2}))

    def clean_signup_type(self):
        return self.cleaned_data.get('signup_type') or 'DIETITIAN'

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('signup_type') == 'SUPPLIER':
            for key in ('company_name','contact_name','contact_phone'):
                if not (cleaned.get(key) or '').strip():
                    self.add_error(key,'공급업체 가입 시 필수 항목입니다.')
        mode = cleaned.get('organization_mode')
        if not mode:
            self.add_error('organization_mode', '소속 신청 방식을 선택하세요.')
        if mode == 'CREATE' and not (cleaned.get('organization_name') or '').strip():
            self.add_error('organization_name', '조직명을 입력하세요. 같은 이름의 기존 조직에 자동 연결되지 않습니다.')
        if mode == 'JOIN' and not cleaned.get('invitation_code'):
            self.add_error('invitation_code', '관리자에게 받은 초대 코드를 입력하세요.')
        if cleaned.get('request_organization_manager') and not (cleaned.get('organization_reason') or '').strip():
            self.add_error('organization_reason', '최고관리자가 확인할 신청 사유를 입력하세요.')
        return cleaned

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    class Meta:
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["username"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "아이디를 입력하세요",
        })
        self.fields["password1"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "비밀번호를 입력하세요",
        })
        self.fields["password2"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "비밀번호를 다시 입력하세요",
        })

        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""

    def save(self, commit=True):
        user = super().save(commit=False)
        user.name = user.username[:50]
        user.is_active = False
        if commit:
            from .access_service import register
            from django.db import transaction
            with transaction.atomic():
                kind = self.cleaned_data.get('signup_type', 'DIETITIAN')
                user.role = 'SUPPLIER' if kind == 'SUPPLIER' else 'NUTRITIONIST'
                if kind=='SUPPLIER':user.name=self.cleaned_data['company_name'].strip()[:50]
                organization_flow = bool(self.cleaned_data.get("organization_mode"))
                register(user, kind, force_pending=organization_flow)
                if kind == 'SUPPLIER':
                    from procurement.models import SupplierMembership
                    SupplierMembership.objects.create(account=user, registered_via_portal=True, requested_company=' '.join(self.cleaned_data['company_name'].split()), contact_name=self.cleaned_data['contact_name'].strip(), contact_phone=self.cleaned_data['contact_phone'].strip())
                if organization_flow:
                    from .organizations import attach_signup
                    attach_signup(user, kind='SUPPLIER' if kind == 'SUPPLIER' else 'FACILITY',
                        mode=self.cleaned_data['organization_mode'], name=self.cleaned_data.get('organization_name',''),
                        invitation=self.cleaned_data.get('invitation_code',''),
                        requested_manager=self.cleaned_data.get('request_organization_manager',False),
                        reason=self.cleaned_data.get('organization_reason',''))
        return user


class SignUpView(CreateView):
    def get_context_data(self, **kwargs):
        from .rbac import preview_dietitian_auto_approval
        context = super().get_context_data(**kwargs)
        context['dietitian_auto_approval'] = preview_dietitian_auto_approval()
        return context

    form_class=SignUpForm
    template_name="accounts/signup.html"
    # success_url=reverse("login")
    success_url=reverse_lazy("login")
    

    def form_valid(self, form):
        from .access_service import AccessRejected
        try:
            response = super().form_valid(form)
        except AccessRejected as exc:
            self.object = None
            form.add_error(None, exc)
            return self.form_invalid(form)
        messages.info(self.request, '가입이 완료되었습니다. 바로 로그인할 수 있습니다.' if self.object.is_active else '가입 신청이 접수되었습니다. 관리자 승인 후 로그인할 수 있습니다.')
        return response
