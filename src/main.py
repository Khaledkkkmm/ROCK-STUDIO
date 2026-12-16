import json
import os
import threading
import keyboard
import webview
from recorder import ScreenRecorderEngine


CONFIG_PATH = os.path.join(
    os.path.expanduser("~"), "AppData", "Local", "ROCK STUDIO", "config.json"
)


class StudioBridge:
    def __init__(self, recorder: ScreenRecorderEngine):
        self.recorder = recorder
        self._window = None

    def set_window(self, win):
        self._window = win

    def get_state(self) -> dict:
        return {
            "config": self.recorder.config,
            "recording": self.recorder.is_recording,
            "last_file": self.recorder.current_output_file,
        }

    def toggle_activation(self) -> dict:
        current = bool(self.recorder.config.get("activated", False))
        new_val = not current
        if not new_val and self.recorder.is_recording:
            self.recorder.stop_recording()
        self.recorder.save_config({"activated": new_val})
        return self.get_state()

    def update_theme(self, theme: str) -> dict:
        if theme in ("dark", "light", "cyber"):
            self.recorder.save_config({"theme": theme})
        return self.get_state()

    def save_settings(self, payload: dict) -> dict:
        allowed = {}
        for key in ("theme", "accent", "save_dir", "audio", "video"):
            if key in payload:
                allowed[key] = payload[key]
        self.recorder.save_config(allowed)
        return self.get_state()

    def hotkey_start(self):
        res = self.recorder.start_recording()
        self._push_state(res)

    def hotkey_stop(self):
        res = self.recorder.stop_recording()
        self._push_state(res)

    def _push_state(self, action_res: dict | None = None):
        if not self._window:
            return
        state = self.get_state()
        if action_res is not None:
            state["last_action"] = action_res
        js_payload = json.dumps(state, ensure_ascii=False)
        try:
            self._window.evaluate_js(f"window.renderState && window.renderState({js_payload});")
        except Exception:
            pass


def _register_hotkeys(bridge: StudioBridge):
    try:
        keyboard.add_hotkey("f9", bridge.hotkey_start)
        keyboard.add_hotkey("f8", bridge.hotkey_stop)
    except Exception:
        pass


def main():
    recorder = ScreenRecorderEngine(CONFIG_PATH)
    bridge = StudioBridge(recorder)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    ui_path = os.path.join(base_dir, "ui.html")

    window = webview.create_window(
        title="ROCK STUDIO",
        url=ui_path,
        width=1120,
        height=740,
        min_size=(900, 600),
        js_api=bridge,
    )
    bridge.set_window(window)

    t = threading.Thread(target=_register_hotkeys, args=(bridge,), daemon=True)
    t.start()

    webview.start(debug=False)


if __name__ == "__main__":
    main()
