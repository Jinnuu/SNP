# 월간 식단 UI·레시피 예외 처리 Preview 배포 — 2026-11-19

## 결과

사용자의 “해” 배포 승인에 따라 **snp-ui-preview 프로젝트만** 반영했다. 접속: https://ui.jinnuu.site

- 일간/주간/월간 메뉴가 동일한 월간 달력 및 편집 모달 사용.
- 레시피 수량 누락 등록, 명시적 총량÷식수 계산, 기존 기준량 보호, 미입력 표시/계산 차단.
- 구형 XLS의 반복 빈 열 제목 오류 수정.
- 이전 요청의 HttpRequest 타입 검사 로깅 필터도 최신 소스에 포함.
- 기존 Civic UI, 인증·승인 정책, 조직/공급업체 포털, AI 모델 유지.
- **강훈 JSON 실제 적재 및 추가 브랜치 병합은 수행하지 않았다.**

브랜치 feature/ui-redesign-three-modes, HEAD da41711. 기존 미커밋 변경을 보존했고 push/안정 브랜치 병합/새 커밋은 없다.

## 배포 순서와 복구 준비

1. 기존 서비스 ID·시작 시각·이미지·mount·포트 및 env/secret fingerprint 보존.
2. Preview 최신 DB single-transaction 백업. 백업 전후 whole-schema fingerprint 일치 확인.
3. 이전 이미지에 롤백 태그 보존.
4. 최신 앱/프록시 이미지 빌드.
5. 임시 MariaDB에 백업 복원 후 전체 원래 테이블 fingerprint 일치 확인.
6. 복원본에 migration 적용, bootstrap 재실행 시 기존 User 행·비밀번호 및 권한 유지 확인. 누락 계정 생성/secret 요청이 있으면 검증 실패하도록 구성.
7. 빌드 이미지와 로컬의 실제 runtime 파일 hash 전체 일치 확인. 직전 최종490개 회귀 결과 확인. 배포 직전 실제 DB가 백업 이후 바뀌지 않았는지 재확인.
8. web/recovery-mail/proxy만 재생성. 기존 DB/cache/볼륨/네트워크 유지.
9. 실제 스키마·계정/업무 보존, 공개 HTTPS Chromium 검증.
10. 작업용 복원 DB/Redis/network만 라벨 확인 후 정리.

비공개 백업: `.ui-preview/backups/pre-monthly-recipe-20261119-0.sql` (권한600). env/secret 원본은 변경하지 않았다. 백업과 비공개 점검 파일은 Git에 포함하지 않는다.

이미지:
- snp-ui-preview-web:monthly-recipe-20261119
- snp-ui-preview-proxy:monthly-recipe-20261119
- Compose가 참조하는 three-modes 별칭도 위 이미지로 동기화.
- 이전 이미지: snp-ui-preview-web/proxy:pre-monthly-recipe-20261119

실행:

```sh
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml config --quiet
docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy
```

전체 down/up 또는 DB/볼륨 초기화는 실행하지 않았다. 코드 롤백 시 이전 이미지를 이용하되, 새로 저장된 미입력 레시피가 있다면 무조건 역 migration하지 않는다. 0008의 역적용은 NULL 레시피가 남으면 거부한다. 백업 복원 역시 배포 후 업무 입력 손실 여부를 검토한 별도 복구 절차가 필요하다.

## 실제 migration / 데이터 보존

적용:
- meals.0007_menu_nullable_cooking_notes
- meals.0008_recipe_nullable_required_amount

실제 information_schema에서 cooking_notes/required_amount 모두 nullable=YES, pending migration0 확인. 기존 행 값을 바꾸거나 삭제하지 않았다.

배포 전후 fingerprint 비교에서 차이는 django_migrations 57→59건뿐이었다. User 비밀번호·이메일·권한/조직 연결을 포함한 다른 테이블 fingerprint는 동일했다. 공개 로그인·로그아웃에 따른 session 및 last_login은 보존 비교에서 제외했다. 실제 식단·발주·검수·재고·조리 입력은 수행하지 않았다.

my-capstone(8000), my-capstone-sprint7(8007), snp-presentation(8010), Preview DB/cache의 컨테이너 ID·시작 시각·이미지·mount·포트 모두 기존과 같았다. 기존 env/secret fingerprint도 동일했다. 최종 Preview5개 healthy, 호스트8011 유지. Cloudflare 설정 변경 없음.

## 테스트 / 증거

직전 검증한 동일 소스 결과를 재사용했으며, 이번 배포 때 전체490개를 새로 돌렸다고 주장하지 않는다.

| 구분 | 결과 | 증거 |
|---|---|---|
| 동일 소스 SQLite 전체 |490:480통과·10skip·실패0|verification/monthly-recipe-20261119/sqlite-release.log|
| 동일 소스 MariaDB 전체 |490:487통과·3skip·실패0|같은 경로 mariadb-release.log|
| JS |16통과|같은 경로 javascript.log|
| 격리 브라우저 쓰기 흐름 |8검증 지점·pageerror0|같은 경로 browser.json|
| 이번 최신 백업 복원·계정 보존 |PASS|verification/monthly-recipe-deploy-20261119/restore-verification.json|
| 이번 실제 업무/비밀번호 보존 |PASS, migration metadata만 변화|data-preservation.json|
| 이번 기존 자원·secret 보존 |PASS|service-protection.json|
| 이번 공개 HTTPS Chromium |10검증 지점·pageerror0|browser-public.json|

공개 검증은 기존 합성 시범 영양사 계정으로 실제 로그인/로그아웃했다. 등록·발주·검수·재고 변경은 하지 않았다.

공개10개: 로그인, Secure/HttpOnly 세션 유지, 월간 달력, 주간 공통 달력, 일간 편집 창, 새 업로드 안내, 기존 식재료 검색 GET API, 고정 Civic UI, 모바일390px 가로 넘침 없음, 로그아웃.

공개 업로드는 화면/안내만 확인했다. 실제 빈 수량 등록 및 계산·저장은 이전 격리 브라우저/자동화 테스트 증거이며 공개 서비스에 테스트 레시피를 생성하지 않았다. 한글 파일/Excel 전 양식의 현업 인수를 완료했다는 뜻은 아니다.

이번 증거 폴더: `verification/monthly-recipe-deploy-20261119/`.
스크린샷: `screenshots/month.png`, `week.png`, `day.png`, `recipe-upload.png`, `month-mobile.png`.

## 남은 작업

- 추가 병합 대상 브랜치 확인.
- 강훈 공유 JSON 실제 적재는 복제 DB 병합·원자성/재실행 보호 및 업체 이력 확인 후 별도로 진행.
- 기준량 미입력 레시피는 등록 후 기존 레시피 수정 화면에서 보완해야 발주·재고 계산 가능.
- 실제 SMTP 자격증명 등 기존 운영 제한은 변경하지 않았다.
