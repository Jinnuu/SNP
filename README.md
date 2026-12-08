# SNP — Smart Nutritionist Program

충북대학교 소프트웨어학부 졸업작품. 식단 계획부터 식수 확정, 식재료 계산, 발주·검수·재고·조리 문서까지 연결하는 Django 기반 급식 업무 시스템입니다.

## 주요 기능

- 식단·메뉴·레시피 관리 및 파일 업로드
- AI 식수 예측 참고, 재예측 이력, 영양사 최종 식수 확정
- 식단 기반 재료 필요량·부족분 계산, 명시적 납품규격에 따른 발주량 환산
- 업체별 구매발주서, 공급업체 수주·납품 포털 및 업체별 접근 제어
- 검수 합격량 입고, 유효 로트 기반 출고, 재고·주간 수불 조회
- 조리지시서 및 Excel·업무 문서 출력
- 계정 승인, 관리자 계층·역할 권한, 감사 기록, 계정 복구

현재 사용자 UI는 기존 공공기관형(Civic)으로 고정되어 있습니다. 이전 Green/Reference 구현과 실험 문서는 이력·복구용으로 보존되어 있습니다.

## 저장소 구성

| 경로 | 내용 |
|---|---|
| `accounts/` | 인증·승인·역할·감사 |
| `meals/`, `forecasting/` | 식단·레시피·조리지시서·식수 예측 |
| `procurement/`, `inventory/` | 발주·납품·검수·재고·수불 |
| `templates/`, `frontend/`, `static/` | Django 화면·프론트엔드 소스·정적 자산 |
| `integration_tests/`, `scripts/` | 회귀 테스트·격리 검증 도구 |
| `docs/analysis/` | 요구사항·구현·검증·잔여 과제 |
| `docs/presentation/` | 발표 근거·시연 자료 |
| `deploy/ui-preview/`, `compose.ui-preview.yml` | 독립 Preview 구성 |

## 개발 및 검증

Python 및 AI 모델 의존성은 `requirements.txt`와 Dockerfile을 기준으로 맞춥니다. 모델 파일만 교체하거나 패키지를 일괄 업그레이드하지 마세요.

개발용 인터프리터에 의존성을 설치한 뒤, 운영 DB와 분리된 SQLite 테스트를 실행할 수 있습니다. Docker의 임시 Redis가 필요합니다.

```bash
python -m pip install -r requirements-dev.txt
scripts/run_local_tests.sh python
```

프론트엔드 검증:

```bash
cd frontend
npm ci
npm test
npm run build
```

동시성·행 잠금 검증은 SQLite에서 건너뛰므로 격리 MariaDB 검증도 필요합니다. 서버 설정과 독립 Preview 구성은 [Docker 안내](docs/ui-redesign/DOCKER_PREVIEW.md)를 참고하세요. 기존 DB를 연결하거나 실제 서비스에 명령을 적용하기 전에 설정과 백업을 확인해야 합니다. 저장소만으로 운영 계정·비밀 설정·실제 데이터가 제공되지는 않습니다.

## 검증 범위와 제한

- 최근 회귀 결과 및 최종 정리: [Main 반영 기록](docs/analysis/MAIN_PUBLICATION_20261208.md)
- 만료 재고와 신규 발주 분리 수정: [시연 복구 기록](docs/analysis/DEMO_RECOVERY_20261124.md)
- 실제 업무 도입 조건: [운영 준비도](docs/analysis/NUTRITIONIST_OPERATION_READINESS.md)
- 테스트 통과는 실제 영양사 인수 완료나 회계·식품안전 인증을 의미하지 않습니다.
- 과거 보고서는 작성 시점의 UI·배포·테스트 상태를 기록합니다. 최신 코드 및 문서 날짜와 함께 확인하세요.
- 실제 SMTP 발송에는 별도 설정이 필요합니다. 예시·합성 데이터는 실제 급식 기준이 아닙니다.

## 데이터와 보안

`.env`, Preview 비밀 설정, DB 덤프, 로컬 참고 자료와 계정 fixture는 배포 자산으로 공유하지 않습니다. 기존 사용자 포함 덤프는 최신 트리에서 제외했지만 과거 Git 이력에는 남을 수 있습니다. 계정 fixture를 운영 DB에 적재하지 마세요. 원본 문서·데이터·모델의 사용 권한은 각 제공 조건에 따릅니다.

`main`은 발표 이후 통합 코드의 기준입니다. `sprint-final`과 과거 팀원 브랜치는 이력 보존을 위해 유지합니다. 저장소 반영과 실행 서비스 배포는 별개의 작업입니다.

공개 계정 표기·검증 원본·브랜치 정리 범위와 과거 이력의 한계는 [저장소 개인정보 정리 기록](docs/analysis/REPOSITORY_PRIVACY_CLEANUP_20261208.md)을 참고하세요. 과거 화면 캡처와 원시 로그는 개인정보 검토 전까지 로컬에서만 보존합니다.
