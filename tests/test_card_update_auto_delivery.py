"""「已付款」卡片原位更新包也要能触发自动发货。

回归：2026-12-30 05:02 的订单 5127928704030022435 买家付款后没有发货。
闲鱼这次没发「我已付款，等待你发货」聊天卡片，而是对之前「已拍下，待付款」
的卡片做原位更新（message['1'] 是字符串，内容在 message['4']）：

    {'1': '4469642676644.PNM', '2': '70974796761@goofish', '3': 1,
     '4': {'reminderContent': '[已付款，待发货]',
           'reminderUrl': 'fleamarket://message_chat?itemId=1099473799253&sid=70974796761...',
           '_CONTENT_MAP_UPDATE_PRE_dxCard.item.main.exContent.button':
               '{"targetUrl":"fleamarket://order_detail?id=5127928704030022435&role=seller",...}'},
     '5': 1798578120256}

is_chat_message() 认不出这种结构 → 在 handle_message 里按「非聊天消息」return，
reminderContent 明明是自动发货触发词也没机会匹配。
_normalize_card_update_message() 把它折算成标准聊天消息后走原流程。
"""

import json
import unittest

from XianyuAutoAsync import XianyuLive


def _card_update_message(reminder_content: str = '[已付款，待发货]') -> dict:
    return {
        '1': '4469642676644.PNM',
        '2': '70974796761@goofish',
        '3': 1,
        '4': {
            '_CONTENT_MAP_UPDATE_PRE_dxCard.item.main.exContent.button': json.dumps({
                'bgColor': '#FAFAFA',
                'targetUrl': 'fleamarket://order_detail?id=5127928704030022435&role=seller',
                'text': '已付款',
            }, ensure_ascii=False),
            'bizTag': json.dumps({'taskName': '已拍下_未付款_卖家'}, ensure_ascii=False),
            'detailNotice': '[我已拍下，待付款]',
            'redReminder': '等待买家付款',
            'reminderContent': reminder_content,
            'reminderTitle': '买家已拍下，待付款',
            'reminderUrl': (
                'fleamarket://message_chat?itemId=1099473799253'
                '&peerUserId=2216233154596&sid=70974796761'
                '&messageId=56fef4bb06ff466998d22813cf46aa0e'
            ),
            'senderUserId': '2216233154596',
            'sessionType': '1',
        },
        '5': 1798578120256,
    }


class CardUpdateNormalizeTests(unittest.TestCase):

    def _make_live(self) -> XianyuLive:
        live = XianyuLive.__new__(XianyuLive)
        live.cookie_id = '1693406747'
        return live

    def test_normalized_to_standard_chat_message(self):
        normalized = self._make_live()._normalize_card_update_message(_card_update_message())

        self.assertIsNotNone(normalized)
        m10 = normalized['1']['10']
        self.assertEqual(m10['reminderContent'], '[已付款，待发货]')
        self.assertEqual(m10['senderUserId'], '70974796761')
        self.assertEqual(normalized['1']['2'], '70974796761@goofish')
        self.assertIn('itemId=1099473799253', m10['reminderUrl'])
        self.assertEqual(normalized['3']['orderId'], '5127928704030022435')
        # 折算后的消息必须能被聊天消息判定和订单号提取接住
        live = self._make_live()
        self.assertTrue(live.is_chat_message(normalized))
        self.assertEqual(live._extract_order_id(normalized), '5127928704030022435')

    def test_ignored_when_content_is_not_delivery_trigger(self):
        message = _card_update_message('[我已拍下，待付款]')
        self.assertIsNone(self._make_live()._normalize_card_update_message(message))

    def test_standard_chat_message_is_not_touched(self):
        message = {
            '1': {
                '2': '71015465303@goofish',
                '5': 1798562760820,
                '10': {'reminderContent': '[我已付款，等待你发货]', 'senderUserId': '3048869556'},
            },
        }
        self.assertIsNone(self._make_live()._normalize_card_update_message(message))

    def test_non_dict_payload_is_ignored(self):
        self.assertIsNone(self._make_live()._normalize_card_update_message(
            {'1': '70974796761@goofish', '2': 1, '3': {'redReminder': '等待卖家发货'}, '4': 1798578120202}
        ))
