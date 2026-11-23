# 동료 피드백 Preview 실제 반영 — 2026-11-17

## 원인과 실제 적용

동료가 같은 문제를 계속 본 원인은 앞선 수정이 로컬/격리 검증에만 있었고, Docker Preview는 이전 이미지를 실행하고 있었기 때문이다. 사용자의 반영 확인 요청에 따라 **이번에는 Preview 전용 Docker를 갱신하고 공개 HTTPS에서 직접 확인**했다.

- 주소: https://ui.jinnuu.site / 기존8011
- 프로젝트: `snp-ui-preview`
- 이미지: `snp-ui-preview-web:feedback-20261117`, `snp-ui-preview-proxy:feedback-20261117`
- 교체: web/recovery-mail/proxy
- 보존: Preview DB/cache,8000/8007/8010, 기존 계정·비밀번호·권한·업무 데이터·비밀 환경설정·Cloudflare 설정
- 현재5개 Preview 서비스 모두healthy
- 새 migration/스키마 변경 없음
- `feature/ui-redesign-three-modes`의 검증된 working tree를 빌드. HEAD `da41711`은 그대로이며 이번 작업을 원격push하거나 안정 브랜치에 병합하지 않았다.

## 공개 주소에서 확인한 사항

| 동료 피드백 | 실제 공개 확인 |
|---|---|
| 예측 결과 raw 입력 feature | 기존 예측 결과 상세에서 feature 카드 및 내부 특성 키가 보이지 않음 |
| 발주 최종 지급액 UI | 본문/합계 모두8열. 최종 지급액은 중립적인 미확정·정산 검토 표시 |
| 식재료 산출 조회 | 공개 페이지에서 날짜/끼니 필터·최종 확정 기준·현재고 및 실제 재료 행 렌더링. 실제 당일 계산13품목·3끼·오류없음 |
| 식자재 현재 잔량 | 실제 목록에 현재고/단위 열 표시 |
| 주간 예측 보고서 열 폭 | 실제9개 열 모두 문서 안에 표시되고 메뉴 열200px 이상 확보 |
| 하루 단위 최종 확정 | 실제 날짜의 하루 확정 폼 존재. 실제 업무 데이터에 POST하지 않음; 저장/원자성은 격리 검증 |
| AI 예상 인원 제안 | 특정 날짜·끼니 선택에 맞는 실제 AI 참고값이 예상 입력란에 제안됨. GET만으로 최종값을 바꾸지 않음 |
| 공급업체 수주 관리403 | 확인 완료된 기존 합성 공급업체의 실제 HTTPS 로그인 후 HTML/API200. 대기 계정은 아래 안내와 데이터 제한으로 구분 |

그 외 날짜·끼니 필터 자동 조회, 납품·검수 날짜, 달력 날짜 정렬, 재고 수정 복귀, 검수일지 같은 조건 품목 합산, 조리지시서 직접 입력 비고/짧은 규격 및 공통 식단 등록 탭도 코드에 포함돼 있다. 근거와 제한은 개별 구현 보고서에 기록했다.

### 공급업체 승인 상태

소속 확인 대기를 자동 승인하지 않았다. 실제 저장된 대기 계정에 대해 읽기 전용 View 호출로 HTML200(소속 안내), 데이터 API403을 확인했다. 이 계정의 비밀번호를 추측하거나 실제 로그인하지 않았다. 확인 완료된 시범 공급업체의 로그인/HTML/API200은 실제 Chromium으로 확인했다. 다른 업체 자료 접근 제한은 격리 테스트로 유지했다. 대기 상태에서는 관리자에게 업체 연결 승인을 받아야 실제 발주 데이터를 볼 수 있다.

## 보류 범위

- 사용자 답변 ‘그건 나중에’에 따라 **새 레시피 CSV 형식 및 CSV 등록 시안은 현재 활성 코드/배포에서 제외**했다. 작업 patch/테스트 원본은 `docs/analysis/deferred/RECIPE_CSV_20261117.patch`, `RECIPE_CSV_TESTS_20261117.py.txt`에 보존했다. 현행 XLS/XLSX의 사용완료 메뉴 보호/소량 배합 정밀도 수정은 독립 안전성 수정으로 유지했다.
- 한글 식단은 사용자의 선택대로 HWP와 HWPX 둘 다 지원 목표다. 실제 파일 예시를 받아 매핑·검토·확정 흐름을 구현할 예정이며 아직 지원 완료라고 표시하지 않는다.
- 월간 관리 화면은 공통 탭/안내/기존 캘린더·업로드 연결이며 별도의 새 월간 직접 편집기를 구현했다고 주장하지 않는다.
- 중복 식재료는 실제 Preview 진단 후보0개로 삭제하지 않았다. 다른 데이터셋은 참조/규격/업체 확인 후 처리해야 한다.

