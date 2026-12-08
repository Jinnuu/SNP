# 조직 관리자·회원가입 Preview 배포 및 승인된 계정 구성

## 배포 결과

2026-11-18 사용자 배포 승인 및 지정 계정/비밀번호 설정 요청에 따라 Preview에 적용했다. 브랜치 `feature/ui-redesign-three-modes`, 기준 HEAD `da41711dae488768ab56597345478c8b42c73778`, 기존 미커밋 작업 보존. push·안정 브랜치 변경 없음.

접속: https://ui.jinnuu.site/accounts/login/

| 아이디 | PK | 권한 | 소속/접근 범위 |
|---|---:|---|---|
| admin | 1 유지 | 기존 MAIN_ADMIN, superuser/staff 유지 | 전체 관리 |
| NUTRITION_ADMIN_USERNAME | 12 신규 | DIETITIAN + 영양사 조직 관리자, staff/superuser 아님 | SNP Preview 급식시설, 기존 단일 시설 업무 |
| SUPPLIER_ADMIN_USERNAME | 13 신규 | SUPPLIER + 공급업체 조직 관리자, staff/superuser 아님 | QA[A]/식품(Supplier1, 원래 발주용 User3) 및 그 업체의 수주·납품 |

세 계정 비밀번호는 사용자가 지정한 값으로 설정했다. **비밀번호·해시·토큰은 이 보고서와 Git에 기록하지 않는다.** 기존 admin 비밀번호 변경은 이번 사용자 명시 승인에 따른 예외다. 다른 기존 사용자 비밀번호는 유지했다. admin의 이메일·속성·PK·기존 그룹과 연결은 보존했다. 계정 수는11→13, 유효 최고관리자 수는 동일하다.

기존 admin 세션은 비밀번호 변경에 따라 재로그인이 필요할 수 있다. 초기 bootstrap은 기존 계정 비밀번호를 덮어쓰지 않으며, 구성 이후 bootstrap 재실행의 보존 여부도 격리 복원본에서 확인했다. 기존 bootstrap secret/env 파일 자체는 변경하지 않았다.

## 적용한 코드·스키마

- 조직/소속/초대/단일 기존 시설 범위 테이블4개 추가(`accounts/0005`).
- 새 조직/초대 가입, 조직 관리자 신청, 최고관리자 조직 확인·임명, 자기 조직 직원 관리 화면 적용.
- 조직 관리자 권한과 기존 전역 SUB_ADMIN 구분.
- 마지막 관리자 보호 및 기존 전역 사용자/업체 연결 경로의 우회 차단.
- 공공기관 UI·기존 업무 URL·AI 모델 유지.

여러 급식시설의 모든 업무 데이터를 분리한 다기관 서비스가 된 것은 아니다. 기존 내부 업무는 명시적으로 지정한 한 시설에만 연결한다. 기존 legacy 계정의 소속을 임의로 변경하지 않았다.

## 사전 검증·배포 순서

1. 실제 계정과 업체 연결 읽기 전용 확인: admin만 존재, 두 새 계정 없음, 조직 테이블 없음.
2. 최신 Preview DB 백업과 이전 이미지 태그 확보. 백업은 `.ui-preview/backups/pre-feedback-20261118-orgdeploy-0.sql`이며 비공개/권한600으로 보관.
3. 최신 소스의 앱·프록시 이미지 빌드.
4. 임시 MariaDB에 백업 복원, 원래 테이블 fingerprint 일치 확인.
5. 신규 migration·시작 bootstrap 이후 기존 사용자와 업무 행 보존 확인. 신규 권한/콘텐츠타입/migration metadata는 예상 변경으로 분리.
6. 복원본에서 실제 적용할 계정 구성 dry-run→적용→재적용 검증. 계정 복제·중복 조직 생성 없이 idempotent.
7. 이전472개 회귀 로그와 이미지/로컬 runtime 소스 hash 일치 검증 후 Preview만 교체.
8. 실제 Preview에서 계정 dry-run, 승인된 단일 트랜잭션으로 두 계정·소속 구성 및 세 비밀번호 설정.
9. 공개 HTTPS에서 세 계정 로그인 및 권한·소속 범위 확인.
10. 기존 업무·계정·외부 서비스 보존 점검 후 작업용 DB/cache/network 정리. 일시 비밀번호 입력 파일 삭제.

복원 검증 중 최초 whole-schema 도구가 새 조직 테이블 생성 전에 RBAC 조회를 해 실패했다. 순수 테이블 fingerprint 검사→migration→RBAC/계정 보존 검사로 순서를 수정하고 재검증했다. 계정 rehearsal 최초 시도는 Docker stdin 미연결로 비밀번호가 전달되지 않아 안전하게 중단됐고, `-i`를 추가해 정상 검증했다. 이 실패 시점에는 실제 Preview 계정 변경이 없었다.

