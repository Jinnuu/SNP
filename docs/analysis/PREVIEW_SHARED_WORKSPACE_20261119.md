# Preview 공통 업무 데이터 및 영양사 자동 승인

## 요청과 범위

사용자 확인: 영양사·관리자, 특히 demo 계열/관리자/sample-user-a가 같은 데이터를 사용할 수 있어야 한다. 영양사 신규 가입은 즉시 승인한다. 공급업체의 타 업체 발주·금액 공유는 요청 범위에 포함하지 않는다.

- Preview만 공통 업무 공간으로 취급한다.
- 기존 식단·메뉴·레시피·식수·재고·수불·발주 자료를 복제하거나 작성자를 바꾸지 않는다.
- 이미 공통 테이블을 사용하고 있었지만 신규 조직 회원은 최초 지정 시설 외에는 업무 권한이 차단됐다. 이 Preview 조직 범위 제한만 해제한다.
- 역할별 조회/수정 권한은 유지한다. 조회 전용 사용자는 수정 불가, 공급업체는 자기 회사 포털만, 최고관리자/운영관리자 범위는 그대로다.
- 계정 또는 조직 회원이 정지/승인 대기 상태이면 공유 설정으로 우회하지 않는다.
- 발주 확정 등의 별도 작성자/관리자 책임 확인과 중복 요청키 보호는 변경하지 않는다.

## demo 원인 및 처리

실제 조사 당시 demo: User14, NUTRITIONIST/DIETITIAN, 계정 PENDING·비활성, 소속 시설 PENDING, 소속 회원 PENDING. 비밀번호 문제가 아니라 3중 승인 대기였다.

사용자 요청에 따라 기존 approve_organization/review_member 서비스를 원자적 트랜잭션에서 사용했다. 시설 승인→회원 승인→기존 계정 활성화. 관리자 역할 및 조직 관리자 권한은 부여하지 않았다. 비밀번호·이메일·기존 PK를 변경하지 않았다. 기존 감사 로그에 처리 사실과 사유를 기록했다.

sample-user-a는 조사 당시부터 ACTIVE·활성 DIETITIAN이며 조직 소속 없이 기존 공통 데이터를 이용하는 계정이었다. 변경하지 않았다.

## 신규 가입 정책

Preview의 SNP_DIETITIAN_AUTO_APPROVAL 설정이 켜진 경우:
- 영양사 계정은 ACTIVE로 가입한다.
- 새 급식시설과 회원 연결도 ACTIVE로 만든다.
- ‘조직 관리자 신청’을 선택해도 관리자 권한은 부여하지 않고 신청으로만 보관한다.
- 기존 조직 가입은 계속 유효한 초대 코드가 필요하다.
- 공급업체는 기존 계정 승인 및 업체 소속 검증을 유지한다.
- 잘못된 가입/초대 코드로 트랜잭션이 실패하면 계정이나 시설을 부분 생성하지 않는다.
- 기존 다른 승인 대기/정지 계정을 일괄 활성화하지 않았다.

두 설정은 config/preview_settings.py에서만 기본 활성화되며 운영 설정에 자동 적용되지 않는다:
- SNP_SHARED_WORKSPACE ← SNP_PREVIEW_SHARED_WORKSPACE (기본1)
- SNP_DIETITIAN_AUTO_APPROVAL ← SNP_PREVIEW_DIETITIAN_AUTO_APPROVAL (기본1)

## 변경 파일

accounts/organizations.py: Preview 공통 업무 범위 및 일반 영양사 시설/회원 자동 승인.
accounts/rbac.py: Preview 영양사 자동 승인 판정.
accounts/access_service.py: 영양사 등록 승인 예외, 기존 공급업체/운영 정책 유지.
accounts/views.py, templates/accounts/signup.html: 가입 정책 안내.
config/preview_settings.py: Preview 전용 설정.
integration_tests/test_shared_workspace.py: 교차 시설 조회, 권한 보존, 정지/대기 차단, 공급업체 차단, 운영 범위 유지, 영양사 가입/로그인/권한 상승 차단, 공급업체 대기 테스트7개.

신규 migration 및 데이터 복제 없음. demo 승인 외 기존 계정 데이터 변경 없음.

## 검증 및 적용

최종 실행 수치/서비스 상태는 아래 완료 기록에 추가한다. 증거 디렉터리 verification/shared-workspace-deploy-20261119/.

격리 Chromium에서는 새 영양사 가입→즉시 로그인→신규 시설에서 공통 메뉴/재고 조회→관리자 화면403을 확인했다. 공개 서비스에 시험용 신규 계정을 생성하지 않는다.

초기 새 회귀 테스트의 식재료 조회 assertion은 기본 페이지에 모든 품목이 표시된다고 가정해 실패했다. 페이지네이션을 고려해 실제 검색 조건으로 같은 공유 품목을 두 계정에서 조회하도록 테스트를 수정했다. 제품 권한 요구사항이나 기대 데이터는 변경하지 않았다.

## 완료 검증 기록

- SQLite 전체515개: 505 pass,10 skip,실패·오류0.
- MariaDB 전체515개: 512 pass,3 skip,실패·오류0.
- Django check 통과, makemigrations --check --dry-run 변경 없음.
- 격리 Chromium5지점: 가입→즉시 로그인→별도 신규 시설의 공통 메뉴 조회→재고 조회→실제 관리자 URL /accounts/manage/ 403. 공개 서비스에 새 계정을 만들지 않았다.
- 실제 Preview demo/admin/NUTRITION_ADMIN_USERNAME/sample-user-a의 계정 활성·승인 상태와 식단/재고 조회 권한을 확인했다. demo 비밀번호를 알지 못하므로 해당 계정의 실제 비밀번호 로그인은 수행하지 않았다.
- 기존 DB/cache 및 8000/8007/8010 컨테이너의 ID·이미지·시작 시각·마운트·포트 동일. 기존 비밀 파일 해시 동일.
- web/recovery-mail/proxy만 전용 Compose 프로젝트에서 갱신. 데이터 migration 없음.
- 비공개 백업·격리 복원 fingerprint 일치 확인 후 배포. 롤백 이미지 태그 pre-shared-workspace-20261119 보존.
- 작업 브랜치 feature/ui-redesign-three-modes, 기준 HEAD da41711. 기존 미커밋 변경 보존. 원격 push 및 sprint-final 변경 없음.

공개 HTTPS 재검증3지점 통과: 영양사 즉시 로그인 안내, 기존 영양사 로그인, 메뉴/재고/식수 조회. 배포 직후 첫 브라우저 요청은 ERR_NETWORK_CHANGED로 종료됐으며 서비스 healthy 후 새 브라우저로 재검증해 통과했다. Preview5개 healthy 확인. 소유 라벨을 확인한 격리 자원과 테스트 비밀 파일만 정리했다. 공개 신규 가입은 실행하지 않았으며 실제 demo의 비밀번호 로그인 여부는 미검증이다.
