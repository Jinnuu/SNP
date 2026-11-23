# 조직별 관리자·역할·회원가입 고도화 v1

## 결론과 적용 상태

기존 전역 권한에 조직 관리자라는 이름만 추가하지 않고, 조직·소속 승인·관리자 임명·직원 초대의 실제 서버 로직과 화면을 구현했다. 기존 사용자·비밀번호·업무 데이터를 자동으로 바꾸지 않는다. 현재는 로컬 구현 및 격리 검증 단계이며 **Preview 배포와 실제 DB migration은 실행하지 않았다.** 원격 push와 안정 브랜치 변경도 없다.

이번 범위는 **조직별 계정 관리와 안전한 가입 기반**이다. 모든 급식시설의 식단·재고를 동시에 분리 운영하는 완전한 다기관 SaaS가 완성된 것은 아니다. 현재 내부 데이터에는 시설 FK가 없으므로 기존 업무 데이터는 최고관리자가 명시적으로 지정한 하나의 시설에만 열고, 다른 신규 시설에는 내부 업무 접근을 차단한다.

## 관리자 계층과 업무 역할

| 구분 | 저장 방식 | 가능한 일 | 금지·제한 |
|---|---|---|---|
| MAIN_ADMIN 최고관리자 | 기존 Django Group/RBAC | 조직 확인, 공급업체 연결, 조직 관리자 임명, 전체 사용자·운영 관리 | 기존 마지막 최고관리자 보호 유지 |
| 영양사 관리자 | ACTIVE 급식시설 소속의 is_manager | 자기 시설 구성원 승인·소속 정지, 영양사/재고/조리/조회 역할 설정, 초대 발급 | 다른 조직·시스템 관리자·조직 관리자 임명 불가 |
| 공급업체 관리자 | ACTIVE 공급업체 소속의 is_manager | 자기 업체 직원 승인·소속 정지·초대, 기존 수주·납품 업무 | 타 업체, 구매자 재고·검수 합격량, 전역 계정 관리 불가 |
| 일반 급식시설 구성원 | 기존 DIETITIAN/INVENTORY_MANAGER/COOK/VIEWER 다중 Group | 승인된 업무 역할에 따른 화면·업무 | 조직 소속과 시설 범위 추가 확인 |
| 일반 공급업체 구성원 | 기존 SUPPLIER + 검증된 SupplierMembership | 소속 업체 발주·수주·납품 | 타 업체 발주·구매자 내부 업무 불가 |
| 기존 SUB_ADMIN | 기존 전역 운영 관리자 Group | 기존에 명시적으로 승인된 전역 운영 권한 유지 | 조직 관리자로 자동 변환하거나 가입자에게 자동 부여하지 않음 |

‘조직 관리자’는 전역 `SUB_ADMIN`의 별칭이 아니다. 신규 조직 관리자를 승인해도 MAIN/SUB Group을 주지 않는다. 최고관리자가 별도 전역 운영 관리자 역할을 명시적으로 부여한 경우 기존 의미를 유지한다. 공급업체+전역 SUB 겸임의 기존 검수·재고 쓰기 제한 및 공급업체 포털 객체 필터도 유지한다.

## 회원가입 흐름

1. 영양사·급식시설 계열 또는 공급업체를 선택한다.
2. **새 조직 등록 신청** 또는 **기존 조직 초대 코드로 가입**을 선택한다.
3. 새 조직은 명칭을 입력한다. 같은 이름이어도 기존 조직에 자동 연결하지 않는다.
4. 공급업체는 기존 업체명·담당자·연락처 필수 입력을 유지한다.
5. 조직 관리자 희망자는 체크와 신청 사유를 입력한다. 신청은 임명이 아니다.
6. 공개 가입은 조직 정보가 서버에서 필수다. 숨은 `organization_flow` 값을 제거해도 우회할 수 없다.
7. 신규 조직 가입은 `ACCOUNT_APPROVAL_MODE=auto` 설정이라도 **계정/소속 PENDING**으로 시작한다. 기존 계정의 상태나 환경변수는 바꾸지 않는다. 조직 승인 경계를 우회하는 자동 업무 권한을 주지 않기 위한 신규 가입 계약이다.
8. 최고관리자가 조직을 확인하고, 필요한 조직 관리자를 명시적으로 임명한다.
9. 조직 관리자는 자신의 조직 일반 직원 소속을 승인하며 필요한 업무 역할을 지정한다. 정지·탈퇴·비활성 계정을 이 경로로 자동 복구하지 않는다.

