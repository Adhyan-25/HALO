"""Windows-only integration check with a disposable text box and no live microphone."""
from pathlib import Path
from types import SimpleNamespace
import os
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop_control import DesktopControl


def verify():
    bridge = DesktopControl(Path(__file__).resolve().parents[1] / "build/halodive/Halodive.exe")
    bridge.load()
    import clr
    clr.AddReference("System.Windows.Forms")
    from System import Array, Object, Type
    from System.IO import MemoryStream, Stream
    from System.Speech.AudioFormat import AudioBitsPerSample, AudioChannel, SpeechAudioFormatInfo
    from System.Speech.Synthesis import SpeechSynthesizer
    from System.Windows.Forms import Application, Form, FormStartPosition, TextBox

    audio = MemoryStream()
    synth = SpeechSynthesizer()
    try:
        synth.SetOutputToAudioStream(audio, SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono))
        synth.Speak("Tell me about the solar system.")
    finally:
        synth.Dispose()
    audio.Position = 0
    ctor = bridge.mic.GetConstructor(bridge.instance, None, Array[Type]([clr.GetClrType(Stream)]), None)
    bridge.recording = ctor.Invoke(Array[Object]([audio]))
    time.sleep(audio.Length / 32000 + .2)
    result = bridge.handle({"action":"finish"})
    assert "solar system" in result["text"].lower()
    assert bridge.recording is None

    form = Form()
    form.StartPosition = FormStartPosition.Manual
    form.Left = -25000
    form.ShowInTaskbar = False
    field = TextBox()
    form.Controls.Add(field)
    try:
        form.Show()
        field.Focus()
        Application.DoEvents()
        bridge.target = lambda *_: SimpleNamespace(Handle=form.Handle.ToInt64(), Pid=os.getpid(),
                                                  App="notepad", Validate=lambda: None)
        plan = bridge.handle({"prepare":["type|notepad|" + result["text"]]})
        assert field.Text == ""
        report = bridge.handle({"run":plan["ticket"]})
        Application.DoEvents()
        assert report["completed"], report
        assert field.Text == result["text"], "The test edit did not receive the dispatched text"
        print("PASS local speech replay, bound Windows input and observed text")
    finally:
        form.Close()
        form.Dispose()


if __name__ == "__main__":
    verify()
