"""Read-only preflight. Never import a fixture into an existing database."""
import json
from collections import Counter
from pathlib import Path
from django.apps import apps
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = '공유 fixture의 모델·PK 충돌·외래키를 읽기 전용으로 검사합니다.'

    def add_arguments(self, parser):
        parser.add_argument('path')

    def handle(self, path, **options):
        raw = Path(path).read_bytes()
        if len(raw) > 32 * 1024 * 1024:
            raise CommandError('32MB 이하 파일만 검사할 수 있습니다.')
        try:
            rows = json.loads(raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'))
        except (ValueError, UnicodeError) as exc:
            raise CommandError('Django JSON fixture를 읽을 수 없습니다.') from exc
        if not isinstance(rows, list):
            raise CommandError('Django fixture 목록 형식이 아닙니다.')
        supplied = {(r.get('model'), r.get('pk')) for r in rows}
        counts, collisions, missing, invalid = Counter(), Counter(), Counter(), Counter()
        for row in rows:
            label, pk = row.get('model'), row.get('pk')
            counts[label] += 1
            try:
                model = apps.get_model(label)
            except (LookupError, ValueError):
                invalid[str(label)] += 1
                continue
            if model.objects.filter(pk=pk).exists():
                collisions[label] += 1
            for name, value in row.get('fields', {}).items():
                try:
                    field = model._meta.get_field(name)
                except Exception:
                    invalid[f'{label}.{name}'] += 1
                    continue
                if field.many_to_one or field.one_to_one:
                    if value is not None:
                        target = field.related_model
                        key = (target._meta.label_lower, value)
                        if key not in supplied and not target.objects.filter(**{field.target_field.name: value}).exists():
                            missing[f'{label}.{name} -> {target._meta.label_lower}'] += 1
        duplicate_keys = len(supplied) != len(rows)
        safe = not (collisions or missing or invalid or duplicate_keys)
        self.stdout.write(json.dumps({'read_only': True, 'records': len(rows), 'models': dict(counts),
            'pk_collisions': dict(collisions), 'missing_foreign_keys': dict(missing), 'invalid_fields': dict(invalid),
            'duplicate_keys': duplicate_keys, 'safe_to_load': safe,
            'note': '사전 검사이며 필수 필드·모든 DB 제약의 실제 적재 검증은 격리 DB에서 별도로 수행해야 합니다.'}, ensure_ascii=False))
