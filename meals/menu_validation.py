"""Exclude document furniture from imported menu names; never delete stored menus."""
import re


def is_menu_entry(value):
    text=str(value or '').strip()
    compact=re.sub(r'\s+','',text)
    if not re.search(r'[A-Za-z0-9가-힣]',text):
        return False
    if compact in {'비고','메뉴','메뉴명','식단','조식','중식','석식'}:
        return False
    if compact.startswith('위식단') and any(word in compact for word in ('물품수급','사정에따라','변경될수')):
        return False
    return True
