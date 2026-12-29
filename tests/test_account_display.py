"""推送文案里的账号显示名：数字账号后面跟上账户名。

回归：推送消息里的账号只有一串数字（如 1693406747），人眼分不清是哪个账号；
账号后面紧跟账户名（昵称优先，其次备注）才好分辨。
"""

import unittest
from unittest.mock import patch

import app.db_manager  # noqa: F401  patch('app.db_manager.db_manager...') 需要先导入该模块
from utils.account_display import account_display, format_account_display


class FormatAccountDisplayTests(unittest.TestCase):

    def test_appends_nickname_in_parentheses(self):
        self.assertEqual(
            format_account_display('1693406747', 'AAA兴浦金行叶叶'),
            '1693406747（AAA兴浦金行叶叶）',
        )

    def test_falls_back_to_remark_when_nickname_missing(self):
        self.assertEqual(
            format_account_display('1693406747', '', '老号'),
            '1693406747（老号）',
        )

    def test_keeps_plain_id_when_no_name(self):
        self.assertEqual(format_account_display('1693406747'), '1693406747')
        self.assertEqual(format_account_display('1693406747', '', ''), '1693406747')

    def test_nickname_equal_to_id_is_not_duplicated(self):
        self.assertEqual(format_account_display('1693406747', '1693406747'), '1693406747')


class AccountDisplayLookupTests(unittest.TestCase):

    def test_looks_up_nickname_from_cookie_details(self):
        details = {'nickname': 'AAA兴浦金行叶叶', 'remark': ''}
        with patch('app.db_manager.db_manager.get_cookie_details', return_value=details):
            self.assertEqual(account_display('1693406747'), '1693406747（AAA兴浦金行叶叶）')

    def test_falls_back_to_remark_from_cookie_details(self):
        details = {'nickname': '', 'remark': '老号'}
        with patch('app.db_manager.db_manager.get_cookie_details', return_value=details):
            self.assertEqual(account_display('1693406747'), '1693406747（老号）')

    def test_missing_account_returns_plain_id(self):
        with patch('app.db_manager.db_manager.get_cookie_details', return_value=None):
            self.assertEqual(account_display('1693406747'), '1693406747')

    def test_lookup_error_returns_plain_id(self):
        with patch(
            'app.db_manager.db_manager.get_cookie_details',
            side_effect=RuntimeError('db down'),
        ):
            self.assertEqual(account_display('1693406747'), '1693406747')
