# UI Preview 피드백 배포 — 2026-11-23

사용자의 ‘docker 배포’ 승인에 따라 `snp-ui-preview`에만 적용. 브랜치 `feature/ui-redesign-three-modes`, HEAD `da41711`의 기존 미커밋 변경과 이번 검증된 변경을 포함한다. 원격 push·안정 브랜치 병합 없음.

## 적용 범위

- Civic 정렬/모바일 헤더/필터/표 너비 및 캐시 버전.
- 날짜별 업로드 정렬, 안내문·기호 메뉴 재유입 차단, HWPX/식자재 양식.
- 기간 예측 화면·주문 기간 예측 요청·식단 저장 후 큐 등록.
- 미사용 품목 삭제 보호, 기준량 누락 진단/레시피 수정 링크.
- 조리 비고 자동 시연 문구 복사 제거, 주간/월간 문서 인쇄 보완.
- 신규 `forecasting.0004_forecastjob` 및 독립 `forecast-worker`.
- `.dockerignore`에 연구 model/, 제출 docs_grad/, verification/ 추가: 런타임 이미지 입력에서 제외. 실제 ml_models와 배포용 AI data는 유지.

**제외:** 실제 더미 삭제/중복 병합/카테고리 일괄 변경/업체8곳 실제 적재/비밀번호·권한·가입 승인 정책 변경. 원본HWP 생성과 수불 거래 bulk import는 여전히 미구현.

## 사전 검증

- 후보 이미지 `snp-ui-preview-web:feedback-20261123`, `snp-ui-preview-proxy:feedback-20261123`.
- SQLite573개:562통과/11건너뜀. MariaDB573개:570통과/3건너뜀. 실패0. check/migration 불일치 검사 통과.
- 이미지의 실제 런타임 파일 SHA-256이 테스트 소스와 일치. 이전 이미지와 ml_models/data 전체 바이트 일치.
- Preview DB 일관 백업과 전체 테이블 복원 지문 대조.
- 복원본에서 migration/실제 bootstrap 후 모든 기존 업무·계정 행 보존 확인.
- 새 모델 등록으로 content_type1개/permission4개/migration 기록1개가 추가되는 정상 동작을 검증. 처음 검사에서는 이 메타데이터 증가를 허용하지 않아 assert 실패했고, 실제 기존 행 보존과 예상 추가만 허용하는 검증으로 교정했다. 제품 요구를 약화하거나 기존 행 변경을 무시하지 않음.
- 배포 직전 다시 백업/격리 복원/기존 행 보존 검증. 비공개 `.ui-preview/backups` 및 `.ui-preview/audit/feedback-deploy-20261123`에 보관. 덤프/비밀값 Git 추가 금지.

## 배포 방식

`docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml config --quiet`

검증한 이미지를 three-modes 태그로 적용 후:

`docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 240 web recovery-mail proxy`

웹 migration/health 확인 후:

`docker compose -p snp-ui-preview --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d --no-deps --wait --wait-timeout 180 forecast-worker`

기존 DB/cache는 재시작하지 않음. 새 worker는 Preview 내부 network만 사용하고 웹과 같은 이미지/설정을 사용. 작업 행은 트랜잭션 잠금으로 처리하며 기존 예측/최종 인원/발주/재고 자동 덮어쓰기 없음. worker health는 프로세스·DB 접근 확인이며 모든 미래 예측 성공을 보장하지 않는다.

## 롤백

- 이전 이미지 태그: `snp-ui-preview-{web,proxy}:pre-feedback-20261123`.
- 필요 시 새 forecast-worker만 중지하고 이전 이미지를 three-modes에 태그한 뒤 web/recovery-mail/proxy만 교체.
- 추가 큐 테이블은 남겨도 구형 코드가 사용하지 않는다. 실제 DB를 자동 역마이그레이션하거나 덤프로 덮어쓰지 않는다. 배포 이후 사용자 입력이 있을 수 있으므로 DB 복구는 별도 판단·승인이 필요하다.

## 배포 후 검증

실행 결과는 후속 확인 완료 후 아래에 기록. 증거 폴더 `verification/feedback-deploy-20261123/`. 공개 브라우저 검증은 기존 명시적 시범 영양사 계정만 사용하며 로그인/로그아웃 외 업무 POST는 제출하지 않는다. 실제 사용자/관리자 비밀번호 사용·변경 없음.

### 최종 실행 결과

- UI Preview6개 컨테이너 모두healthy(web/proxy/recovery-mail/forecast-worker/db/recovery-cache).
- 공개 HTTPS Chromium9개 검증 지점 통과, pageerror0: 시범계정 로그인/세션/로그아웃, 공식HWPX·식자재Excel 다운로드, 기간 예측 화면, 삭제 버튼 표시, 주간/월간 문서 스타일, 모바일 헤더·메뉴.
- 공개 검증에서 예측 요청·식단/발주/검수 저장·자료 삭제는 실행하지 않았다. 예측 worker의 실제 운영 업무 처리 성공을 위9개 조회 검증으로 대신 주장하지 않는다.
- 배포 후 migrate --check 통과.
- protected 서비스5개(8000/8007/8010 및 Preview DB/cache)의 ID/시작시각/이미지/마운트/포트 동일.
- 실제 기존 업무·계정 테이블 지문 불변(세션 및 시범 로그인 last_login 제외). 바뀐 것은 예상한 migration1개/content_type1개/permission4개/빈 신규 큐 테이블뿐이다.
- 기존 비밀 설정파일·가입 승인/HTTPS/허용 호스트 정책 동일. SMTP 미설정 제한도 유지되며 실제 메일 발송 성공을 주장하지 않는다.
- 원격 push·새 커밋 없음. 최신 백업과 롤백 이미지 보존. 상세 증거: public.json, preservation.json, final-backup-restored.json, image-verification.json, 전체 테스트/배포 로그 및 screenshots/.

- 작업용 복원 MariaDB/Redis 및 network, 임시 자격증명 정리 완료. 최신 Preview 백업·롤백 이미지는 보존. 공개 다운로드 HWPX도 검증한 로컬 자산과 바이트 일치 확인.

## 접속 도메인 갱신

이후 사용자 승인으로 https://snp.jinnuu.site 를 추가하고 Docker에도 적용했다. 기존 https://ui.jinnuu.site 도 유지. 새 주소 로그인·CSRF·세션 및 공개9지점 검증 완료. [도메인 수정 기록](PREVIEW_DOMAIN_20261123.md).
