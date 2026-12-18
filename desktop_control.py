"""In-process adapter for the exact Halodive release pinned by the Windows build."""
import json
import re
import secrets
import sys
import threading
import time
from pathlib import Path

BROWSERS = {"chrome", "edge", "brave", "firefox", "opera"}
EDITORS = {"notepad", "word"}
APPS = BROWSERS | EDITORS | {"calculator", "paint", "file explorer", "excel", "powerpoint", "vlc", "vs code"}
KEYS = {"enter", "tab", "escape", "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
        "control+tab", "control+shift+tab", "control+t", "control+f", "control+l", "control+=", "control+-"}
SAFE_TEXT = re.compile(r"^[^\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]{1,2000}$")


def parse_actions(lines, launcher):
    """Validate the entire plan before dispatching even its first action."""
    if not isinstance(lines, list) or not 1 <= len(lines) <= 8:
        raise ValueError("A desktop task needs one to eight actions.")
    steps = []
    for line in lines:
        if not isinstance(line, str) or len(line) > 2048:
            raise ValueError("Invalid Windows action.")
        parts = line.split("|", 2)
        if len(parts) < 2:
            raise ValueError("Missing target app.")
        op, app = parts[:2]
        value = parts[2] if len(parts) == 3 else ""
        if app not in APPS or (op == "open") != (len(parts) == 2):
            raise ValueError("Unsupported Windows target or action.")
        if op == "open":
            pass
        elif op == "browse" and app in BROWSERS:
            address = launcher.destination(value)
            if not address or not address.startswith("https://") or not SAFE_TEXT.fullmatch(value):
                raise ValueError("Use an HTTPS address.")
            value = address
        elif op == "type" and app in EDITORS and SAFE_TEXT.fullmatch(value):
            pass
        elif op == "scroll" and value in ("up", "down"):
            pass
        elif op == "press" and value in KEYS and app in EDITORS | BROWSERS:
            if "+" in value and app not in BROWSERS:
                raise ValueError("That shortcut requires a browser.")
        elif op == "click" and len(value) <= 100 and SAFE_TEXT.fullmatch(value):
            pass
        else:
            raise ValueError("Unsupported action. Use a supported app, shortcut or visible button.")
        steps.append((op, app, value))
    return steps


