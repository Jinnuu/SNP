"""Read only the explicitly selected historical contact sheet, not account credentials."""
import re
import unicodedata
from django.core.exceptions import ValidationError
from django.db import transaction
from openpyxl import load_workbook
from .models import Supplier


def identity(value):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',str(value or ''))).casefold()


@transaction.atomic
def import_contacts(path, *, sheet, apply=False):
    book=load_workbook(path,read_only=True,data_only=True)
    try:
        if sheet not in book.sheetnames:raise ValidationError('지정한 업체현황 시트가 없습니다.')
        rows=list(book[sheet].values)
    finally:book.close()
    header=next((i for i,row in enumerate(rows) if [identity(x) for x in row[:3]]==['구분','상호명','거래품목']),None)
    if header is None:raise ValidationError('업체현황 머리글을 확인하세요.')
    prepared=[];category='';seen=set()
    for row in rows[header+1:]:
        values=[str(x).strip() if x is not None else '' for x in row[:7]]
        values += ['']*(7-len(values))
        if values[0]:category=re.sub(r'\s+','',values[0])
        if not values[1]:continue
        key=identity(values[1])
        if key in seen:raise ValidationError('파일에 중복 업체명이 있습니다. 병합하지 않고 중단합니다.')
        seen.add(key)
        instance=Supplier(category=category or '미분류',name=values[1],business_items=values[2],phone_number=values[3],fax=values[4],mobile=values[5],remarks=values[6])
        instance.full_clean(exclude=['user'])
        prepared.append(instance)
    from accounts.access_service import policy_lock
    if apply:policy_lock()
    existing={identity(n) for n in Supplier.objects.values_list('name',flat=True)}
    additions=[x for x in prepared if identity(x.name) not in existing]
    if apply:
        for item in additions:item.save()
    return {'sheet':sheet,'source_count':len(prepared),'create_count':len(additions),'existing_preserved':len(prepared)-len(additions),'applied':apply,'accounts_created':0}
