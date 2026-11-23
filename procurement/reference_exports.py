"""Reference-shaped, data-only Excel documents; no workbook samples are seeded."""
from io import BytesIO
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Side, Font, PatternFill
from openpyxl.utils import get_column_letter
from django.http import HttpResponse


def text(cell, value):
    # Set literal string type, including leading =,+,-,@. Never emit user formulas.
    cell.value = '' if value is None else str(value)
    cell.data_type = 's'


def workbook(title, widths):
    book = Workbook()
    sheet = book.active
    sheet.title = title
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = 'portrait'
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_view.showGridLines = False
    return book, sheet


def finish(book, sheet, filename, header_rows, last_column):
    thin = Side(style='thin', color='555555')
    for row in sheet.iter_rows(min_row=header_rows[0], max_row=sheet.max_row, max_col=last_column):
        for cell in row:
            cell.font = Font(name='맑은 고딕', size=10, bold=cell.row in header_rows)
            cell.alignment = Alignment(vertical='center', wrap_text=True)
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            if cell.row in header_rows:
                cell.fill = PatternFill('solid', fgColor='E8EDF2')
        sheet.row_dimensions[row[0].row].height = 30
    sheet.freeze_panes = f'A{header_rows[-1]+1}'
    sheet.print_title_rows = f'1:{header_rows[-1]}'
    sheet.print_area = f'A1:{get_column_letter(last_column)}{sheet.max_row}'
    stream = BytesIO()
    book.save(stream)
    response = HttpResponse(stream.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}.xlsx"'
    response['Cache-Control'] = 'private, no-store'
    return response


def supplier_workbook(suppliers):
    book, sheet = workbook('거래처 현황', [13,24,26,20,20,20,34])
    sheet.merge_cells('A1:G1')
    text(sheet['A1'], '거래처 현황')
    for index, name in enumerate(['구분','상호명','거래품목','전화번호','팩스','핸드폰','비고'],1):
        text(sheet.cell(2,index),name)
    groups = []
    for supplier in suppliers:
        row = sheet.max_row+1
        category = supplier.category or '미분류'
        for col, value in enumerate([category,supplier.name,supplier.business_items,supplier.phone_number,supplier.fax,supplier.mobile,supplier.remarks],1):
            text(sheet.cell(row,col),value)
        if groups and groups[-1][0] == category: groups[-1][2] = row
        else: groups.append([category,row,row])
    for category, first, last in groups:
        if first < last: sheet.merge_cells(start_row=first,end_row=last,start_column=1,end_column=1)
    return finish(book,sheet,'snp_supplier_registry',[2],7)


def inspection_workbook(context):
    book, sheet = workbook('검수일지', [14,24,10,12,14,16,12,12,17,12,18,30])
    sheet.merge_cells('A4:L4')
    text(sheet['A4'],'급식물품 검수일지')
    sheet.merge_cells('A5:F5')
    text(sheet['A5'], f"기간: {context['start_date']} ~ {context['end_date']}")
    sheet.merge_cells('G5:L5')
    text(sheet['G5'],'평가방법 - 좋음:○ 보통:△ 나쁨:x (미기록은 빈칸)')
    for col, value in enumerate(['품목','품명','단위','수량','단가','금액'],1):
        text(sheet.cell(7,col),value)
        sheet.merge_cells(start_row=7,end_row=8,start_column=col,end_column=col)
    sheet.merge_cells('G7:L7');text(sheet['G7'],'검수 내용')
    for col, value in enumerate(['수량','신선도','유통기간','온도','반품 및 교환','비고'],7):text(sheet.cell(8,col),value)
    row = 9
    for group in context['supplier_groups']:
        sheet.merge_cells(start_row=row,end_row=row,start_column=1,end_column=12)
        text(sheet.cell(row,1),group['supplier_name']);row += 1
        for item in group['items']:
            for col, value in [(1,item['category']),(2,item['name']),(3,item['unit'])]:text(sheet.cell(row,col),value)
            sheet.cell(row,4,item['quantity'])
            # Recorded amount / base quantity: do not confuse package price with kg price.
            amount = item['amount']
            if item['quantity']:
                sheet.cell(row,5,amount/item['quantity'])
            sheet.cell(row,6,amount)
            for col in (4,5,6):sheet.cell(row,col).number_format='#,##0.######'
            if item['expiry'] != '미기록':text(sheet.cell(row,9),item['expiry'])
            note = f"{item['delivery_date']} / {item['spec']} / {item['inspection_status']}"
            text(sheet.cell(row,12),note)
            row += 1
    sheet.merge_cells(start_row=row,end_row=row,start_column=1,end_column=12)
    text(sheet.cell(row,1),'수량·금액은 기록된 발주 기준입니다. 검수 평가·실납품 금액·세금 확정 자료가 아닙니다. 미기록 평가는 빈칸입니다.')
    return finish(book,sheet,'snp_inspection_log',[7,8],12)
