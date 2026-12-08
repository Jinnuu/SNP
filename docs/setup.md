# 개발환경과 독립 실행

이 문서는 새 개발 환경을 구성할 때의 안내입니다. 실행 중인 서버의 Compose 프로젝트나 DB를 그대로 재사용하지 마세요.

## 필요한 환경

- 웹 코드: Python 3.12 계열과 `requirements.txt`의 고정 의존성
- 프론트엔드: 현재 Vite·TypeScript가 지원하는 Node.js와 npm
- DB·계정 복구 검증: MariaDB, Redis; 격리 컨테이너 이용 권장
- 모델: `ml_models/`의 조·중·석식 artifact와 일치하는 라이브러리 환경

연구용 Python 3.11 환경과 Django 6 웹 런타임은 동일하지 않습니다. 모델 호환성을 확인하지 않은 일괄 패키지 다운그레이드·업그레이드를 피하세요.

## 소스와 의존성

```bash
git clone https://github.com/Jinnuu/SNP.git
cd SNP
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

`mysqlclient` 등 네이티브 의존성에는 OS별 개발 라이브러리가 필요합니다. 실제 실행 컨테이너와 로컬 pip 환경이 자동으로 동일해지는 것은 아닙니다.

## 먼저 격리 테스트

```bash
scripts/run_local_tests.sh .venv/bin/python
```

이 스크립트는 테스트 설정과 임시 Redis를 사용합니다. 상세 조건 및 MariaDB 구성은 [테스트](testing.md)를 참고하세요. 운영 DB를 대상으로 `manage.py test`나 임의 적재 명령을 실행하지 마세요.

## 로컬 웹 개발

개발용 MariaDB와 별도의 `.env`를 준비합니다. DB 접속 정보는 `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`가 필요합니다. 실제 값은 각자 비공개 파일로 관리하며 Git에 추가하지 않습니다.

DB가 본인 소유의 새 개발 DB인지 확인한 뒤 실행합니다.

```bash
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

기본 `config.settings`는 개발 설정입니다. 이를 그대로 외부에 공개하지 마세요. 계정 복구를 사용하려면 별도 Redis와 메일 발송 구성을 확인해야 합니다. 공용 관리자 계정·공유 비밀번호는 제공하지 않습니다.

## 독립 Docker Preview

`deploy/ui-preview/Dockerfile`은 기본적으로 `capstone-web:sprint7` 기반 이미지를 사용합니다. 이 이미지는 공개 저장소를 clone했다고 자동으로 생기지 않습니다. 호환되는 기반 이미지와 모델 환경을 먼저 확보해야 하며, 아무 Python 이미지로 대체해 같은 추론 결과가 나온다고 가정하면 안 됩니다.

새 checkout과 사용하지 않는 포트에서만 준비합니다.

```bash
python3 deploy/ui-preview/prepare.py --bind 127.0.0.1 --port 8011 --hosts localhost,127.0.0.1
docker build -f deploy/ui-preview/Dockerfile --target app -t snp-ui-preview-web:three-modes .
docker build -f deploy/ui-preview/Dockerfile --target proxy -t snp-ui-preview-proxy:three-modes .
docker compose -p snp-preview-local --env-file .ui-preview/compose.env -f compose.ui-preview.yml config --quiet
docker compose -p snp-preview-local --env-file .ui-preview/compose.env -f compose.ui-preview.yml up -d
```

위 프로젝트 이름은 새 로컬 실행용 예시입니다. 기존 서버의 프로젝트에 그대로 적용하는 배포 명령이 아닙니다. `prepare.py`는 기존 비밀 파일을 덮어쓰지 않으므로, 이미 구성된 서버에서 실행해 설정을 교체하려는 용도로 사용하지 마세요.

HTTPS 공개 시에는 실제 도메인의 allowed hosts·CSRF origins·프록시 설정·Secure 쿠키를 함께 확인합니다. 포트 개방과 Tunnel 설정은 별도 운영 작업입니다. 이번 문서 정리 작업에서는 서비스를 실행하거나 배포하지 않았습니다.
