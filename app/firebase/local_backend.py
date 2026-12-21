r"""100% Free Local Backend for Purrception / Meowtion (No Firebase Blaze Plan Needed).

Replaces the two paid Firebase Cloud Functions (`upload_clip` and `train`) + Cloud Storage
with a lightweight local HTTP server running on your PC over your home Wi-Fi, while still
using Firebase Spark (100% FREE, no credit card) for Auth and Realtime Database (RTDB).

Endpoints (identical wire format to the cloud version):
  POST /upload_clip?collar=<id>&ts=<ms>&ext=wav|imu
       Saves station-uploaded clips into ./local_storage/training/<owner>/<collar>/<ts>.<ext>
  GET  /o/<url-encoded-path>?alt=media
       Serves saved training clips and trained .tflite models to the ESP32-S3 station (OTA)
       and Dev Console.
  POST /train
       Reads your labelled clips from ./local_storage/training/<uid>/ + Firebase Spark RTDB,
       trains the upgraded int8 IMU + audio models locally (clip-level split, balanced class
       weights, 3-D IMU augmentation, EarlyStopping), saves them to ./local_storage/models/<uid>/,
       and updates users/<uid>/models + each station's config/modelVer in Firebase Spark RTDB.

Usage:
  1. Set PURRCEPTION_DB_URL to your FREE Firebase Spark Realtime Database URL:
       $env:PURRCEPTION_DB_URL = "https://<your-project>-default-rtdb.firebasedatabase.app"
  2. Run:
       & ".\.venv\Scripts\python.exe" app/firebase/local_backend.py
  3. Find your PC's local Wi-Fi IP (`ipconfig`, e.g. 192.168.1.50) and set:
       - firmware/station/main/config.h -> UPLOAD_CLIP_URL "http://192.168.1.50:8080/upload_clip"
       - firmware/station/main/ota.c    -> STORAGE_HOST    "http://192.168.1.50:8080/o"
       - app/dashboard/static/js/dev.js -> TRAIN_FN_URL    "http://localhost:8080/train"
"""
import base64
import json
import os
import pathlib
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import requests

# Reuse the exact upgraded DSP, augmentation, class-weight, and model-training helpers from main.py
# without requiring the firebase-functions / firebase-admin packages locally.
_HERE = pathlib.Path(__file__).resolve().parent
_STORAGE_ROOT = _HERE / "local_storage"
_DB_URL = os.environ.get(
    "PURRCEPTION_DB_URL",
    "https://purrception-app-default-rtdb.asia-southeast1.firebasedatabase.app",
).rstrip("/")
_OWNER_UID = os.environ.get("PURRCEPTION_OWNER_UID", "PUbGp1kYYrb7SsFZJk13xUNpN8y1")
_PORT = int(os.environ.get("PURRCEPTION_PORT", "8080"))

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+\Z")
_SAFE_TS = re.compile(r"^[0-9]+\Z")
MAX_CLIP_BYTES = 4 * 1024 * 1024


