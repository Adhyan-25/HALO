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
        if app not in APPS or (op in ("open", "inspect")) != (len(parts) == 2):
            raise ValueError("Unsupported Windows target or action.")
        if op in ("open", "inspect"):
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
        self.native = self.recording = self.timeout = self.pending = self.last_frame = None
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

    def snapshot(self, target):
        from System import Array, Object
        target.Validate()
        frame = self.mic.Assembly.GetType("Halodive.Native").GetMethod("Snapshot", self.static)
        image = frame.Invoke(None, Array[Object]([target]))
        target.Validate()
        if not image or len(image) > 2_000_000:
            raise ValueError("Could not read this window.")
        return image

    def read_labels(self, image):
        # Use the Windows OCR index in the pinned assembly. It runs on the local JPEG.
        from System import Array, Object, String
        pointer = self.mic.Assembly.GetType("Halodive.PointerRequest")
        request = pointer.GetMethod("Parse", self.static).Invoke(None, Array[Object]([String("click Button")]))
        job = pointer.GetMethod("ReadText", self.instance).Invoke(request, Array[Object]([String(image)]))
        if not job.Wait(2500) or job.Result is None:
            return ""
        index = job.Result
        labels = index.GetType().GetField("Labels", self.instance).GetValue(index)
        return "\n".join(str(line) for line in labels.Keys)[:1400]

    def observe(self, target, before, wait_for_change):
        # Wait for a paint, then prefer two matching captures over a loading frame.
        limit = time.monotonic() + (1.25 if wait_for_change else .45)
        last = None
        while not self.stop.is_set():
            image = self.snapshot(target)
            if time.monotonic() >= limit or (image == last and (not wait_for_change or image != before)):
                break
            last = image
            self.stop.wait(.065)
        if self.stop.is_set():
            raise ValueError("Stopped.")
        try:
            labels = self.read_labels(image)
        except Exception:
            labels = ""
        target.Validate()
        return {"image": image, "visible": labels, "changed": None if before is None else image != before}

    @staticmethod
    def editor_text(window):
        """Read only the validated typing target for an exact local insertion check."""
        import ctypes as c
        from ctypes import wintypes as w
        try:
            hwnd = window.keyboard_target(typing=True)
            result = c.c_size_t()
            text = c.create_unicode_buffer(4097)
            ok = c.windll.user32.SendMessageTimeoutW(
                w.HWND(hwnd), 0x000D, len(text), c.byref(text), 2, 60, c.byref(result))
            if ok and result.value < len(text) - 1:
                return hwnd, text.value
        except (AttributeError, OSError, ValueError, TypeError):
            pass
        return None

    def perform(self, step, bound):
        op, app, value = step
        launch = op in ("open", "browse")
        before = previous = None
        if self.stop.is_set():
            raise ValueError("Stopped.")
        if launch:
            self.launcher.app_launch(app, True, value or None)
            target = self.target(app, True)
        else:
            target = bound.get(app) or self.target(app, False)
            target.Validate()
            if op != "inspect":
                before = self.snapshot(target)
                if self.stop.is_set():
                    raise ValueError("Stopped.")
                window = self.Window(dict(hwnd=target.Handle, pid=target.Pid, app=target.App))
                if op == "click":
                    self.click(target, value)
                elif op == "scroll":
                    window.deliver(dict(op="scroll", x=window.size[0]//2, y=window.size[1]//2,
                                        dy=360 if value == "down" else -360), "Background")
                elif op == "type":
                    if app == "notepad":
                        previous = self.editor_text(window)
                    if self.stop.is_set():
                        raise ValueError("Stopped.")
                    window.deliver(dict(op="type", text=value), "Background")
                else:
                    mode = "Background"
                    if "+" in value:
                        from windows import user
                        user.SetForegroundWindow(target.Handle)
                        if self.stop.wait(.08):
                            raise ValueError("Stopped before sending the shortcut.")
                        target.Validate()
                        mode = "Drive"
                    window.deliver(dict(op="press", keys=value), mode)
        bound[app] = target
        if launch and self.stop.wait(.25):
            raise ValueError("Stopped.")
        observation = self.observe(target, before, before is not None)
        if previous and observation["changed"]:
            current = self.editor_text(window)
            if current and current[0] == previous[0]:
                old, new = previous[1], current[1]
                # Require one exact insertion, not just an occurrence in an existing document.
                index = 0
                while index < len(old) and index < len(new) and old[index] == new[index]:
                    index += 1
                observation["inserted"] = any(
                    new == old[:pos] + value + old[pos:]
                    for pos in range(index, -1, -1) if new.startswith(value, pos))
        return observation

    def ticket(self, steps, bound, count):
        token = secrets.token_hex(24)
        self.pending = token, time.monotonic() + 180, steps, bound, count
        return token

    def advance(self, body):
        pending = self.pending
        if not pending or pending[0] != next(iter(body.values())):
            raise ValueError("Unknown plan.")
        self.pending = None
        _, expiry, steps, bound, count = pending
        if "discard" in body:
            return {}
        if expiry < time.monotonic() or self.stop.is_set() or not steps or count >= 8:
            raise ValueError("Stopped or expired plan.")
        self.last_frame = None
        step = steps[0]
        try:
            observation = self.perform(step, bound)
            if self.stop.is_set():
                raise ValueError("Stopped.")
        except Exception as error:
            reason = str(error) if isinstance(error, ValueError) else "Window unavailable or capture failed."
            return {"completed": False, "text": f"Stopped at action {count+1} ({step[0]} in {step[1]}). {reason} Check the app before retrying."}
        frame = secrets.token_hex(24)
        self.last_frame = frame, time.monotonic() + 180, bound[step[1]]
        return {"completed": True, "frame": frame, "observation": observation, "text": f"{step[0]} · {step[1]}",
                "next": self.ticket(steps[1:], bound, count+1) if steps[1:] else None}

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
            if body == {"action": "end"}:
                self.pending = self.last_frame = None
                return {}
            if body.keys() == {"refresh"}:
                frame = self.last_frame
                if not frame or frame[0] != body["refresh"] or time.monotonic() > frame[1]:
                    raise ValueError("Window check expired.")
                self.last_frame = None
                if self.stop.wait(.4):
                    raise ValueError("Stopped.")
                return {"observation": self.observe(frame[2], None, False)}
            if body.keys() == {"prepare"}:
                self.last_frame = None
                steps = parse_actions(body["prepare"], self.launcher)
                self.stop.clear()
                return {"ticket": self.ticket(steps, {}, 0), "steps": steps}
            if body.keys() == {"run"} or body.keys() == {"discard"}:
                return self.advance(body)
            raise ValueError("Unsupported desktop request.")
        finally:
            self.lock.release()
