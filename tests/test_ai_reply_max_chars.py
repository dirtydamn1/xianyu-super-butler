"""reply_max_chars 配置：AI 回复字数上限。

配置后：
- 内置提示词里写死的「每句≤10字，总字数≤40字」被替换为
  「回复不少于 10 字，总字数不超过 N 字」；
- _normalize_reply 的 300 字符截断上限跟着配置走；
- 未配置 / 0 / 空 / 越界时行为与改动前一致（提示词仍是 40 字限制，截断 300）。
"""

import unittest

from app.ai_reply_engine import AIReplyEngine


class ReplyMaxCharsConfigTests(unittest.TestCase):
    def setUp(self):
        self.engine = AIReplyEngine.__new__(AIReplyEngine)
        self.engine._init_default_prompts()

    # ---- 配置读取 ----
    def test_resolve_returns_none_when_unset(self):
        for settings in ({}, {'reply_max_chars': None}, {'reply_max_chars': ''},
                         {'reply_max_chars': 0}, {'reply_max_chars': -5}):
            self.assertIsNone(AIReplyEngine._resolve_reply_max_chars(settings))

    def test_resolve_clamps_to_range(self):
        self.assertEqual(AIReplyEngine._resolve_reply_max_chars({'reply_max_chars': 5}), 20)
        self.assertEqual(AIReplyEngine._resolve_reply_max_chars({'reply_max_chars': 400}), 400)
        self.assertEqual(AIReplyEngine._resolve_reply_max_chars({'reply_max_chars': 99999}), 2000)

    # ---- 提示词 ----
    def test_prompt_without_config_keeps_builtin_short_rule(self):
        prompt = self.engine._resolve_system_prompt('', 'default')
        self.assertIn('每句≤10字，总字数≤40字', prompt)

    def test_prompt_replaces_length_rule_for_all_intents(self):
        for intent in ('price', 'tech', 'default'):
            prompt = self.engine._resolve_system_prompt('', intent, 400)
            self.assertIn('总字数不超过 400 字', prompt)
            self.assertNotIn('每句≤10字', prompt)
            self.assertNotIn('总字数≤40字', prompt)

    def test_custom_rules_kept_after_length_rule(self):
        prompt = self.engine._resolve_system_prompt('角色：小志', 'default', 400)
        self.assertIn('卖家补充规则：\n角色：小志', prompt)
        self.assertIn('总字数不超过 400 字', prompt)

    # ---- 截断 ----
    def test_normalize_default_cap_is_300(self):
        self.assertEqual(len(self.engine._normalize_reply('好' * 500)), 300)

    def test_normalize_uses_configured_cap(self):
        self.assertEqual(len(self.engine._normalize_reply('好' * 500, 400)), 400)
        self.assertEqual(self.engine._normalize_reply('好' * 100, 400), '好' * 100)


if __name__ == '__main__':
    unittest.main()
