from django.test import SimpleTestCase
from meals.menu_validation import is_menu_entry
from meals.views_extra import _collect_mealplan_rows,_split_menus


class PhotoFollowupTests(SimpleTestCase):
    def test_document_labels_and_punctuation_are_not_menus(self):
        for value in ["'",'.','비고','위 식단은 물품수급 사정에 따라 변경될 수 있습니다.']:
            self.assertFalse(is_menu_entry(value),value)

    def test_real_menus_in_photo_remain_valid(self):
        for value in ['김치','계란말이','계란국','돼지불고기','상추쌈','얼큰쇠고기무국']:
            self.assertTrue(is_menu_entry(value),value)

    def test_invalid_row_does_not_create_empty_replacement_plan(self):
        grouped,skipped=_collect_mealplan_rows([{'날짜':'2026-12-07','끼니':'조식','메뉴명':"'"}])
        self.assertEqual(grouped,{})
        self.assertEqual(len(skipped),1)

    def test_mixed_menu_list_preserves_real_items_only(self):
        self.assertEqual(_split_menus('김치,비고,계란말이'),['김치','계란말이'])
