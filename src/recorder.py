import json
import os
import subprocess
import threading
from datetime import datetime
import imageio_ffmpeg


DEFAULT_CONFIG = {
    "app_name": "ROCK STUDIO",
    "developer": "KHALED ABD EL MONIEM",
    "theme": "cyber",
    "accent": "#00e5ff",
    "activated": False,
    "audio": {
        "system": True,
        "mic": True,
        "mix": True,
        "system_vol": 85,
        "mic_vol": 90,
        "mix_vol": 80,
    },
    "video": {
        "resolution": "1080p",
        "fps": 60,
        "quality": "ultra",
        "format": "mp4",
    },
    "save_dir": os.path.join(os.path.expanduser("~"), "Videos", "ROCK STUDIO"),
}


class ScreenRecorderEngine:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = self.load_config()
        self.process = None
        self.is_recording = False
        self.lock = threading.Lock()
        self.current_output_file = None
        self.ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        self.ensure_save_dir()

    def load_config(self) -> dict:
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        if not os.path.exists(self.config_path):
            self.save_config(DEFAULT_CONFIG)
            return json.loads(json.dumps(DEFAULT_CONFIG))
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = json.loads(json.dumps(DEFAULT_CONFIG))
            self._deep_update(merged, data)
            return merged
        except Exception:
            return json.loads(json.dumps(DEFAULT_CONFIG))

    def _deep_update(self, target: dict, updates: dict):
        for k, v in updates.items():
            if isinstance(v, dict) and isinstance(target.get(k), dict):
                self._deep_update(target[k], v)
            else:
                target[k] = v

    def save_config(self, new_cfg: dict | None = None) -> dict:
        if new_cfg is not None:
            self._deep_update(self.config, new_cfg)
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)
        self.ensure_save_dir()
        return self.config

    def ensure_save_dir(self):
        folder = self.config.get("save_dir") or os.path.join(
            os.path.expanduser("~"), "Videos", "ROCK STUDIO"
        )
        os.makedirs(folder, exist_ok=True)
        self.config["save_dir"] = folder

    def _resolution_size(self) -> str:
        res = self.config["video"].get("resolution", "1080p")
        if res == "720p":
            return "1280x720"
        if res == "1440p":
            return "2560x1440"
        return "1920x1080"

    def _quality_crf(self) -> str:
        q = self.config["video"].get("quality", "ultra")
        mapping = {
            "light": "26",
            "medium": "22",
            "high": "18",
            "ultra": "15",
        }
        return mapping.get(q, "16")

    def start_recording(self) -> dict:
        with self.lock:
            if self.is_recording:
                return {"ok": False, "message": "التسجيل شغال بالفعل"}
            if not self.config.get("activated", False):
                return {"ok": False, "message": "فعّل التطبيق أولاً قبل البدء"}

            self.ensure_save_dir()
            ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            ext = self.config["video"].get("format", "mp4")
            filename = f"ROCK_STUDIO_{ts}.{ext}"
            out_path = os.path.join(self.config["save_dir"], filename)
            self.current_output_file = out_path

            fps = int(self.config["video"].get("fps", 60))
            size = self._resolution_size()
            crf = self._quality_crf()

            cmd = [
                self.ffmpeg_exe,
                "-y",
                "-f",
                "gdigrab",
                "-framerate",
                str(fps),
                "-i",
                "desktop",
            ]

            audio_cfg = self.config.get("audio", {})
            use_mic = bool(audio_cfg.get("mic", False))
            audio_added = False
            if use_mic:
                cmd.extend(["-f", "dshow", "-i", "audio=Microphone"])
                audio_added = True

            cmd.extend([
                "-vf",
                f"scale={size}:flags=lanczos",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                crf,
                "-pix_fmt",
                "yuv420p",
            ])

            if audio_added:
                cmd.extend(["-c:a", "aac", "-b:a", "192k"])

            cmd.append(out_path)

            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            try:
                self.process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                self.is_recording = True
                return {
                    "ok": True,
                    "message": "بدأ تسجيل الشاشة",
                    "file": out_path,
                }
            except Exception as e:
                self.process = None
                self.is_recording = False
                return {"ok": False, "message": f"تعذر بدء التسجيل: {e}"}

    def stop_recording(self) -> dict:
        with self.lock:
            if not self.is_recording or self.process is None:
                return {"ok": False, "message": "لا يوجد تسجيل نشط حالياً"}

            try:
                if self.process.stdin:
                    self.process.stdin.write(b"q\n")
                    self.process.stdin.flush()
                self.process.wait(timeout=8)
            except Exception:
                try:
                    self.process.terminate()
                    self.process.wait(timeout=4)
                except Exception:
                    self.process.kill()

            saved_file = self.current_output_file
            self.process = None
            self.is_recording = False
            return {
                "ok": True,
                "message": "تم إيقاف وحفظ الفيديو",
                "file": saved_file,
            }
