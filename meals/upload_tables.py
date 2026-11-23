"""Shared spreadsheet/CSV readers. Data only, no database writes."""
import csv
import io
from openpyxl import Workbook, load_workbook


def recipe_csv_rows(upload):
    raw = upload.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('CSV는 8MB 이하로 등록하세요.')
    for encoding in ('utf-8-sig', 'cp949', 'euc-kr'):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            pass
    else:
        raise ValueError('CSV 인코딩은 UTF-8 또는 CP949를 사용하세요.')
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) > 10000 or any(len(row) > 100 for row in rows):
        raise ValueError('CSV 행·열 제한을 초과했습니다.')
    return rows


def recipe_workbook(upload):
    name = upload.name.lower()
    if name.endswith('.xls'):
        import xlrd
        book = xlrd.open_workbook(file_contents=upload.read())
        result = Workbook()
        result.remove(result.active)
        for source in book.sheets():
            target = result.create_sheet(source.name)
            for r in range(source.nrows):
                target.append(source.row_values(r))
        return result
    if name.endswith('.csv'):
        result = Workbook()
        for row in recipe_csv_rows(upload):
            result.active.append(row)
        return result
    return load_workbook(upload, data_only=True)


def standard_recipe_template(upload):
    """Convert layout references into fillable rows; never infer recipe quantities."""
    source = recipe_workbook(upload)
    target = Workbook()
    ws = target.active
    ws.title = '레시피 등록 양식'
    ws.append(['메뉴명', '카테고리', '식재료명', '사용량', '단위', '원본 비고', '원본 위치'])
    for sheet in source:
        header = None
        mapping = {}
        for r, row in enumerate(sheet.iter_rows(values_only=True), 1):
            compact = [str(v or '').replace(' ', '') for v in row]
            if '메뉴' in compact and '재료' in compact:
                header = r
                mapping = {label: compact.index(label) for label in ['메뉴', '재료', '비고'] if label in compact}
                break
        if header is None:
            raise ValueError('메뉴·재료 열이 있는 원본 양식이 필요합니다.')
        for r, row in enumerate(sheet.iter_rows(min_row=header + 1, values_only=True), header + 1):
            menu, ingredients = row[mapping['메뉴']], row[mapping['재료']]
            if not menu or not ingredients:
                continue
            note = row[mapping['비고']] if '비고' in mapping else ''
            for ingredient in str(ingredients).split(','):
                if ingredient.strip():
                    ws.append([str(menu), '기타', ingredient.strip(), None, None, str(note or ''), f'{sheet.title}!{r}'])
    for row in ws:
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = 's'
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for key, width in {'A':30, 'B':14, 'C':28, 'D':16, 'E':12, 'F':40, 'G':24}.items():
        ws.column_dimensions[key].width = width
    help_sheet = target.create_sheet('작성 안내')
    help_sheet.append(['사용량은 재료 1개당 1인분 기준량이며 단위를 반드시 확인하세요.'])
    help_sheet.append(['원본의 괄호 숫자와 자유문구는 자동 수량·규격으로 해석하지 않습니다.'])
    help_sheet.append(['사용량·단위를 채우고 재료 이름을 검토한 후 레시피 등록 양식 시트를 업로드하세요.'])
    output = io.BytesIO()
    target.save(output)
    return output.getvalue()
