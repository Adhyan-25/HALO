import ctypes
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import desktop


class Event:
    def __iadd__(self, handler):
        self.handler = handler
        return self


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.core = SimpleNamespace(ProcessFailed=Event(), Reload=Mock())
        self.control = SimpleNamespace(CoreWebView2=None, CoreWebView2InitializationCompleted=Event())
        self.form = SimpleNamespace(FormClosing=Event(), IsDisposed=False,
                                    Handle=SimpleNamespace(ToInt64=lambda: 1),
                                    browser=SimpleNamespace(webview=self.control))
        self.busy = Mock(return_value=False)
        self.installing = Mock(return_value=False)
        self.ask = Mock(return_value=7)
        dialog = SimpleNamespace(user32=SimpleNamespace(MessageBoxW=self.ask))
        windows = patch.object(ctypes, "windll", dialog, create=True)
        windows.start()
        self.addCleanup(windows.stop)

    def attach(self):
        desktop.watch_window(self.form, self.busy, self.installing)

    def cancelled(self, reason="UserClosing", cancel=False):
        event = SimpleNamespace(CloseReason=reason, Cancel=cancel)
        self.form.FormClosing.handler(self.form, event)
        return event.Cancel

    def test_active_close_defaults_to_stay_and_respects_confirmation(self):
        self.attach()
        self.busy.return_value = True
        self.assertTrue(self.cancelled())
        self.assertTrue(self.cancelled("TaskManagerClosing"))
        self.assertEqual(self.ask.call_args.args[-1], 0x124)
        self.ask.return_value = 6
        self.assertFalse(self.cancelled())
        self.assertEqual(self.ask.call_count, 3)

    def test_idle_update_shutdown_and_prior_cancellation(self):
        self.attach()
        self.assertFalse(self.cancelled())
        self.busy.return_value = True
        self.assertTrue(self.cancelled(cancel=True))
        self.assertFalse(self.cancelled("WindowsShutDown"))
        self.installing.return_value = True
        self.assertFalse(self.cancelled())
        self.ask.assert_not_called()

    def test_renderer_failure_recovers_only_once_and_logs_no_content(self):
        self.attach()
        self.control.CoreWebView2 = self.core
        self.control.CoreWebView2InitializationCompleted.handler(self.control, SimpleNamespace(IsSuccess=True))
        with self.assertLogs("halo.desktop", level="INFO") as logs:
            for kind in ("GpuProcessExited", "RenderProcessUnresponsive", "RenderProcessExited", "RenderProcessExited"):
                self.core.ProcessFailed.handler(self.core, SimpleNamespace(ProcessFailedKind=kind, Message="private"))
        self.core.Reload.assert_called_once_with()
        self.assertNotIn("private", str(logs.output))

    def test_already_ready_disposed_window_is_not_reloaded(self):
        self.control.CoreWebView2 = self.core
        self.attach()
        self.form.IsDisposed = True
        with self.assertLogs("halo.desktop", level="WARNING"):
            self.core.ProcessFailed.handler(self.core, SimpleNamespace(ProcessFailedKind="RenderProcessExited"))
        self.core.Reload.assert_not_called()
