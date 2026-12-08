# SNP

### Smart Nutritionist Program · 스마트 영양사 시스템

**식단에서 발주·검수·재고까지, 영양사의 급식 운영 업무를 연결합니다.**

충북대학교 소프트웨어학부 졸업작품으로 개발한 Django 기반 웹 애플리케이션입니다. 식사 인원을 예측하고 영양사가 최종 인원을 확정하면, 레시피와 재고·납품규격을 반영해 발주량을 계산합니다. 공급업체의 수주·납품과 검수, 재고 사용 및 업무 문서까지 같은 흐름에서 관리합니다.

[프로젝트 문서](docs/README.md) · [업무 가이드](docs/workflows.md) · [개발환경](docs/setup.md) · [테스트 결과](docs/testing.md) · [스프린트 기록](docs/sprints/README.md)

## 업무 흐름

```mermaid
flowchart LR
    A[식단·레시피] --> B[AI 식수 예측 참고]
    B --> C[영양사 최종 인원 확정]
    C --> D[재료 필요량·부족분 계산]
    D --> E[업체별 발주]
    E --> F[공급업체 수주·납품]
    F --> G[검수 합격량 입고]
    G --> H[재고 사용·수불·조리 문서]
```

**예측은 참고값이고, 발주는 최종 확정 인원으로 계산합니다. 재고는 주문 시점이 아니라 검수 합격량 확정 시 증가합니다.**

## 주요 기능

| 업무 | 제공 기능 |
|---|---|
| 식단·레시피 | 월·주 식단 관리, 메뉴 검색, 재료별 1인분 기준량, 파일 일괄 반입 |
| 식수 예측·확정 | 식사별 추론, 기간 작업, 재예측과 변경 이력, 최종 식수 관리 |
| 재료 산출·발주 | 동일 재료 합산, 가용재고·안전재고 반영, 명시 포장규격 환산, 업체별 구매발주서 |
| 공급업체 포털 | 소속 확인, 자기 업체 주문 조회, 수락·거절, 납품 일정·출고, 반복 납품 기록 |
| 검수·재고 | 합격량 입고, 일괄 검수, 중복 요청 방지, 유효 로트·FIFO, 식단 기반 사용 기록 |
| 수불·문서 | 기간별 입출고·폐기·잔량, 조리지시서, 발주·검수·정산 검토 자료와 Excel·인쇄 |
| 사용자·권한 | 계정 승인·복구, 다중 역할, 전역·조직 관리자, 업체별 접근 제어와 감사 |

현재 화면은 **공공기관형(Civic)**으로 고정되어 있습니다. 최초 사용자를 위한 6단계 업무 가이드를 제공합니다. 실제 계정·공유 비밀번호나 사용자 포함 DB 덤프는 제공하지 않습니다.

## 시스템 구성

| 구분 | 기술 |
|---|---|
| Backend | Python 3.12 계열, Django 6.0.3, Django ORM |
| Frontend | Django Template, TypeScript, Vite, Bootstrap 5.3.3 |
| Database | MariaDB 10.6 · 격리 시험용 SQLite |
| Forecasting | joblib · scikit-learn 계열 저장 모델 |
| Runtime | Docker Compose, Gunicorn, Nginx, Redis |
| Verification | Django 테스트, Node 테스트, Playwright·Chromium |

앱별 책임과 데이터 관계는 [아키텍처](docs/architecture.md)를 참고하세요. 최신 연구 모델을 웹에 자동 적용하는 구조는 아니며, 실제 버전은 의존성 파일과 모델 artifact를 기준으로 확인해야 합니다.

## 개발 시작

Python 3.12 및 호환되는 모델·네이티브 의존성이 준비된 환경을 기준으로 합니다.

