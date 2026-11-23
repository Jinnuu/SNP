# 식단 기반 발주: AI 참고 → 최종 발주 인원 — 2026-11-20

## 사용자 결정

영양사 예상 입력을 따로 요구하지 않고 AI 참고값을 보고 영양사가 최종 발주 인원을 결정한다. 과거 max/수동 예상 데이터와 모델은 삭제하지 않는다.

## 구현 범위

식단 기반 스마트 발주의 새 통합 입력 화면을 정리했다.
- 영양사 예상 입력/저장 버튼 및 합성 max 제안·다운로드 링크 제거.
- 예전 미리보기용 일괄 기준 인원 입력도 제거하여 입력창 중복을 줄임.
- ‘AI 예상 인원’과 ‘최종 발주 기준 인원’만 표시.
- ‘AI 예측값 가져오기’: 빈 칸만 채움. 기존 확정값(0명 포함), 직접 입력값, 사용 완료 식사는 유지.
- ‘발주 기준 인원 확정’을 눌러야 저장. AI가 없어도 직접 입력 가능.
- 최종 미확정이면 과거 수동 예상이나 AI를 발주 미리보기 인원으로 대신 사용하지 않음. 미확정 안내 후 최종 확정 요구.
- 최종 저장 시 잠근 DB 행에서 기존 headcount를 그대로 유지. 구형 클라이언트가 manual_*를 전송해도 무시.
- 예전 예상 저장 action=save는 더 이상 이 엔드포인트에서 처리하지 않고 화면 갱신 안내.
- 사용 완료 식단은 인원 변경 차단. 동일한 확정값은 유지하고 다른 미사용 식사를 처리할 수 있음.
- synthetic expert CSV 다운로드 웹 경로는404. 원본 파일·생성 코드·과거 데이터는 조사 이력으로 남김.

기존 독립 식수 관리의 레거시 입력/조회와 보고 이력 모델은 호환성을 위해 보존했다. 이번 변경이 모든 과거 수동 예상 필드/자료의 물리적 삭제를 의미하지 않는다.
백그라운드 자동 예측은 이번에도 추가하지 않았다.

## 변경 파일

procurement/workflow_forms.py, workflow_views.py, views.py; templates/procurement/order_from_mealplan.html; forecasting/urls.py; integration_tests/test_final_only_smart.py; 기존 test_late_feedback.py/test_workflows.py의 승인 정책 변경 기대값.

신규 migration 없음. 기존 사용자·식단·발주·검수·재고·모델·원본 CSV를 초기화하거나 일괄 갱신하지 않았다.

## 회귀 기준 변경

옛 테스트는 미확정인 경우 수동 예상5명을 이용해 미리보기 부족량5.5를 표시했다. 사용자가 선택한 ‘최종 인원만 발주 기준’ 정책에 따라 미확정 계산은0/안내로 변경하고 기존 수동5 및 AI30 보존 assertion을 추가했다. 최종 확정 후 계산·수불 요구사항을 완화한 것이 아니다.

## 검증

최종 전체 회귀/공개 배포 수치는 실행 완료 항목에 추가한다.

격리 Chromium5지점 확인:
1. 영양사 예상/합성 제안/다운로드 노출 제거.
2. AI95로 빈 입력란 채움, 다른 식사의 확정0명 유지.
3. 직접 수정90 후 AI 가져오기를 눌러도90 유지.
4. 최종90/0 저장 후 재조회.
5. 합성 다운로드 경로404.

격리 DB 재조회: 과거 수동125/40 보존, AI95/200 보존, 최종90/0만 저장, 재고 변경0.
브라우저의 AI95/200은 명시적 격리 테스트 픽스처이며 실제 모델 추론 성과가 아니다. 모델 로드/추론 회귀는 전체 스위트의 기존 smoke와 구분한다.

증거: verification/final-only-deploy-20261120/의 browser.json, browser-db-proof.json, screenshots/, sqlite-full.log, mariadb-full.log 및 복원/배포 기록.


## 최종 실행 결과 및 Preview 반영

- SQLite545건:535통과/10건너뜀/실패0.
- MariaDB545건:542통과/3건너뜀/실패0.
- 격리 Chromium5지점, 공개 HTTPS Chromium4지점 확인. 공개 검증은 업무 저장 없이 조회만 수행했다.
- 최신 Preview DB 백업을 격리 MariaDB로 복원하고 전체 테이블 지문 일치를 확인한 후 web/recovery-mail/proxy만 교체했다. Preview5개 컨테이너 healthy.
- 배포 전후 업무 테이블 지문 변경0(세션/최근 로그인 제외).8000/8007/8010 서비스 및 Preview DB/cache 컨테이너 ID·시작시각·마운트·포트 동일. 비밀 설정 파일 지문 동일.
- 작업 소유 격리 DB/Redis/브라우저 컨테이너 및 네트워크 정리. 백업 및 롤백 이미지는 보존.
- Git feature/ui-redesign-three-modes, HEAD da41711 기준. 기존 미커밋 변경 보존. 이번 작업 커밋/원격 push 없음.

### 공개 캐시 제한

기존 /forecasting/expert-demo.csv 주소는 Cloudflare cf-cache-status:HIT, max-age=14400으로 과거 합성 CSV가200 반환되는 것을 확인했다. 원본 Django 경로는 제거됐고 캐시 우회 쿼리 요청은404이다. 화면 링크는 없다. Cloudflare 캐시 삭제는 수행하지 않았으며 기존 캐시 만료 또는 별도 URL purge가 필요하다. 따라서 기존 URL까지 즉시404로 바뀌었다고 주장하지 않는다. 해당 파일은 합성 교육용 자료이며 실제 모델/계정/업무 데이터가 아니다.

증거: public.json, preservation.json, final-backup-restored.json, cleanup.json, screenshots/public-final-only.png.
