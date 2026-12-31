"""订单状态不能被 unknown 覆盖；付款 tip 消息要能直接匹配到订单号。

回归（2026-12-31 15:02，叶叶 1693406747，订单 3317065033091008859）：
1. 交易卡片「已付款，待发货」把订单状态写成 pending_ship；
2. 0.5 秒后 fetch_order_detail_info 走卖家端直连，sold.get 返回
   PERMISSION_EXCEPTION::无权限访问，状态文案为空 → normalize 成 unknown，
   insert_or_update_order(order_status='unknown') 把 pending_ship 覆盖回 unknown；
3. 自动发货读到本地状态 unknown →「未确认处于待发货状态」→ 跳过发货。

同时，这条 tip 消息的订单号只挂在顶层 message['3'].orderId 上（message['1']
里没有 6/targetUrl），order_status_handler.extract_order_id 原来不看这里，
「已付款，待发货」只能进待处理队列等后续带单号的系统消息回填（15:11 才补上）。
"""

import tempfile
import unittest
from pathlib import Path

from app.db_manager import DBManager
from app.order_status_handler import OrderStatusHandler


class OrderStatusUnknownNotDowngradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = DBManager(str(Path(self.tmp.name) / 'orders.db'))
        with self.db.lock:
            self.db.conn.execute(
                "INSERT INTO cookies (id, value, user_id) VALUES (?, ?, ?)",
                ('acc1', 'k=v', 1),
            )
            self.db.conn.commit()

    def tearDown(self):
        try:
            self.db.conn.close()
        finally:
            self.tmp.cleanup()

    def _status(self, order_id):
        return (self.db.get_order_by_id(order_id) or {}).get('order_status')

    def test_unknown_does_not_overwrite_pending_ship(self):
        self.db.insert_or_update_order(
            order_id='3317065033091008859', item_id='1099473799253',
            buyer_id='70917950204', cookie_id='acc1',
            order_status='pending_ship',
        )
        self.db.insert_or_update_order(
            order_id='3317065033091008859', item_id='1099473799253',
            buyer_id='70917950204', cookie_id='acc1',
            order_status='unknown',
        )
        self.assertEqual(self._status('3317065033091008859'), 'pending_ship')

    def test_unknown_does_not_overwrite_processing(self):
        self.db.insert_or_update_order(
            order_id='ORD-P', cookie_id='acc1', order_status='processing',
        )
        self.db.insert_or_update_order(
            order_id='ORD-P', cookie_id='acc1', order_status='unknown',
        )
        self.assertEqual(self._status('ORD-P'), 'processing')

    def test_real_status_transition_still_applies(self):
        self.db.insert_or_update_order(
            order_id='ORD-T', cookie_id='acc1', order_status='pending_ship',
        )
        self.db.insert_or_update_order(
            order_id='ORD-T', cookie_id='acc1', order_status='shipped',
        )
        self.assertEqual(self._status('ORD-T'), 'shipped')

    def test_new_order_with_unknown_is_still_inserted(self):
        self.db.insert_or_update_order(
            order_id='ORD-N', cookie_id='acc1', order_status='unknown',
        )
        self.assertEqual(self._status('ORD-N'), 'unknown')


class PaymentTipOrderIdExtractionTests(unittest.TestCase):
    def setUp(self):
        self.handler = OrderStatusHandler()

    def test_tip_message_with_top_level_order_id(self):
        """[已付款，待发货] tip 消息：订单号只在 message['3'].orderId。"""
        message = {
            '1': {
                '2': '70917950204@goofish',
                '5': 1798700576454,
                '10': {
                    'reminderContent': '[已付款，待发货]',
                    'reminderUrl': (
                        'fleamarket://message_chat?itemId=1099473799253'
                        '&peerUserId=2204116595812&sid=70917950204'
                    ),
                },
            },
            '3': {'orderId': '3317065033091008859'},
        }
        self.assertEqual(
            self.handler.extract_order_id(message), '3317065033091008859'
        )

    def test_quoted_order_id_in_string_repr(self):
        """dict repr 里带引号的 'orderId': '123…' 也要能兜底匹配。"""
        message = {
            '1': '70917950204@goofish',
            '9': {'text': "orderId': '3317065033091008859'"},
        }
        self.assertEqual(
            self.handler.extract_order_id(message), '3317065033091008859'
        )

    def test_plain_order_id_pattern_still_works(self):
        message = {
            '1': '70917950204@goofish',
            '9': {'text': 'orderId=3317065033091008859'},
        }
        self.assertEqual(
            self.handler.extract_order_id(message), '3317065033091008859'
        )


if __name__ == '__main__':
    unittest.main()
