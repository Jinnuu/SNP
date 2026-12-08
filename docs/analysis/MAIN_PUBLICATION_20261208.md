# 발표 후 main 통합 및 저장소 정리 — 2026-12-08

## 목적과 기준

사용자 승인에 따라 발표까지 사용한 통합 코드를 `main`에 반영한다. 서비스 배포·DB 변경·계정 변경은 포함하지 않는다.

- 작업 기준: `feature/ui-redesign-three-modes`, 기존 HEAD `305152b71020b05642188acf2d535638f1abfdda`.
- 조사 시 원격 main: `a44ff0034e3d11413a3e0ba7a68cc6325a3cd9b3`.
- main은 작업 HEAD의 조상이며, 비교 시 main 전용 커밋 0개 / 작업 브랜치 전용 110개였다.
- 기존 커밋을 보존하는 fast-forward 방식으로 main을 갱신한다. force push, rebase, 과거 브랜치 삭제는 하지 않는다.
- 로컬 복구 지점 `backup/pre-main-publication-20261208` 보존.

## 반영 내용

기존 발표 구현 전체와 미커밋 상태였던 만료 재고 발주 수정, 관련 회귀 테스트, 시연용 단일 레시피 복구 명령 및 보호 테스트를 반영한다. 복구 명령은 명시적 `--apply`가 있어야 동작하며 실제 DB에는 이번 작업에서 실행하지 않는다.

README를 신설해 기능·구조·개발 방법·검증 한계를 안내하고, 초기 UI 실험 문서에 현재 Civic 고정 상태를 명시한다. 날짜가 있는 기존 보고서는 역사적 기록으로 유지한다.

## 데이터 및 저장소 위생

- `sprint7_data*.json` 3개는 사용자 fixture 및 비밀번호 해시 포함 가능성이 있어 Git 추적에서 제외한다. `dietplan_dump.txt`, `menu_dump.txt`, `query_test.txt`도 추적에서 제외한다. 모든 로컬 원본은 삭제하지 않는다.
- `.gitignore`에 로컬 덤프·환경 파일 제외 규칙을 보강한다.
- 미추적 과거 verification 로그·이미지는 원본을 보존하고 로컬 `.git/info/exclude`로 제외한다. 새로 원격에 일괄 업로드하지 않는다. 기존 추적 검증 증거는 보존한다.
- `.ui-preview`, `docs_grad`, `temp`, `model`, 원본 참고 문서는 새로 추가하지 않는다.
- 텍스트 파일의 비밀키·토큰 형식 및 비밀번호 해시 패턴을 점검했다. 패턴 검사는 완전한 개인정보 검토를 대체하지 않는다.
- **중요:** 이미 과거 커밋에 들어간 사용자 fixture의 해시는 최신 트리에서 제외해도 과거 이력에는 남는다. 이번 작업은 이력을 재작성하지 않는다. 해당 과거 계정이 실제로 재사용되었다면 계정 소유자의 비밀번호 변경과 별도 보안 검토가 필요하다. 이번에는 비밀번호를 변경하지 않는다.

## 검증

12월 8일 Docker candidate 이미지와 호스트 코드를 이용해 SQLite/MariaDB 전체 suite, Django check, migration drift 검사를 다시 수행한다. 기존 운영 DB가 아닌 throwaway DB와 테스트 Redis만 사용한다.

실행 명령: 기존 격리 실행 구성 재사용 `/tmp/snp-demo-tests.py` (각 DB에서 `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py test --noinput`). 이 임시 실행기는 비밀 env를 출력하지 않으며 운영 DB를 연결하지 않는다.

프론트엔드: `npm --prefix frontend test`, `npm --prefix frontend run check`.

최종 결과는 아래에 기록한다. 과거 11월 브라우저 검증과 이번 재실행은 구분한다. 이번 작업에서는 공개 서비스 로그인·업무 데이터 변경·재배포를 수행하지 않는다.

## 제외 범위

AI 연구 모델 교체, 신규 기능, DB 초기화, Docker 서비스 재시작, Cloudflare 설정 변경, 팀원 브랜치 정리·삭제, PR 생성은 수행하지 않는다. GitHub 기본 브랜치는 main 반영 후 main으로 통일한다.

## 12월 8일 최종 실행 결과

| 검증 | 결과 |
|---|---|
| SQLite 전체 회귀 | 580개: 569 통과 / 11 skip / 실패 0 |
| 격리 MariaDB 전체 회귀 | 580개: 577 통과 / 3 skip / 실패 0 |
| JavaScript | 16 통과 / 실패 0 |
| TypeScript | 정상 종료 |
| Django check | 두 DB 구성 정상 |
| migration drift | 변경 없음 |
| 테스트 코드와 후보 이미지 runtime 일치 | 통과 |
| 기존 AI 모델·입력 파일 동일성 | 통과 |

초기 MariaDB drift 검사에서 격리 base DB 부재 경고가 발생했다. 해당 임시 MariaDB에만 base DB를 생성하고 검사를 재실행해 경고 없이 변경 없음으로 확인했다. 실제 서비스 DB는 변경하지 않았다.

기계 판독 요약: `verification/release-20261208/results.json`. 상세 실행 로그는 로컬 검증 폴더에 보존하고 원격에는 추가하지 않는다. SQLite/MariaDB의 중복 실행을 독립 테스트 1,160개로 표현하지 않는다.