조직이 없던 기존 로그인/서비스 계정은 그대로 보존한다. 기존 외부 클라이언트가 가입 폼에 POST한다면 이제 조직 신청 필드를 보내야 한다. 이 계약 변경 때문에 관련 기존 가입 테스트의 입력을 보완하고 즉시 로그인 기대를 승인 대기 기대로 변경했다. 관리자 권한 위조·계정 복구·기존 서비스 계정 register(auto/manual) 회귀는 유지했다.

### 초대

- 무작위 코드, SHA256 digest만 DB 저장.
- 3일 만료, 계정 하나의 신청에 한 번만 사용.
- 코드로 가입해도 소속 PENDING이며 관리자 권한을 자동 부여하지 않는다.
- 조직 종류가 맞아야 하며, 같은 조직 이름만 입력해서 가입할 수 없다.
- 발급 화면은 `never_cache`; URL query·감사 로그에 코드를 넣지 않는다.
- 현재 재발급은 가능하나 기존 코드의 취소 UI는 미구현이다. `revoked` 필드와 만료가 있으며 취소 UI는 후속 과제다.

## 조직과 기존 업무 연결

```text
Organization(FACILITY / SUPPLIER)
  ├─ OrganizationMembership → User
  │    ├─ status: PENDING / ACTIVE / REJECTED / SUSPENDED
  │    ├─ requested_manager: 신청 여부
  │    └─ is_manager: 최고관리자가 임명한 조직 관리 권한
  └─ OrganizationInvitation → 단일 사용자 소속 신청

공급업체 Organization.supplier → procurement.Supplier
procurement.Supplier.user → 원래 발주용 accounts.User
PurchaseOrder.supplier → 원래 발주용 accounts.User
직원 SupplierMembership.supplier → 같은 procurement.Supplier
```

공급업체 직원 계정이 각각 별도 발주처가 되지 않도록 기존 canonical 업체 계정/발주 FK를 보존한다. 최고관리자가 승인한 조직의 공급업체에 직원 포털 소속을 연결하며, 직원이 공급업체 ID를 제출해 임의 변경할 수 없다. 기존 업체 연결 심사 경로도 조직 계정의 재연결을 거부한다. 포털 조회 시 조직 연결과 실제 업체 연결이 다르면 추가로 차단한다.

시설 OrganizationScope는 단일 기존 시설만 명시적으로 지정한다. 확인 승인과 동시에 지정하거나 승인 후 별도 명시 동작으로 지정할 수 있다. 한 번 연결한 시설을 다른 시설로 임의 교체할 수 없다. 사업 데이터가 실제로 그 시설의 것인지 최고관리자가 먼저 확인해야 한다.

기존 legacy 계정은 자동 소속 배정을 하지 않아 기존 전역 접근이 남아 있다. 따라서 **신규 조직 경계가 모든 과거 계정까지 다기관 격리를 완료했다는 뜻은 아니다.** 실제 상용 다기관 운영 전에 시설 FK·전 계정 소속 전환·모든 URL/API/문서의 객체 범위 검사가 필요하다.

## 서버 검증과 감사

- 기존 AccessPolicy mutex를 공유하고 트랜잭션 및 select_for_update로 승인·역할 변경·초대 사용을 직렬화.
- 소속/조직 revision으로 동시 수정 거부.
- 조직 관리자는 MAIN/SUB, 본인, 타 조직 사용자, 조직 관리자 직책을 변경하지 못함.
- 마지막 활성 조직 관리자 해제·정지 차단. 기존 전역 사용자 관리 화면에서도 같은 보호 적용.
- 회원가입 POST의 role/is_staff/is_superuser/is_manager 값은 권한으로 반영하지 않음.
- 정지/거절 시 사유 필수. 계정 정지와 소속 정지를 구분하며 소속 정지는 즉시 업무 capability를 차단.
- 조직 승인·초대 발급·소속 심사·거부를 AccessAudit에 기록. 소속 심사는 역할/상태의 변경 전후를 기록.
- 조직 관리자는 자기 조직의 최근 처리 이력만 조회. 민감 자격증명·초대 코드는 감사 기록에 없음.

