"""Official empty input files; downloads never create business data."""
import csv
from io import BytesIO,StringIO
from pathlib import Path
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.http import HttpResponse,HttpResponseBadRequest
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

SCHEMAS={
 'mealplan':(['날짜','끼니','메뉴명','기준식수'],['날짜 YYYY-MM-DD；끼니 조식/중식/석식','한 메뉴 한 행 또는 메뉴명을 쉼표로 구분','기준식수는 영양사 예상값이며 최종 확정이나 실제 식수가 아닙니다.']),
 'ingredient':(['식재료명','대분류','규격','단위','단가','안전재고','공급업체','비고'],['식자재 기준정보 등록용입니다. 이 파일로 실제 재고·수불은 변경되지 않습니다.','공급업체는 기존에 승인된 업체 계정 아이디를 사용하세요.','입고·출고·조정은 별도 재고 업무 화면에서 처리하세요.']),
 'recipe':(['메뉴명','카테고리','식재료명','사용량','단위'],['같은 메뉴는 재료별로 행을 나눠 작성','사용량은 1인분 기준. kg/g/L/ml/개 등 실제 기준 단위를 명시','수량이 없으면 미확정으로 등록됩니다. 최종 계산 전에 보완하세요.'])}

@login_required
@require_GET
def upload_template(request):
    kind=request.GET.get('kind','mealplan');fmt=request.GET.get('format','xlsx')
    if kind == 'mealplan' and fmt == 'hwpx':
        content=(Path(__file__).parent/'assets'/'snp_mealplan_template_v1.hwpx').read_bytes()
        response=HttpResponse(content,content_type='application/hwp+zip')
        response['Content-Disposition']='attachment; filename="snp_mealplan_template_v1.hwpx"'
        return response
    if kind not in SCHEMAS or fmt not in ['xlsx','csv']:return HttpResponseBadRequest('식단/레시피 양식과 XLSX/CSV 형식을 선택하세요.')
    headers,notes=SCHEMAS[kind]
    if fmt=='csv':
        out=StringIO();csv.writer(out).writerow(headers)
        response=HttpResponse(out.getvalue().encode('utf-8-sig'),content_type='text/csv; charset=utf-8')
    else:
        book=Workbook();sheet=book.active;sheet.title={'mealplan':'식단 등록','recipe':'레시피 등록','ingredient':'식자재 등록'}[kind]
        sheet.append(headers);sheet.freeze_panes='A2';sheet.auto_filter.ref=f'A1:{chr(64+len(headers))}1'
        for cell in sheet[1]:cell.font=Font(bold=True);cell.fill=PatternFill('solid',fgColor='E8EDF2')
        for col in sheet.columns:sheet.column_dimensions[col[0].column_letter].width=24
        info=book.create_sheet('작성 안내')
        for note in notes:info.append([note])
        info.column_dimensions['A'].width=100
        if kind=='mealplan':
            choices=DataValidation(type='list',formula1='"조식,중식,석식"');sheet.add_data_validation(choices);choices.add('B2:B10000')
        stream=BytesIO();book.save(stream)
        response=HttpResponse(stream.getvalue(),content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition']=f'attachment; filename="snp_{kind}_template_v1.{fmt}"'
    return response
