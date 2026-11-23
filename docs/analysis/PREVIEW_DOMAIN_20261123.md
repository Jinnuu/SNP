# Preview 도메인 추가 — 2026-11-23

사용자 승인으로 `snp.jinnuu.site`를 허용하고 Docker Preview에 즉시 적용했다.

## 원인

새 도메인 HTTPS 접속은400, Preview 웹 로그도400을 기록했다. 실행 환경의 ALLOWED_HOSTS/CSRF_TRUSTED_ORIGINS 및 Nginx HTTPS/secure-cookie 호스트 map은 ui.jinnuu.site만 포함했다. 새 도메인 트래픽은 이미 Preview에 도달하고 있어 터널/DNS를 변경할 필요가 없었다.

## 수정

- 비공개 `.ui-preview/compose.env`: 기존 호스트/Origin을 보존하고 새 호스트와 HTTPS Origin 추가. 공개 기준 URL은 https://snp.jinnuu.site.
- `deploy/ui-preview/nginx.conf`: 정확한 새 호스트만 HTTPS 및 secure-cookie map에 추가. 임의 X-Forwarded-Proto를 신뢰하거나 wildcard 호스트를 열지 않음.
- `config/preview_settings.py`, `compose.ui-preview.yml`: 계정 복구 기준 URL을 환경변수 `SNP_PREVIEW_PUBLIC_URL`로 전달. 기존 기본값은 ui.jinnuu.site로 유지하고 현재 Preview만 새 주소 사용.
- 이미지 `snp-ui-preview-{web,proxy}:domain-20261123`, 이전 이미지는 pre-domain-20261123 태그로 보존.
- Preview web/proxy/recovery-mail/forecast-worker만 교체. DB/cache 및8000/8007/8010 서비스는 변경하지 않음.

## 실제 검증

- 새·기존 Host 로그인 화면200, 미등록 Host400 유지.
- 새 HTTPS 도메인 Chromium9지점 통과: 시범계정 로그인/세션/로그아웃, 양식 다운로드, 기간 예측 화면, 삭제 버튼 표시(삭제 미실행), 주간/월간 문서, 모바일 메뉴. pageerror0.
- 새 도메인 로그인 POST 성공으로 CSRF/HTTPS 프록시/쿠키 처리를 확인. CSRF 쿠키 Secure 확인.
- Nginx -t 통과. 계정 복구 기준 URL이 새 주소인 것 확인. 실제 메일 발송은 테스트하지 않음(SMTP 제한 유지).
- 기존 계정·업무 데이터 지문 보존(로그인 세션/last_login 제외). 보호 서비스 ID/시작시각/마운트/포트 동일. Preview6개healthy.
- 이번 변경은 도메인 설정이며 Django 전체 회귀를 새로 실행하지 않음. 직전573개 테스트 결과와 구분.
- 증거: verification/domain-20261123/{public.json,checks.json,preservation.json,build-*.log,deploy.log,screenshots/}.

기존 계정/비밀번호·권한·DB 볼륨·Cloudflare 설정 변경 없음. 새 도메인은 기존 도메인의 브라우저 로그인 쿠키를 공유하지 않으므로 다시 로그인해야 한다. 원격push/안정 브랜치 변경 없음.