## UI와 진입점

- `/accounts/signup/`: 가입 유형, 새 조직/초대 가입, 조직 관리자 신청. JS는 관련 입력의 펼침만 담당하며 서버 검증은 독립적이다.
- `/accounts/organizations/`: 최고관리자는 조직 목록, 일반 계정은 자기 조직만 표시.
- `/accounts/organizations/<pk>/`: 조직 확인·업체 연결·조직 관리자 임명·직원 승인/정지·초대·처리 이력.
- 공통 헤더, 업무 영역 선택, 최고관리자 사용자 목록에서 진입 가능.
- 공공기관 UI와 기존 레이아웃 재사용. 별도 프레임워크·API 인증·추론 로직 변경 없음.

## 모델 및 migration

`accounts/0005_organization_organizationinvitation_and_more.py`는 다음4개 테이블을 추가한다.

- Organization
- OrganizationMembership
- OrganizationInvitation
- OrganizationScope

기존 User·발주·재고 테이블의 데이터를 변경하거나 기존 사용자에 조직을 자동 부여하지 않는다. 기존 procurement.Supplier를 참조하므로 `procurement/0013_repeated_deliveries`에 의존한다. 관련 레코드는 PROTECT로 연결한다.

이 migration의 역적용은 새 조직 관련 테이블이 **모두 비어 있을 때만** 허용한다. 데이터가 있으면 IrreversibleError로 중단하여 이력 삭제를 막는다. 사용 중 문제는 전진 수정 또는 검증된 전체 백업 복원 계획이 필요하다. 이력 있는 실 DB에 migration rollback을 바로 실행하면 안 된다.

기존 Preview 백업을 작업용 MariaDB에 복원해 migration 적용 → 빈 신규 테이블 역적용 → 재적용을 확인했다. 이전 업무·사용자 행의 해시는 모두 같았다. `django_migrations`, 신규 권한·콘텐츠타입 metadata 추가는 비교 대상에서 명시적으로 제외했다. 사용 중 롤백 차단은 별도 회귀 테스트로 검증했다. 실제 Preview DB에는 실행하지 않았다.

## 검증 결과

최종 테스트 결과는 아래 증거 로그를 따른다.

- `verification/organization-roles-20261118/sqlite.log`
- `verification/organization-roles-20261118/mariadb.log`
- `verification/organization-roles-20261118/javascript.log`
- `verification/organization-roles-20261118/browser.json`
- `verification/organization-roles-20261118/migration-compatibility.json`

| 검증 | 실제 결과 |
|---|---|
| 전체 SQLite | 총472: 462통과·10skip·실패0 |
| 전체 MariaDB | 총472: 469통과·3skip·실패0 |
| 신규 조직 테스트 | 29개 포함. SQLite의 동시성1개는 skip, MariaDB에서 실행·통과 |
| Django check / migration drift | 양쪽 성공·추가 미작성 migration 없음 |
| 기존 JS 회귀 | 16통과·실패0 |
| 격리 Chromium | 8개 업무 검증 지점 통과·pageerror0 |
| 기존 백업 migration 호환성 | 기존 사용자·업무 행 보존, 빈 테이블 롤백·재적용 성공 |
| 이미지 빌드 | organization-dev-20261118 앱 이미지 성공. Preview 태그/컨테이너 미변경 |

신규29개는472개에 포함된다. DB별 실행과 브라우저 단계를 합산하지 않는다. 최초466개 회귀 후 마지막 관리자 전역 화면 우회, 기존 공급업체 연결 심사 우회, 전역 관리자 호환·감사 기록 회귀를 순차 추가해 최종472개를 다시 실행했다. 과거 중간 로그는 최종 결과와 구분해 보존했다.