def _load_trainer_module():
    """Import functions/main.py with lightweight stubs for firebase_functions/firebase_admin so
    we reuse the exact same DSP, augmentation, clip-split, and TFLite export code."""
    import importlib.util
    import types

    for mod_name in ("firebase_functions", "firebase_admin"):
        if mod_name not in sys.modules:
            sys.modules[mod_name] = types.ModuleType(mod_name)

    ff = sys.modules["firebase_functions"]
    if not hasattr(ff, "https_fn"):
        https_fn = types.SimpleNamespace(
            on_request=lambda **kw: (lambda fn: fn),
            Request=object,
            Response=lambda body="", status=200, headers=None: (body, status, headers or {}),
        )
        options = types.SimpleNamespace(
            MemoryOption=types.SimpleNamespace(MB_256=256, GB_4=4096),
            CorsOptions=lambda **kw: kw,
        )
        ff.https_fn = https_fn
        ff.options = options

    fa = sys.modules["firebase_admin"]
    if not hasattr(fa, "initialize_app"):
        fa.initialize_app = lambda **kw: None
        fa.db = types.SimpleNamespace(reference=lambda *a, **kw: None)
        fa.storage = types.SimpleNamespace(bucket=lambda *a, **kw: None)
        fa.auth = types.SimpleNamespace(verify_id_token=lambda tok: {})

    # Also stub simulator so main.py's bottom import doesn't fail
    if "simulator" not in sys.modules:
        sim = types.ModuleType("simulator")
        sim.simulate = lambda *a, **kw: None
        sim.simulate_now = lambda *a, **kw: None
        sys.modules["simulator"] = sim

    spec = importlib.util.spec_from_file_location("purrception_train_main", _HERE / "functions" / "main.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rtdb_get(path, auth_token=None):
    params = {"auth": auth_token} if auth_token else {}
    r = requests.get(f"{_DB_URL}/{path.lstrip('/')}.json", params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def _rtdb_put(path, payload, auth_token=None):
    params = {"auth": auth_token} if auth_token else {}
    r = requests.put(f"{_DB_URL}/{path.lstrip('/')}.json", params=params, json=payload, timeout=15)
    r.raise_for_status()
    return r.json()


def _rtdb_patch(path, payload, auth_token=None):
    params = {"auth": auth_token} if auth_token else {}
    r = requests.patch(f"{_DB_URL}/{path.lstrip('/')}.json", params=params, json=payload, timeout=15)
    r.raise_for_status()
    return r.json()


def _jwt_uid(id_token):
    """Extract user_id/sub from a Firebase ID JWT payload (RTDB rules enforce actual auth)."""
    parts = id_token.split(".")
    if len(parts) < 2:
        return None
    pad = "=" * (-len(parts[1]) % 4)
    payload = json.loads(base64.urlsafe_b64decode(parts[1] + pad))
    return payload.get("user_id") or payload.get("sub")


def _load_local_clips(uid, id_token, trainer):
    devs = _rtdb_get(f"users/{uid}/devices", auth_token=id_token) or {}
    clips = []
    for _tok, dev in devs.items():
        if not isinstance(dev, dict) or dev.get("type") != "station":
            continue
        for ts, clip in (dev.get("clips") or {}).items():
            label, collar = clip.get("label"), clip.get("collar")
            if not label or not collar:
                continue
            wav_path = _STORAGE_ROOT / "training" / uid / collar / f"{ts}.wav"
            imu_path = _STORAGE_ROOT / "training" / uid / collar / f"{ts}.imu"
            if not wav_path.exists():
                continue
            try:
                audio, rate = trainer.parse_wav(wav_path.read_bytes())
                imu = np.zeros((0, trainer.IMU_AXES), np.int16)
                axes = int(clip.get("imuAxes", trainer.IMU_AXES))
                if imu_path.exists():
                    raw = np.frombuffer(imu_path.read_bytes(), dtype="<i2")
                    imu = raw[:(len(raw) // axes) * axes].reshape(-1, axes)
                a0, a1 = clip.get("trimStartMs"), clip.get("trimEndMs")
                if isinstance(a0, (int, float)):
                    s = int(a0 * rate / 1000)
                    e = int(a1 * rate / 1000) if isinstance(a1, (int, float)) else len(audio)
                    audio = audio[max(0, s):min(len(audio), e)]
                    if len(imu):
                        ir = int(clip.get("imuRateHz", trainer.IMU_RATE))
                        e1 = a1 if isinstance(a1, (int, float)) else 1e12
                        imu = imu[max(0, int(a0 * ir / 1000)):min(len(imu), int(e1 * ir / 1000))]
                clips.append({"label": label, "audio": audio, "imu": imu})
            except Exception as ex:
                print(f"[local_backend] skip {ts}: {ex}")
    return clips


class LocalBackendHandler(BaseHTTPRequestHandler):
    def _send_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")

    def _send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self._send_cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, code, text):
        body = text.encode("utf-8")
        self.send_response(code)
        self._send_cors()
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/info":
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
            except Exception:
                ip = "127.0.0.1"
            finally:
                s.close()
            return self._send_json(200, {"ip": ip, "url": f"http://{ip}:{_PORT}"})
        if parsed.path.startswith("/o/"):
            rel = urllib.parse.unquote(parsed.path[3:])
            target = (_STORAGE_ROOT / rel).resolve()
            if not str(target).startswith(str(_STORAGE_ROOT.resolve())) or not target.is_file():
                return self._send_text(404, "not found")
            data = target.read_bytes()
            ctype = "audio/wav" if target.suffix == ".wav" else "application/octet-stream"
            self.send_response(200)
            self._send_cors()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._send_json(200, {"ok": True, "service": "purrception-local-backend", "db_url": _DB_URL})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/upload_clip":
            return self._handle_upload_clip(parsed)
        if parsed.path == "/train":
            return self._handle_train()
        self._send_text(404, "unknown endpoint")

    def _handle_upload_clip(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        authz = self.headers.get("Authorization", "")
        token = authz[7:].strip() if authz[:7].lower() == "bearer " else (qs.get("token", [""])[0])
        collar = qs.get("collar", [""])[0]
        ts = qs.get("ts", [""])[0]
        ext = qs.get("ext", ["wav"])[0]
        if ext not in ("wav", "imu") or not _SAFE_ID.match(collar) or not _SAFE_TS.match(ts):
            return self._send_text(400, "bad collar/ts/ext")
        if not token:
            return self._send_text(401, "missing device token")

        owner = _OWNER_UID
        try:
            looked_up = _rtdb_get(f"deviceTokens/{token}/owner")
            if looked_up:
                owner = looked_up
        except Exception:
            # database.rules.json blocks unauthenticated reads of deviceTokens/ (Admin SDK only
            # in cloud); on this local LAN server, fall back to the configured owner UID.
            pass
        if not owner:
            return self._send_text(401, "unauthorized device token")

        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return self._send_text(400, "empty body")
        if length > MAX_CLIP_BYTES:
            return self._send_text(413, "clip too large")

        data = self.rfile.read(length)
        rel = f"training/{owner}/{collar}/{ts}.{ext}"
        out = _STORAGE_ROOT / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        print(f"[local_backend] saved {rel} ({len(data)} bytes)")
        self._send_json(200, {"ok": True, "path": rel})

    def _handle_train(self):
        authz = self.headers.get("Authorization", "")
        token = authz.split("Bearer ", 1)[1].strip() if "Bearer " in authz else ""
        uid = _jwt_uid(token) if token else None
        if not uid:
            return self._send_text(401, "unauthorized")

        try:
            _rtdb_put(f"users/{uid}/models/status", "training", auth_token=token)
            trainer = _load_trainer_module()
            clips = _load_local_clips(uid, token, trainer)
            if not clips:
                _rtdb_put(f"users/{uid}/models/status", "no-data", auth_token=token)
                return self._send_text(200, "no labelled local clips found")

            trainer.LABELS = sorted({c["label"] for c in clips if c.get("label")})
            if len(trainer.LABELS) < 2:
                _rtdb_put(f"users/{uid}/models/status", "not-enough-classes", auth_token=token)
                return self._send_text(200, f"need >=2 classes, found {trainer.LABELS}")

            results = {}
            out_dir = _STORAGE_ROOT / "models" / uid
            out_dir.mkdir(parents=True, exist_ok=True)
            for name in ("imu", "audio"):
                r = trainer.train_one(name, clips)
                if not r:
                    continue
                (out_dir / f"{name}_model.tflite").write_bytes(r["tflite"])
                results[name] = {k: r[k] for k in ("windows", "test_acc", "in_scale", "in_zp")}
                results[name]["bytes"] = len(r["tflite"])

            if not results:
                _rtdb_put(f"users/{uid}/models/status", "not-enough-data", auth_token=token)
                return self._send_text(200, "not enough data to train any stage")

            cur_ver = _rtdb_get(f"users/{uid}/models/version", auth_token=token) or 0
            version = int(cur_ver) + 1
            _rtdb_patch(
                f"users/{uid}/models",
                {"version": version, "status": "ready", "labels": trainer.LABELS, "results": results},
                auth_token=token,
            )

            devs = _rtdb_get(f"users/{uid}/devices", auth_token=token) or {}
            for tok, dev in devs.items():
                if isinstance(dev, dict) and dev.get("type") == "station":
                    _rtdb_put(f"users/{uid}/devices/{tok}/config/modelVer", version, auth_token=token)

            try:
                ev = trainer._full_eval(clips)
                if ev:
                    _rtdb_put(f"users/{uid}/models/eval", ev, auth_token=token)
            except Exception as ev_ex:
                _rtdb_put(f"users/{uid}/models/evalError", str(ev_ex)[:500], auth_token=token)

            print(f"[local_backend] trained v{version} for {uid}: {results}")
            self._send_json(200, {"version": version, "labels": trainer.LABELS, "results": results})
        except Exception as ex:
            print(f"[local_backend] train error: {ex}")
            try:
                _rtdb_patch(f"users/{uid}/models", {"status": "error", "error": str(ex)}, auth_token=token)
            except Exception:
                pass
            self._send_text(500, f"train error: {ex}")


if __name__ == "__main__":
    _STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    print(f"[local_backend] Listening on http://0.0.0.0:{_PORT}")
    print(f"[local_backend] Firebase Spark RTDB: {_DB_URL}")
    print(f"[local_backend] Local storage dir:   {_STORAGE_ROOT}")
    ThreadingHTTPServer(("0.0.0.0", _PORT), LocalBackendHandler).serve_forever()
