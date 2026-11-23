"""Bounded HWP5/HWPX table extraction. Never execute document scripts/macros."""
import io
import re
import struct
import zipfile
import zlib
from datetime import date
from .menu_validation import is_menu_entry
from xml.etree import ElementTree as ET

MAX_BYTES = 16 * 1024 * 1024


def _text(raw):
    text = raw.decode('utf-16le')
    # HWP inline/extended controls occupy eight UTF-16 code units.
    text = re.sub(r'[\x01-\x09\x0b\x0c\x0e-\x17].{7}', '', text, flags=re.S)
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text).strip()


def _inflate(raw):
    decoder = zlib.decompressobj(-15)
    data = decoder.decompress(raw, MAX_BYTES + 1)
    if len(data) > MAX_BYTES or decoder.unconsumed_tail or not decoder.eof:
        raise ValueError('압축된 본문이 너무 크거나 손상되었습니다.')
    return data


def _hwp(raw):
    import olefile
    tables = []
    prose = []
    with olefile.OleFileIO(io.BytesIO(raw)) as doc:
        header = doc.openstream('FileHeader').read()
        if len(header) < 40 or not header.startswith(b'HWP Document File'):
            raise ValueError('HWP5 문서가 아닙니다.')
        flags = struct.unpack_from('<I', header, 36)[0]
        if flags & (2 | 4):
            raise ValueError('암호/배포용 한글 문서는 지원하지 않습니다.')
        for path in sorted(doc.listdir()):
            if path[0] != 'BodyText':
                continue
            data = doc.openstream(path).read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError('본문 용량 제한을 초과했습니다.')
            data = _inflate(data) if flags & 1 else data
            pos = 0
            table = None
            cell = None
            level = None
            while pos < len(data):
                if pos + 4 > len(data):
                    raise ValueError('본문 레코드가 손상되었습니다.')
                record = struct.unpack_from('<I', data, pos)[0]
                pos += 4
                tag, depth, size = record & 1023, (record >> 10) & 1023, record >> 20
                if size == 4095:
                    if pos + 4 > len(data):
                        raise ValueError('본문 길이가 손상되었습니다.')
                    size = struct.unpack_from('<I', data, pos)[0]
                    pos += 4
                if pos + size > len(data):
                    raise ValueError('본문 레코드 길이가 잘못되었습니다.')
                payload = data[pos:pos + size]
                pos += size
                if tag == 77:
                    table = {}
                    tables.append(table)
                    cell, level = None, depth
                elif tag == 72 and table is not None and depth == level and size >= 16:
                    col, row, cols, rows = struct.unpack_from('<HHHH', payload, 8)
                    if col > 100 or row > 1000 or cols > 100 or rows > 1000:
                        raise ValueError('지원 범위를 벗어난 표입니다.')
                    cell = (row, col)
                    table.setdefault(cell, [])
                elif tag == 67:
                    value = _text(payload)
                    if cell is not None and depth > level:
                        table[cell].append(value)
                    else:
                        prose.append(value)
                        cell = None
    return tables, prose


def _hwpx(raw):
    tables, prose = [], []
    with zipfile.ZipFile(io.BytesIO(raw)) as doc:
        if sum(item.file_size for item in doc.infolist()) > MAX_BYTES:
            raise ValueError('압축 해제 용량 제한을 초과했습니다.')
        for name in sorted(doc.namelist()):
            if not re.fullmatch(r'Contents/section\d+\.xml', name):
                continue
            xml = doc.read(name)
            if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
                raise ValueError('외부 엔티티가 포함된 문서는 지원하지 않습니다.')
            root = ET.fromstring(xml)
            local = lambda e: e.tag.rsplit('}', 1)[-1]
            prose.extend(e.text or '' for e in root.iter() if local(e) == 't')
            for element in root.iter():
                if local(element) != 'tbl':
                    continue
                table = {}
                for tr in element:
                    if local(tr) != 'tr':
                        continue
                    for tc in tr:
                        if local(tc) != 'tc':
                            continue
                        addr = next((e for e in tc if local(e) == 'cellAddr'), None)
                        if addr is None:
                            raise ValueError('표 셀 주소가 없습니다.')
                        row, col = int(addr.attrib['rowAddr']), int(addr.attrib['colAddr'])
                        if not (0 <= row <= 1000 and 0 <= col <= 100):
                            raise ValueError('지원 범위를 벗어난 표입니다.')
                        table[(row, col)] = [e.text or '' for e in tc.iter() if local(e) == 't']
                tables.append(table)
    return tables, prose


def read_hangul_mealplan(upload):
    raw = upload.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('한글 파일은 16MB 이하로 등록하세요.')
    tables, prose = _hwpx(raw) if upload.name.lower().endswith('.hwpx') else _hwp(raw)
    years = set(re.findall(r'\b(20\d{2})[.년/-]', '\n'.join(prose)))
    if len(years) != 1:
        raise ValueError('문서 제목에 하나의 명확한 연도(예: 2026.11.16)를 표시하세요.')
    year = int(years.pop())
    result = []
    for table in tables:
        cells = {key: '\n'.join(value).strip() for key, value in table.items()}
        candidates = {}
        for (r, c), value in cells.items():
            match = re.fullmatch(r'\s*(?:20\d{2}[./-])?(\d{1,2})[./-](\d{1,2})(?:\s*\([^)]*\))?\s*', value)
            if match:
                candidates.setdefault(r, {})[c] = date(year, int(match[1]), int(match[2]))
        if not candidates:
            continue
        header, dates = max(candidates.items(), key=lambda item: len(item[1]))
        # A calendar table must have at least two explicit date columns.
        if len(dates) < 2:
            continue
        meals = {}
        for r in sorted({r for r, _ in cells if r > header}):
            values = {c: cells.get((r, c), '') for c in dates}
            if any(v.startswith('비고') or '사정에 따라' in v for v in values.values()):
                break
            for c, value in values.items():
                if value in ('조식', '중식', '석식'):
                    meals[c] = value
                elif value and value not in ('-', '휴무', '없음'):
                    if c not in meals:
                        raise ValueError('끼니가 지정되지 않은 메뉴가 있습니다. 표를 확인하세요.')
                    for menu in re.split(r'[\r\n]+', value):
                        if is_menu_entry(menu):
                            result.append({'날짜': dates[c].isoformat(), '끼니': meals[c], '메뉴명': menu.strip()})
    if not result:
        raise ValueError('날짜가 가로로 배치된 식단표를 찾지 못했습니다.')
    if len(result) > 1000:
        raise ValueError('한 번에 1,000개 메뉴까지 등록할 수 있습니다.')
    return sorted(result,key=lambda row:(row['날짜'],{'조식':0,'중식':1,'석식':2}.get(row['끼니'],3)))