## 실행 및 이미지

```sh
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml config --quiet
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy
```

- 적용: `snp-ui-preview-web:feedback-20261118-orgdeploy`, `snp-ui-preview-proxy:feedback-20261118-orgdeploy`와 `three-modes` 별칭 동기화.
- 롤백용: `snp-ui-preview-web/proxy/recovery-mail:pre-feedback-20261118-orgdeploy` 태그.
- 호스트8011, 기존 Preview DB/cache 컨테이너·볼륨 유지.
- migration은 추가적이며 사용 중 조직 테이블의 역적용은 이력 보호로 거부된다. 장애 시 이미지 복귀와 DB 복원은 별도 절차다. 사용 중 DB를 무조건 되돌리지 않는다.

## 테스트와 실제 증거

| 검증 | 결과 | 증거 |
|---|---|---|
| 검증된 동일 소스 SQLite | 총472:462통과·10skip·실패0 | `verification/organization-roles-20261118/sqlite.log` |
| 검증된 동일 소스 MariaDB | 총472:469통과·3skip·실패0 | 같은 경로 `mariadb.log` |
| 기존 JS | 16통과 | 같은 경로 `javascript.log` |
| 격리 브라우저 | 8개 검증 지점 통과 | 같은 경로 `browser.json` |
| 이번 최신 백업 복원 | 성공·기존 사용자/업무 보존 | `verification/feedback-deploy-20261118-orgdeploy/restore-verification.json` |
| 이번 구성 rehearsal | dry-run, 적용, 재실행 중복 방지 | `verification/organization-deploy-20261118/rehearsal-accounts.json`, `rehearsal-repeat.json` |
| 실제 계정 구성 | admin PK1·권한 유지, 계정2개 추가 | `live-accounts.json`, `account-preservation.json` |
| 공개 Chromium | 5개 검증 지점 통과·pageerror0 | `browser-public.json` |
| 업무 보존 | 기존 식단·레시피·발주·검수·재고·예측 내용 동일 | `data-preservation.json` |
| 자원/환경 보존 | 8000/8007/8010 및 Preview DB/cache 동일, 기존 env/secret 동일 | `service-protection.json`, `health.json` |
| cleanup | 작업용 컨테이너2개/네트워크1개 및 일시 비밀번호 입력 파일 제거 | `cleanup.json` |

472개 전체 회귀는 배포 직전 검증된 동일 runtime 소스의 결과를 재사용했고, 이번 배포 때문에 같은 전체 회귀를 또 실행한 것으로 표현하지 않는다. 이번에 새로 실행한 것은 최신 백업 복원, 계정 구성 rehearsal/실제 구성, 공개 브라우저 및 보존 검사다.

### 공개 검증 상세

- admin: HTTPS 로그인, Secure/HttpOnly 세션, 최고관리자 화면 및 조직2개 표시.
- NUTRITION_ADMIN_USERNAME: HTTPS 로그인, 자기 시설 직원 관리 버튼, 재고/식수 업무 조회200, 전역 사용자 관리403.
- SUPPLIER_ADMIN_USERNAME: HTTPS 로그인, 자기 업체 조직 관리, 자기 발주2번200, 타 업체 발주1번404, 구매자 재고/전역 사용자 관리403.
- 공개 로그아웃 정상.
- 모바일 회원가입 조직 신청 및 공급업체 입력 펼침·가로 넘침 없음. 실제 공개 신규 가입 제출은 하지 않았다.

보존 검사에서 전체 supplier membership 테이블의 차이는 승인된 새 공급업체 관리자 연결1개였다. 이 신규 계정의 행을 제외하면 모든 기존 업체 소속 행 fingerprint가 원본과 같음을 별도로 검증했다. 이를 업무 데이터 손상으로 처리하거나 전체 테이블을 무조건 무시하지 않았다.

허용된 변화는 요청한 사용자·그룹 연결·계정 설정 감사 기록·조직 관련 신규 행·migration/권한 metadata와 정상 로그인 세션/last_login이다. 그 외 실제 발주·검수·재고·식단 수치는 변경하지 않았다. 공유 JSON도 적재하지 않았다.

## 스크린샷

`verification/organization-deploy-20261118/screenshots/`:
- `01-main-organizations.png`
- `02-nutrition-admin.png`
- `03-procurement-admin.png`
- `04-public-signup-mobile.png`

최종 상태: Preview5개 healthy. 원격 push 없음. 변경사항은 기존 미커밋 작업과 함께 로컬에 남아 있다. 전체 기능·한계는 [구현 보고서](ORGANIZATION_ROLES_SIGNUP_20261118.md)를 따른다.