## 배포 전후 게이트

1. 기존 web/proxy/mail 이미지를 `pre-feedback-20261117` 태그로 보존했다.
2. 최신 SQL 백업을 `.ui-preview/backups/`에0600으로 저장하고, 백업 전후 모든 테이블 fingerprint 일치를 확인했다. SQL과 비밀값은 이미지/Git에 넣지 않았다.
3. 새 tmpfs MariaDB에 복원해 모든 원본 테이블 일치를 확인하고, candidate의 migration/계정 seed가 기존 계정·비밀번호·권한을 바꾸지 않음을 검증했다.
4. 후보 이미지와 실제 시험한 working tree의 runtime 파일 해시 일치를 확인했다.
5. CSV 보류를 반영한 전체 회귀를 다시 통과한 뒤 적용했다. 배포 직전 실제 DB가 검증한 백업과 같은지도 재검사했다.
6. 실제 실행 후 정상 로그인으로 발생하는 세션/last_login을 제외한 모든 원래 테이블의 행 수·fingerprint 일치를 확인했다. 업무 데이터·비밀번호·권한 변동 없음.
7.8000/8007/8010 및 Preview DB/cache의 컨테이너ID·이미지·시작시각·마운트·포트가 유지됨을 확인했다. 기존 비밀 파일/환경 파일의 byte fingerprint도 유지됐다.
8. 이번 검증의 tmpfs 복원 DB/Redis/내부 네트워크만 소유 라벨 확인 후 정리했다.

적용 명령:

```sh
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env \
 -f compose.ui-preview.yml config --quiet
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env \
 -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy
```

Compose 기본 이미지 태그 `three-modes`도 검증된 candidate를 가리키게 해 다음 재시작에서 구버전으로 돌아가지 않게 했다. rollback 시 원래 이미지 태그와 동일한 env/DB를 사용하며 DB 초기화/볼륨 재생성을 하지 않는 계획이다.

## 실제 검증 결과

증거: `verification/feedback-deploy-20261117/`.

| 검증 | 결과 |
|---|---|
| 실제 반영 대상 전체 SQLite | **429개:420통과·9skip·실패0** (`sqlite.log`) |
| 실제 반영 대상 전체 MariaDB | **429개:426통과·3skip·실패0** (`mariadb.log`) |
| check / migration drift | 두 환경 성공, 추가 migration 없음 |
| TypeScript/Vite·JavaScript | 빌드 성공, JS20개 통과(개별 피드백 폴더 로그) |
| 백업 복원/seed | 성공 (`restore-verification.json`) |
| 공개 Chromium | **10개 검증 지점 통과**, pageerror0 (`browser-public.json`) |
| 공개 읽기 전용 상태 | 산출13품목/3끼, 대기 공급업체200안내/API403 (`live-readonly.json`) |
| 업무 데이터·계정 보존 | 세션/last_login 외 동일 (`data-preservation.json`) |
| 서비스 보호·건강 | 보호 대상 동일, Preview5개healthy (`service-protection.json`, `health.json`) |
| 임시 자원 정리 | 현재 작업 자원만 제거 (`cleanup.json`) |

공개 검증은 기존 합성 계정 로그인과 업무 GET에 한정했다. 실제 식수 확정·발주·검수·재고 변경은 하지 않았다. 브라우저 체크포인트와 Django 케이스/DB별 중복 실행을 합산하지 않는다. SQLite 동시성 skip은 MariaDB에서 검증했고, MariaDB3skip은 SQLite 전용 전시 seed 성공 테스트다. CSV 보류 전433개 결과를 현재 배포 결과로 대신하지 않았다.

스크린샷은 같은 증거 폴더의 `screenshots/01-prediction.png`부터 `08-headcounts-mobile.png`까지다. 현재 사용자는 Ctrl+Shift+R로 기존 캐시/페이지를 새로고침해야 한다. 개별 실패 날짜/끼니가 다시 발생하면 해당 조건으로 추가 조사한다.