초기 조직 테스트의 잘못된 URL 이름(portal_order)을 실제 portal_detail로 수정했다. 브라우저 첫 실행은6개 지점까지 통과했으나 발주 목록에 업체명 텍스트가 있으리라는 잘못된 테스트 가정으로 중단했다. 실제 소속 발주 #1 및 상세 재료를 확인하도록 정정하고 마지막2개를 이어서 검증했다. 결과는 총8개이며 하나의 무중단 실행으로 표현하지 않는다. 실제 현업 사용자 인수 시험은 하지 않았다.

## 수정 파일

신규: `accounts/organizations.py`, `accounts/organization_views.py`, `accounts/migrations/0005_organization_organizationinvitation_and_more.py`, `templates/accounts/organizations.html`, `templates/accounts/organization_detail.html`, `static/js/organization-signup.js`, `integration_tests/test_organizations.py`.

확장: `accounts/models.py`, `access_service.py`, `rbac.py`, `views.py`, `urls.py`, `workspaces.py`, `context_processors.py`, `procurement/portal_services.py`, `templates/base.html`, `templates/accounts/signup.html`, `templates/accounts/manage_users.html`.

변경된 계약에 맞춰 입력·기대값을 보완한 기존 테스트: `test_access_management.py`, `test_account_recovery.py`, `test_supplier_portal.py`, `test_service_verification.py`, `test_tutorial.py`. 기존 미커밋 변경은 삭제하거나 초기화하지 않았다.

## 남은 작업과 배포 전 결정

1. 최고관리자가 기존 업무 데이터의 실제 소유 시설을 확인해야 한다. 이번 작업은 시설을 임의로 만들거나 실제 admin 계정·권한을 변경하지 않는다.
2. 기존 계정의 시설/업체 소속을 조사하고 명시적으로 이전하는 도구가 필요하다. 자동 추정 배정은 하지 않는다.
3. 여러 시설의 동시 내부 업무 지원은 도메인별 organization FK와 객체 권한 검증, 데이터 이관 계획이 필요하다. 현재는 추가 시설 내부 접근 차단 상태다.
4. 시설·업체 실체와 담당자의 대표 권한을 어떻게 증빙할지 현업 정책 확정 필요. 이메일을 입력했다고 인증 완료로 표시하지 않는다. SMTP는 기존 미설정 상태 유지.
5. 공급업체 조직은 기존 canonical 업체 프로필을 최고관리자가 선택해야 한다. 프로필이 없으면 기존 거래처 등록 기능으로 먼저 준비한다.
6. 소속 변경/이직, 여러 조직 겸임, 조직 전체 정지·후임 관리자 승계 UI, 초대 취소 UI는 후속 과제다. 현재 계정당 조직1개이며 기존 업무 다중 역할은 유지.
7. Preview 배포 시 새 DB 백업·복원 검증, 기존 계정 보존, migration 적용, 조직 승인 흐름 공개 HTTPS 점검이 필요하다. 이번에는 배포 승인으로 해석하지 않았다.
8. 공유 JSON 적재는 계속 제외. 조직 모델을 추가해도 빠진 식재료 마스터나 원본 FK 대응이 자동 복구되지 않는다.

## 스크린샷

`verification/organization-roles-20261118/screenshots/`:
- `01-main-organization.png`: 최고관리자 시설 승인·관리자 임명
- `02-facility-admin.png`: 영양사 관리자의 직원 승인
- `03-supplier-admin.png`: 공급업체 관리자 소속 관리
- `04-signup-mobile.png`: 모바일 가입 화면

모두 격리 합성 데이터 화면이다. 공개 서비스가 바뀌었다는 증거로 사용하지 않는다.

## 후속: 사용자 승인 후 Preview 배포

위 미배포 표기는 로컬 구현 완료 시점의 기록이다. 이후 사용자 배포·지정 계정 비밀번호 설정 승인으로 실제 Preview에 적용했다. 최종 상태와 권한 검증은 [배포 보고서](ORGANIZATION_PREVIEW_DEPLOYMENT_20261118.md)를 참조한다.
