"""密码登录槽位归还：看门狗与正常收尾共用，只归还一次；注销带实例校验。

回归故障（2026-12-30）：上一版把 context.close()/playwright.stop() 放进守护线程
（cleanup_with_timeout）去关，换线程关闭同步 Playwright 报
"Cannot switch to a different thread"——那个线程的 event loop 残留 running 状态，
asyncio.to_thread 复用该线程后再 sync_playwright().start() 直接报
"Playwright Sync API inside the asyncio loop"，老虎账号三次密码登录全部秒失败。

修复：关闭回到创建 Playwright 的本线程；防卡死的办法改成看门狗——超时后从
定时器线程归还槽位。槽位归还原只有正常收尾一个调用方，现在正常收尾和看门狗
会竞争，必须只归还一次（browser_limit 是普通 Semaphore，多释放一次并发上限
就被抬高）。
"""

import threading
import unittest
from unittest import mock

from utils.xianyu_slider_stealth import (
    PasswordLoginSlots,
    SliderConcurrencyManager,
)


class PasswordLoginSlotsTests(unittest.TestCase):

    def test_release_all_releases_both_slots_once(self):
        slots = PasswordLoginSlots('user_a', 'user_a')
        slots.mark_browser_slot_held()
        with mock.patch('utils.xianyu_slider_stealth.browser_limit.release_slot') as release, \
             mock.patch('utils.xianyu_slider_stealth.concurrency_manager.unregister_instance') as unreg:
            slots.release_all(instance='inst')
            slots.release_all(instance='inst')
        release.assert_called_once_with("密码登录")
        unreg.assert_called_once_with('user_a', instance='inst')

    def test_release_all_without_browser_slot_does_not_release(self):
        """早退（没拿到浏览器槽位）时不能去 release 别人的槽位。"""
        slots = PasswordLoginSlots('user_a', 'user_a')
        with mock.patch('utils.xianyu_slider_stealth.browser_limit.release_slot') as release, \
             mock.patch('utils.xianyu_slider_stealth.concurrency_manager.unregister_instance') as unreg:
            slots.release_all()
        release.assert_not_called()
        unreg.assert_called_once_with('user_a', instance=None)

    def test_watchdog_and_normal_release_race_only_once(self):
        slots = PasswordLoginSlots('user_a', 'user_a')
        slots.mark_browser_slot_held()
        with mock.patch('utils.xianyu_slider_stealth.browser_limit.release_slot') as release, \
             mock.patch('utils.xianyu_slider_stealth.concurrency_manager.unregister_instance') as unreg:
            threads = [
                threading.Thread(target=slots.release_all, kwargs={'watchdog': i % 2 == 0})
                for i in range(8)
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        release.assert_called_once_with("密码登录")
        unreg.assert_called_once()


class UnregisterInstanceGuardTests(unittest.TestCase):

    def setUp(self):
        self.manager = SliderConcurrencyManager()
        with self.manager.instance_lock:
            self.manager.active_instances.clear()

    def test_unregister_with_instance_keeps_newer_registration(self):
        old, new = object(), object()
        self.manager.register_instance('u1', old)
        self.manager.register_instance('u1', new)  # 看门狗归还后同一账号又起了新登录
        self.manager.unregister_instance('u1', instance=old)  # 卡死线程的迟到收尾
        self.assertIn('u1', self.manager.active_instances)
        self.assertIs(self.manager.active_instances['u1']['instance'], new)

    def test_unregister_without_instance_removes(self):
        self.manager.register_instance('u1', object())
        self.manager.unregister_instance('u1')
        self.assertNotIn('u1', self.manager.active_instances)


class LoginFunctionScopeTests(unittest.TestCase):

    def test_no_local_threading_import_in_login_function(self):
        """函数体内一句 `import threading` 会把整个函数的 threading 变成局部名，
        在它执行之前引用就会 UnboundLocalError（2026-12-31 线上：登录成功拿到
        Cookie 后，finally 里的看门狗 Timer 抛这个错，把成功的返回值也吞了）。
        """
        import inspect
        from utils.xianyu_slider_stealth import XianyuSliderStealth

        src = inspect.getsource(XianyuSliderStealth.login_with_password_playwright)
        self.assertNotIn('import threading', src)


if __name__ == '__main__':
    unittest.main()
