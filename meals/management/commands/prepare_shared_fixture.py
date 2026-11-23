import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from meals.shared_fixture import prepare_shared_fixture


class Command(BaseCommand):
    help = '원본 보존·관리자 매핑·PK 재발급용 UTF-8 fixture 준비. DB 쓰기 없음.'

    def add_arguments(self, parser):
        parser.add_argument('paths', nargs='+')
        parser.add_argument('--nutrition-admin', required=True)
        parser.add_argument('--supplier-admin', required=True)
        parser.add_argument('--output', required=True)
        parser.add_argument('--keep-existing-meals', action='store_true', help='겹치는 날짜·끼니의 기존 식단/메뉴/식수를 보존하고 원본 중복 제외')

    def handle(self, paths, nutrition_admin, supplier_admin, output, keep_existing_meals=False, **options):
        target = Path(output)
        report_path = Path(output + '.report.json')
        if target.exists() or report_path.exists():
            raise CommandError('기존 출력 파일은 덮어쓰지 않습니다.')
        try:
            rows, report = prepare_shared_fixture(paths, nutrition_admin, supplier_admin, keep_existing_meals=keep_existing_meals)
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        # The report includes original user IDs, never passwords or account rows.
        with os.fdopen(os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        if report['conflicts']:
            raise CommandError(f'기존 식단/요청키 충돌 {len(report["conflicts"])}건. 보고서 확인; 적재 파일 생성 중단.')
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False)
        self.stdout.write(f'{len(rows)}건 변환. DB 변경 없음. 격리 적재 검증 후 사용하세요.')