```bash
git clone https://github.com/Jinnuu/SNP.git
cd SNP
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

실제 웹 실행에는 별도의 개발 DB와 비공개 환경 설정이 필요합니다. Docker Preview는 호환 기반 이미지도 필요하므로 clone 직후 실행 가능하다고 가정하지 마세요. [개발환경 안내](docs/setup.md)에 준비 조건과 명령을 정리했습니다.

## 검증 결과

**2026-12-08 재실행 기준**입니다.

| 환경 | 실행 | 통과 | 건너뜀 | 실패 |
|---|---:|---:|---:|---:|
| Django · SQLite | 580 | 569 | 11 | 0 |
| Django · 격리 MariaDB | 580 | 577 | 3 | 0 |
| JavaScript | 16 | 16 | 0 | 0 |

Django check, migration drift, TypeScript 검사도 통과했습니다. DB별 실행은 같은 suite의 중복 실행이며, 건너뛴 항목은 통과 수에 포함하지 않습니다. 제출 시스템 시험은 별도의 **36개 사례 중 29개 통과·7개 미실시**입니다.

```bash
scripts/run_local_tests.sh .venv/bin/python
npm --prefix frontend test
npm --prefix frontend run check
python3 scripts/check_docs.py
```

로컬 회귀 스크립트는 격리 SQLite와 임시 Redis를 사용하며 Docker가 필요합니다. 행 잠금·동시성은 MariaDB에서도 검증해야 합니다. [테스트 문서](docs/testing.md)에 실행 환경, 대표 코드와 미검증 범위를 정리했습니다.

## 문서

| 읽고 싶은 내용 | 문서 |
|---|---|
| 프로젝트 목적·구현 범위 | [개요](docs/overview.md) |
| 사용사례 23개·사용자 스토리 44개 | [요구사항](docs/requirements.md) |
| 앱·DB·모델·실행 구조 | [아키텍처](docs/architecture.md) |
| 영양사·공급업체의 업무 순서 | [업무 가이드](docs/workflows.md) |
| 로컬 환경·독립 Docker 실행 | [개발환경](docs/setup.md) |
| 회귀 결과·시스템 시험 36개 | [테스트](docs/testing.md) |
| 1~9차 목표·담당·태스크 | [스프린트](docs/sprints/README.md) |
| 권한·백업·비밀값·배포 점검 | [운영과 보안](docs/operations.md) |
| 현장 도입 전 남은 과제 | [후속 과제](docs/roadmap.md) |
| 학교 최종 산출물 D01~D08 대조 | [산출물 출처](docs/sources.md) |

## 저장소 구조

```text
accounts/          인증·승인·역할·조직·감사
meals/             식단·레시피·파일 반입·조리지시서
forecasting/       식수 예측·재예측·기간 작업
procurement/       발주·수주·납품·검수·업무 문서
inventory/         식재료·규격·입출고·로트·수불
config/            설정·공통 접근 제어·URL
templates/         Django 화면
frontend/          TypeScript·Vite 소스
static/            화면 자산·빌드 결과
integration_tests/ 회귀·업무 시나리오
scripts/           시험·문서 검증 도구
deploy/            독립 Preview 구성
docs/              프로젝트 문서·차수별 기록
```

## 개발 기록

팀 S&P는 2025~2026년 3개 학기에 걸쳐 연구와 서비스 개발을 진행했습니다. 제출본 개발기간은 2025-09-01~2026-11-23입니다.

| 팀원 | 제출 결과보고서의 주요 역할 |
|---|---|
| 진우혁 | 통합·식수예측·발주 |
| 정강훈 | 재고·문서화 |
| 명재석 | 식단·UI |

1차는 데이터·모델 연구, 2~8차는 웹 업무 구축, 9차는 통합과 현장 피드백을 중심으로 정리했습니다. 차수별 계획 일정과 실제 반영 시점은 [스프린트 기록](docs/sprints/README.md)에서 구분합니다.

## 적용 범위와 자료 관리

이 저장소는 졸업작품의 구현·검증 결과를 제공합니다. 자동화 시험 통과가 실제 현장 인수나 회계·식품안전 인증을 의미하지는 않습니다. 실제 SMTP, 현장 실측 예측 성능, 취소·정정·반품의 완결, 발행 문서 이력, 다기관 격리와 부하 검증은 추가 과제입니다.

원본 제출 문서·DB 덤프·계정 정보·비밀 설정·원시 화면은 공개하지 않습니다. 예제 수량과 합성 자료는 실제 급식 기준이 아닙니다. 소스·데이터·모델·자산과 외부 라이브러리는 각각의 권리 조건을 확인해야 합니다. 저장소 전체에 별도 오픈소스 라이선스가 부여되었다고 가정하지 마세요.