class DesktopControl:
    def __init__(self, binary):
        self.binary = binary.resolve()
        self.lock = threading.Lock()
        self.native = self.recording = self.timeout = self.pending = None
        self.stop = threading.Event()

    def load(self):
        if self.native is not None:
            return
        import clr  # Use the CLR already hosted by pywebview.
        from System.Reflection import Assembly, BindingFlags
        if not getattr(sys, "frozen", False) and str(self.binary.parent / "engine") not in sys.path:
            sys.path.append(str(self.binary.parent / "engine"))
        import launcher
        from windows import Window
        self.launcher, self.Window = launcher, Window
        assembly = Assembly.LoadFile(str(self.binary))
        # Halodive 0.0.1 exposes these .NET types internally. Only fixed members
        # are bound here. No executable, method or module names come from chat.
        flags = BindingFlags.NonPublic
        for reference in assembly.GetReferencedAssemblies():
            if reference.Name in ("System.Speech", "UIAutomationClient", "UIAutomationTypes"):
                clr.AddReference(reference.FullName)
        self.mic = assembly.GetType("Halodive.Microphone", True)
        self.instance = flags | BindingFlags.Instance
        self.static = flags | BindingFlags.Static
        self.native = assembly.GetType("Halodive.Native", True).GetMethod("VisibleWindows", self.static)

    def dispose(self):
        if self.timeout:
            self.timeout.cancel()
            self.timeout = None
        if self.recording is not None:
            self.recording.Dispose()
            self.recording = None

    def expire(self, current):
        with self.lock:
            if self.recording is current:
                self.dispose()

    def start(self):
        from System import Array, Object, String, Type
        import clr
        from System import Environment
        prefs = Path(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)) / "Halodive/settings.json"
        device = "Windows default"
        try:
            device = json.loads(prefs.read_text(encoding="utf-8-sig")).get("Input") or device
        except (OSError, ValueError, AttributeError):
            pass
        ctor = self.mic.GetConstructor(self.instance, None, Array[Type]([clr.GetClrType(String)]), None)
        self.recording = ctor.Invoke(Array[Object]([String(device)]))
        self.timeout = threading.Timer(32, self.expire, (self.recording,))
        self.timeout.daemon = True
        self.timeout.start()

    def finish(self):
        if self.recording is None:
            raise ValueError("Recording expired. Try again.")
        from System import Array, Object
        try:
            self.mic.GetMethod("Level", self.instance).Invoke(self.recording, None)
            clip = self.mic.GetMethod("Finish", self.instance).Invoke(self.recording, None)
        finally:
            self.dispose()
        try:
            if self.mic.GetProperty("Installed", self.static).GetValue(None, None):
                return self.mic.GetMethod("Decode", self.static).Invoke(None, Array[Object]([clip]))
            from System.Speech.Recognition import DictationGrammar, SpeechRecognitionEngine
            engine = SpeechRecognitionEngine()
            try:
                engine.LoadGrammar(DictationGrammar())
                engine.SetInputToWaveStream(clip)
                match = engine.Recognize()
                return match.Text if match else ""
            finally:
                engine.Dispose()
        finally:
            clip.Dispose()

    def target(self, app, launched):
        process = self.launcher.APPS[app][0][:-4].casefold()
        if app == "calculator":
            process = "calculatorapp"
        until = time.monotonic() + (4 if launched else 0)
        while True:
            found = [item for item in self.native.Invoke(None, None) if item.App.casefold() == process]
            if len(found) == 1:
                target = found[0]
                target.Validate()
                return target
            if len(found) > 1:
                raise ValueError("More than one matching window. Keep only the intended window open.")
            if time.monotonic() >= until or self.stop.wait(.08):
                raise ValueError("No unique window found. Restore the requested app and try again.")

    def click(self, target, label):
        from System import IntPtr
        from System.Windows.Automation import (AutomationElement as UI, ControlType, InvokePattern,
                                               PropertyCondition, TreeScope)
        root = UI.FromHandle(IntPtr(target.Handle))
        matches = root.FindAll(TreeScope.Descendants, PropertyCondition(UI.NameProperty, label))
        choices = [m for m in matches if m.Current.ProcessId == target.Pid and m.Current.IsEnabled
                   and not m.Current.IsOffscreen and not m.Current.IsPassword
                   and m.Current.ControlType in (ControlType.Button, ControlType.Hyperlink, ControlType.MenuItem)]
        if len(choices) != 1:
            raise ValueError("Could not find one visible control with that exact label.")
        action = choices[0].GetCurrentPattern(InvokePattern.Pattern)
        target.Validate()
        if self.stop.is_set():
            raise ValueError("Cancelled before clicking.")
        action.Invoke()

    def perform(self, steps):
        opened, bound, completed = set(), {}, []
        for op, app, value in steps:
            if self.stop.is_set():
                return False, "Stopped after %d action(s)." % len(completed)
            try:
                if op in ("open", "browse"):
                    self.launcher.app_launch(app, True, value or None)
                    opened.add(app)
                    bound.pop(app, None)
                else:
                    target = bound.get(app) or self.target(app, app in opened)
                    bound[app] = target
                    target.Validate()
                    if self.stop.is_set():
                        return False, "Stopped after %d action(s)." % len(completed)
                    window = self.Window(dict(hwnd=target.Handle, pid=target.Pid, app=target.App))
                    if op == "click":
                        self.click(target, value)
                    elif op == "scroll":
                        window.deliver(dict(op="scroll", x=window.size[0]//2, y=window.size[1]//2,
                                            dy=360 if value == "down" else -360), "Background")
                    elif op == "type":
                        window.deliver(dict(op="type", text=value), "Background")
                    else:
                        mode = "Background"
                        if "+" in value:
                            from windows import user
                            user.SetForegroundWindow(target.Handle)
                            if self.stop.wait(.08):
                                return False, "Stopped before sending the shortcut."
                            target.Validate()
                            mode = "Drive"
                        window.deliver(dict(op="press", keys=value), mode)
                completed.append(op + " in " + app)
            except Exception as error:
                reason = str(error) if isinstance(error, ValueError) else "Windows could not complete the action."
                return False, "Stopped at action %d (%s in %s). %s" % (len(completed)+1, op, app, reason)
            if len(completed) < len(steps):
                self.stop.wait(.18)
        return True, "Sent Windows actions — " + ", ".join(completed) + "."

    def handle(self, body):
        if not isinstance(body, dict):
            raise ValueError("Invalid desktop request.")
        if body == {"action": "stop"}:
            self.stop.set()
            return {}
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Halodive is already working.")
        try:
            self.load()
            if body == {"action": "cancel"}:
                self.dispose()
                return {}
            if body == {"action": "finish"}:
                return {"text": self.finish()}
            if self.recording is not None:
                raise RuntimeError("Finish or cancel the recording first.")
            if body == {"action": "start"}:
                self.start()
                return {}
            if body.keys() == {"prepare"}:
                steps = parse_actions(body["prepare"], self.launcher)
                ticket = secrets.token_hex(24)
                self.pending = ticket, time.monotonic() + 90, steps
                return {"ticket": ticket, "steps": steps}
            if body.keys() == {"run"} or body.keys() == {"discard"}:
                pending = self.pending
                if not pending or pending[0] != body.get("run", body.get("discard")):
                    raise ValueError("Unknown plan.")
                self.pending = None
                if "discard" in body:
                    return {}
                if pending[1] < time.monotonic():
                    raise ValueError("Expired plan.")
                self.stop.clear()
                completed, report = self.perform(pending[2])
                return {"text": report, "completed": completed}
            raise ValueError("Unsupported desktop request.")
        finally:
            self.lock.release()
