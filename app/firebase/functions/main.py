"""
Meowtion Cloud Functions (2nd gen, Python). Two endpoints:

  train       - server-side model training. POST with a dev-account Firebase ID token; reads that
                user's labelled clips from RTDB + Storage, trains a small int8 1-D CNN for each
                cascade stage, uploads the .tflite models to Storage under models/<uid>/, and bumps
                users/<uid>/models/{version,status,results} in RTDB.

  upload_clip - authenticated clip upload for the station. The station has no Firebase login, only a
                device token, so it cannot satisfy Storage rules directly. It POSTs the raw clip
                bytes here with its token; we verify the token maps to an owner
                (deviceTokens/<token>/owner) and write the file as admin to that owner's training
                area. This lets Storage rules deny ALL direct client writes while still allowing the
                token-auth station to upload. Storage layout is owner-scoped:
                    training/<owner-uid>/<collar>/<ts>.{wav,imu}
                which lets the Storage rules grant read only to the owning account.

Both run on the function's ambient service account; NO key file is checked in, so this stays clear of
the "no service-account key in firmware/dashboard" rule (this is neither).

Deploy:  firebase deploy --only functions      (run from app/firebase/)
"""
import json
import re
import struct

import numpy as np
from firebase_functions import https_fn, options
from firebase_admin import initialize_app, db, storage, auth

DB_URL = "https://meowtion-app-default-rtdb.europe-west1.firebasedatabase.app"
BUCKET = "meowtion-app.firebasestorage.app"
REGION = "europe-west1"
initialize_app(options={"databaseURL": DB_URL, "storageBucket": BUCKET})

LABELS = []   # discovered from the labelled data at runtime (any pet action); recorded in RTDB metadata
IMU_RATE, IMU_AXES = 104, 6
IMU_WIN, IMU_HOP = IMU_RATE, IMU_RATE // 2
AUDIO_RATE, AUDIO_WIN, AUDIO_HOP = 8000, 8000, 4000

# Storage path segments are interpolated into object names, so constrain them to safe characters to
# prevent path traversal / injection. Anchor the end with \Z, not $: in Python $ also matches just
# before a trailing newline, so "abc\n" would slip past ^...$ and ride into the object path.
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+\Z")
_SAFE_TS = re.compile(r"^[0-9]+\Z")


def ref(path):  # pragma: no cover  (thin RTDB wrapper; needs live Firebase)
    return db.reference(path, url=DB_URL)


# ======================== upload_clip (station, device-token auth) ========================
MAX_CLIP_BYTES = 4 * 1024 * 1024   # reject oversized uploads; a real clip is far smaller


@https_fn.on_request(region=REGION, memory=options.MemoryOption.MB_256, timeout_sec=120,
                     cors=options.CorsOptions(cors_origins=["*"], cors_methods=["post", "options"]))
def upload_clip(req: https_fn.Request) -> https_fn.Response:  # pragma: no cover  (integration: Firebase/Storage; tested via deploy + manual checks; the validation regexes are unit-tested separately)
    # Prefer the bearer token from the Authorization header; fall back to the legacy ?token= query
    # arg so an un-updated station still works. The header keeps the token out of URLs and logs.
    auth = req.headers.get("Authorization", "")
    token = auth[7:].strip() if auth[:7].lower() == "bearer " else req.args.get("token", "")
    collar = req.args.get("collar", "")
    ts = req.args.get("ts", "")
    ext = req.args.get("ext", "wav")
    if ext not in ("wav", "imu") or not _SAFE_ID.match(collar) or not _SAFE_TS.match(ts):
        return https_fn.Response("bad collar/ts/ext", status=400)
    # the device token is the station's capability; it maps to exactly one owner account
    owner = ref(f"deviceTokens/{token}/owner").get() if token else None
    if not owner:
        return https_fn.Response("unauthorized", status=401)
    data = req.get_data()
    if not data:
        return https_fn.Response("empty body", status=400)
    if len(data) > MAX_CLIP_BYTES:
        return https_fn.Response("clip too large", status=413)
    ctype = "audio/wav" if ext == "wav" else "application/octet-stream"
    path = f"training/{owner}/{collar}/{ts}.{ext}"
    storage.bucket().blob(path).upload_from_string(data, content_type=ctype)
    return https_fn.Response(json.dumps({"ok": True, "path": path}), status=200,
                             headers={"Content-Type": "application/json"})


# ======================== training ========================
def parse_wav(buf):
    if buf[:4] != b"RIFF" or buf[8:12] != b"WAVE":
        raise ValueError("not a WAV")
    pos, rate, data = 12, 8000, None
    while pos + 8 <= len(buf):
        cid, sz = buf[pos:pos + 4], struct.unpack_from("<I", buf, pos + 4)[0]
        body = pos + 8
        if cid == b"fmt " and body + 8 <= len(buf):   # bounds-check: a truncated fmt chunk must not
            rate = struct.unpack_from("<I", buf, body + 4)[0]   # walk off the end (raw struct.error)
        elif cid == b"data":
            data = buf[body:body + sz]
        pos = body + sz + (sz & 1)
    if data is None:
        raise ValueError("no data chunk")
    return np.frombuffer(data, dtype="<i2").copy(), rate


def load_clips(uid):  # pragma: no cover  (integration: reads RTDB + Storage)
    bucket = storage.bucket()
    devs = ref(f"users/{uid}/devices").get() or {}
    clips = []
    for token, dev in devs.items():
        if not isinstance(dev, dict) or dev.get("type") != "station":
            continue
        for ts, clip in (dev.get("clips") or {}).items():
            label, collar = clip.get("label"), clip.get("collar")
            if not label or not collar:
                continue
            try:
                # owner-scoped Storage layout: training/<uid>/<collar>/<ts>.{wav,imu}
                audio, rate = parse_wav(bucket.blob(f"training/{uid}/{collar}/{ts}.wav").download_as_bytes())
                imu = np.zeros((0, IMU_AXES), np.int16)
                axes = int(clip.get("imuAxes", IMU_AXES))
                imu_blob = bucket.blob(f"training/{uid}/{collar}/{ts}.imu")
                if imu_blob.exists():
                    raw = np.frombuffer(imu_blob.download_as_bytes(), dtype="<i2")
                    imu = raw[:(len(raw) // axes) * axes].reshape(-1, axes)
                a0, a1 = clip.get("trimStartMs"), clip.get("trimEndMs")
                if isinstance(a0, (int, float)):
                    s = int(a0 * rate / 1000)
                    e = int(a1 * rate / 1000) if isinstance(a1, (int, float)) else len(audio)
                    audio = audio[max(0, s):min(len(audio), e)]
                    if len(imu):
                        ir = int(clip.get("imuRateHz", IMU_RATE))
                        e1 = a1 if isinstance(a1, (int, float)) else 1e12
                        imu = imu[max(0, int(a0 * ir / 1000)):min(len(imu), int(e1 * ir / 1000))]
                clips.append({"label": label, "audio": audio, "imu": imu})
            except Exception as ex:
                print(f"skip {ts}: {ex}")
    return clips


def per_window_norm(x):
    x = x.astype(np.float32)
    x -= x.mean(axis=0, keepdims=True)
    return x / (np.max(np.abs(x)) + 1e-6)


def windows(arr, win, hop):
    if len(arr) < win:
        pad = np.zeros((win - len(arr),) + arr.shape[1:], dtype=arr.dtype)
        yield np.concatenate([arr, pad], axis=0)
        return
    for s in range(0, len(arr) - win + 1, hop):
        yield arr[s:s + win]


def build_dataset_with_groups(clips, kind):
    """Slice clips into normalised overlapping windows and return (X, y, groups), where each entry
    in `groups` is the originating clip index so train/test splits stay clip-grouped (no leakage
    of overlapping windows from the same 5 s clip across train and test)."""
    X, y, groups = [], [], []
    for clip_idx, c in enumerate(clips):
        if kind == "imu":
            src = c["imu"]
            if src.shape[0] == 0:
                continue
            win, hop, shape = IMU_WIN, IMU_HOP, (IMU_WIN, IMU_AXES)
        else:
            src = c["audio"].reshape(-1, 1)
            win, hop, shape = AUDIO_WIN, AUDIO_HOP, (AUDIO_WIN, 1)
        for w in windows(src, win, hop):
            X.append(per_window_norm(w).reshape(shape))
            y.append(LABELS.index(c["label"]))
            groups.append(clip_idx)
    return np.array(X, np.float32), np.array(y, np.int64), np.array(groups, np.int64)


def build_dataset(clips, kind):
    X, y, _ = build_dataset_with_groups(clips, kind)
    return X, y


def balanced_class_weights(y):
    """Inverse-frequency class weights {class_idx: weight} so minority behaviours (e.g. drink or
    moving) are not drowned out by dominant classes during training."""
    y = np.asarray(y, dtype=np.int64)
    if len(y) == 0:
        return {}
    classes, counts = np.unique(y, return_counts=True)
    n_samples = float(len(y))
    n_classes = float(len(classes))
    return {int(c): float(n_samples / (n_classes * cnt)) for c, cnt in zip(classes, counts)}


def clip_level_split(X, y, groups, test_size=0.2, seed=0):
    """Split windows into train/test strictly by clip group (never splitting overlapping windows
    from the same clip across train and test). Stratifies by clip label when each class has at
    least two clips; falls back to an unstratified clip split otherwise."""
    rng = np.random.default_rng(seed)
    uniq_clips = np.unique(groups)
    clip_labels = np.array([int(y[groups == cid][0]) for cid in uniq_clips], dtype=np.int64)

    test_clips = set()
    classes, counts = np.unique(clip_labels, return_counts=True)
    if len(uniq_clips) >= 2 and np.all(counts >= 2):
        for c in classes:
            c_ids = uniq_clips[clip_labels == c].copy()
            rng.shuffle(c_ids)
            n_te = max(1, int(round(len(c_ids) * test_size)))
            if n_te >= len(c_ids):
                n_te = len(c_ids) - 1
            test_clips.update(int(cid) for cid in c_ids[:n_te])
    else:
        shuffled = uniq_clips.copy()
        rng.shuffle(shuffled)
        n_te = max(1, int(round(len(shuffled) * test_size)))
        if n_te >= len(shuffled):
            n_te = max(1, len(shuffled) - 1)
        test_clips.update(int(cid) for cid in shuffled[:n_te])

    te_mask = np.isin(groups, list(test_clips))
    tr_mask = ~te_mask
    return X[tr_mask], X[te_mask], y[tr_mask], y[te_mask]


def _small_rotation_matrix(rng, max_deg=12.0):
    """Random 3-D rotation matrix (up to ±max_deg per axis) simulating collar twist on the neck."""
    angles = np.deg2rad(rng.uniform(-max_deg, max_deg, size=3))
    cx, cy, cz = np.cos(angles)
    sx, sy, sz = np.sin(angles)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float32)
    return rz @ ry @ rx


def augment_windows(X, y, kind, copies=2, seed=0):
    """Physics-aware data augmentation for the training split only.
    - IMU: small 3-D collar-orientation rotation (applied identically to accel & gyro), slight
      amplitude scaling, and light Gaussian noise.
    - Audio: small gain jitter, slight circular time-shift, and light background noise.
    Each augmented window is re-normalised with per_window_norm() to match collar inference."""
    if copies <= 0 or len(X) == 0:
        return X, y
    rng = np.random.default_rng(seed)
    xs, ys = [X], [y]
    for _ in range(copies):
        aug = np.empty_like(X)
        for i in range(len(X)):
            w = X[i].copy()
            if kind == "imu" and w.shape[-1] == 6:
                rot = _small_rotation_matrix(rng, max_deg=12.0)
                w[:, 0:3] = w[:, 0:3] @ rot.T
                w[:, 3:6] = w[:, 3:6] @ rot.T
                w *= float(rng.uniform(0.9, 1.1))
                w += rng.normal(0.0, 0.02, size=w.shape).astype(np.float32)
            else:
                shift = int(rng.integers(-max(1, w.shape[0] // 20), max(2, w.shape[0] // 20)))
                w = np.roll(w, shift, axis=0)
                w *= float(rng.uniform(0.85, 1.15))
                w += rng.normal(0.0, 0.015, size=w.shape).astype(np.float32)
            aug[i] = per_window_norm(w)
        xs.append(aug)
        ys.append(y.copy())
    return np.concatenate(xs, axis=0), np.concatenate(ys, axis=0)


def train_one(name, clips):  # pragma: no cover  (TensorFlow training; not a unit test target)
    import tensorflow as tf
    X, y, groups = build_dataset_with_groups(clips, name)
    if len(X) < 30 or len(np.unique(y)) < 2 or len(np.unique(groups)) < 2:
        return None
    Xtr, Xte, ytr, yte = clip_level_split(X, y, groups, test_size=0.2, seed=0)
    if len(Xtr) == 0 or len(Xte) == 0:
        return None
    Xtr_aug, ytr_aug = augment_windows(Xtr, ytr, name, copies=2, seed=0)
    weights = balanced_class_weights(ytr_aug)

    model = _make_model(name, X.shape[1:], len(LABELS))
    callbacks = [
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=8, restore_best_weights=True
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss", factor=0.5, patience=4, min_lr=1e-4
        ),
    ]
    model.fit(
        Xtr_aug, ytr_aug,
        validation_data=(Xte, yte),
        epochs=60,
        batch_size=32,
        class_weight=weights,
        callbacks=callbacks,
        verbose=0,
    )
    acc = float((model.predict(Xte, verbose=0).argmax(1) == yte).mean())

    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = lambda: ([Xtr[i:i + 1]] for i in range(min(200, len(Xtr))))
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = conv.inference_output_type = tf.int8
    tfl = conv.convert()
    scale, zp = tf.lite.Interpreter(model_content=tfl).get_input_details()[0]["quantization"]
    return {"tflite": bytes(tfl), "windows": int(len(X)), "test_acc": acc,
            "in_scale": float(scale), "in_zp": int(zp)}


# --- Held-out evaluation for the technical writeup. Trains fresh float models on a clip-level
# hold-out split and reports the CASCADE's real behaviour (IMU alone vs IMU+audio-confirm): overall
# accuracy, the confusion matrix, per-class precision/recall/F1, and how often the audio stage fires,
# changes the label and corrects it. Separate from the deployment path above so a metrics failure
# never blocks model delivery. ---
def _make_model(kind, input_shape, n_classes):  # pragma: no cover
    import tensorflow as tf
    L = tf.keras.layers
    if kind == "imu":
        m = tf.keras.Sequential([L.Input(input_shape),
            L.Conv1D(16, 5, padding="same", activation="relu"), L.MaxPool1D(2),
            L.Conv1D(32, 5, padding="same", activation="relu"), L.MaxPool1D(2),
            L.Conv1D(64, 3, padding="same", activation="relu"), L.GlobalAveragePooling1D(),
            L.Dense(32, activation="relu"), L.Dropout(0.3), L.Dense(n_classes, activation="softmax")])
    else:
        m = tf.keras.Sequential([L.Input(input_shape),
            L.Conv1D(8, 9, strides=4, padding="same", activation="relu"),
            L.Conv1D(16, 9, strides=4, padding="same", activation="relu"),
            L.Conv1D(32, 5, strides=2, padding="same", activation="relu"),
            L.Conv1D(32, 3, strides=2, padding="same", activation="relu"),
            L.GlobalAveragePooling1D(), L.Dense(32, activation="relu"), L.Dropout(0.3),
            L.Dense(n_classes, activation="softmax")])
    m.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return m


def _clip_windows(clip, kind):  # pragma: no cover
    if kind == "imu":
        src = clip["imu"]
        if src.shape[0] == 0:
            return None
        win, hop, shape = IMU_WIN, IMU_HOP, (IMU_WIN, IMU_AXES)
    else:
        src = clip["audio"].reshape(-1, 1)
        if len(src) == 0:
            return None
        win, hop, shape = AUDIO_WIN, AUDIO_HOP, (AUDIO_WIN, 1)
    ws = [per_window_norm(w).reshape(shape) for w in windows(src, win, hop)]
    return np.array(ws, np.float32) if ws else None


def _full_eval(clips, threshold=0.75):  # pragma: no cover  (TensorFlow; integration only)
    from collections import Counter
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
    labels = LABELS
    n = len(labels)
    idx = {l: i for i, l in enumerate(labels)}
    usable = [c for c in clips if c.get("label") in idx and c["imu"].shape[0] > 0 and len(c["audio"]) > 0]
    if len(usable) < 12:
        return None
    y = [idx[c["label"]] for c in usable]
    try:
        tr, te = train_test_split(list(range(len(usable))), test_size=0.25, stratify=y, random_state=0)
    except ValueError:
        tr, te = train_test_split(list(range(len(usable))), test_size=0.25, random_state=0)
    train_clips = [usable[i] for i in tr]
    test_clips = [usable[i] for i in te]
    import tensorflow as tf
    models = {}
    for kind in ("imu", "audio"):
        X, Y = build_dataset(train_clips, kind)
        if len(X) < 10 or len(np.unique(Y)) < 2:
            return None
        X_aug, Y_aug = augment_windows(X, Y, kind, copies=2, seed=0)
        weights = balanced_class_weights(Y_aug)
        shape = (IMU_WIN, IMU_AXES) if kind == "imu" else (AUDIO_WIN, 1)
        mdl = _make_model(kind, shape, n)
        es = tf.keras.callbacks.EarlyStopping(
            monitor="loss", patience=8, restore_best_weights=True
        )
        mdl.fit(X_aug, Y_aug, epochs=60, batch_size=32, class_weight=weights,
                callbacks=[es], verbose=0)
        models[kind] = mdl
    true, imu_pred, cas_pred = [], [], []
    fired = changed = corrected = 0
    for c in test_clips:
        t = idx[c["label"]]
        true.append(t)
        iw, aw = _clip_windows(c, "imu"), _clip_windows(c, "audio")
        ip = models["imu"].predict(iw, verbose=0).mean(0) if iw is not None else np.ones(n) / n
        ipred, iconf = int(ip.argmax()), float(ip.max())
        imu_pred.append(ipred)
        if iconf >= threshold or aw is None:
            cas_pred.append(ipred)
        else:
            fired += 1
            apred = int(models["audio"].predict(aw, verbose=0).mean(0).argmax())
            cas_pred.append(apred)
            if apred != ipred:
                changed += 1
            if apred == t and ipred != t:
                corrected += 1
    true, imu_pred, cas_pred = np.array(true), np.array(imu_pred), np.array(cas_pred)
    cm = confusion_matrix(true, cas_pred, labels=list(range(n))).tolist()
    p, r, f, _ = precision_recall_fscore_support(true, cas_pred, labels=list(range(n)), zero_division=0)
    pi, ri, fi, _ = precision_recall_fscore_support(true, imu_pred, labels=list(range(n)), zero_division=0)
    per_class = {labels[i]: {
        "imu": {"p": round(float(pi[i]), 3), "r": round(float(ri[i]), 3), "f1": round(float(fi[i]), 3)},
        "cascade": {"p": round(float(p[i]), 3), "r": round(float(r[i]), 3), "f1": round(float(f[i]), 3)}}
        for i in range(n)}
    return {
        "labels": labels, "threshold": threshold,
        "clips_by_label": dict(Counter(c["label"] for c in usable)),
        "n_train_clips": len(train_clips), "n_test_clips": len(test_clips),
        "imu_acc": round(float((imu_pred == true).mean()), 3),
        "cascade_acc": round(float((cas_pred == true).mean()), 3),
        "confusion": cm, "per_class": per_class,
        "audio_fired": fired, "audio_changed": changed, "audio_corrected": corrected,
        "audio_fired_frac": round(fired / len(test_clips), 3),
    }


@https_fn.on_request(region=REGION, memory=options.MemoryOption.GB_4, timeout_sec=3600,
                     cpu=2, concurrency=1,
                     cors=options.CorsOptions(cors_origins=["*"], cors_methods=["post", "options"]))
def train(req: https_fn.Request) -> https_fn.Response:  # pragma: no cover  (integration: Firebase + TensorFlow; tested via deploy + manual checks)
    # auth: must be a signed-in dev account (same gate as the dashboard)
    authz = req.headers.get("Authorization", "")
    token = authz.split("Bearer ", 1)[1] if "Bearer " in authz else ""
    try:
        uid = auth.verify_id_token(token)["uid"]
    except Exception:
        return https_fn.Response("unauthorized", status=401)
    if ref(f"config/devAccounts/{uid}").get() is not True:
        return https_fn.Response("not a dev account", status=403)

    ref(f"users/{uid}/models/status").set("training")
    try:
        clips = load_clips(uid)
        if not clips:
            ref(f"users/{uid}/models/status").set("no-data")
            return https_fn.Response("no labelled clips", status=200)
        global LABELS
        LABELS = sorted({c["label"] for c in clips if c.get("label")})   # classes from the data
        if len(LABELS) < 2:
            ref(f"users/{uid}/models/status").set("not-enough-classes")
            return https_fn.Response(f"need >=2 action classes, found {LABELS}", status=200)

        bucket = storage.bucket()
        results = {}
        for name in ("imu", "audio"):
            r = train_one(name, clips)
            if not r:
                continue
            blob = bucket.blob(f"models/{uid}/{name}_model.tflite")
            blob.upload_from_string(r["tflite"], content_type="application/octet-stream")
            results[name] = {k: r[k] for k in ("windows", "test_acc", "in_scale", "in_zp")}
            results[name]["bytes"] = len(r["tflite"])

        if not results:
            ref(f"users/{uid}/models/status").set("not-enough-data")
            return https_fn.Response("not enough data to train any stage", status=200)

        version = int(ref(f"users/{uid}/models/version").get() or 0) + 1
        ref(f"users/{uid}/models").update({"version": version, "status": "ready",
                                           "labels": LABELS, "results": results})

        # Mirror the version into each of this owner's station device configs. The station has only a
        # device token (no Firebase login), so the DB rules let it read ONLY its own
        # users/<uid>/devices/<token>/ subtree, not users/<uid>/models above it. Putting modelVer in
        # the device config is how the station learns a new model is ready: it compares this to its
        # stored copy and, when it increases, downloads models/<uid>/<name>_model.tflite and pushes
        # them to the collar over BLE OTA.
        for tok, dev in (ref(f"users/{uid}/devices").get() or {}).items():
            if isinstance(dev, dict) and dev.get("type") == "station":
                ref(f"users/{uid}/devices/{tok}/config/modelVer").set(version)

        # Held-out cascade evaluation for the technical writeup (best-effort: never fails the train).
        try:
            ev = _full_eval(clips)
            if ev:
                ref(f"users/{uid}/models/eval").set(ev)
        except Exception as ev_ex:  # noqa: BLE001
            ref(f"users/{uid}/models/evalError").set(str(ev_ex)[:500])

        return https_fn.Response(json.dumps({"version": version, "labels": LABELS, "results": results}), status=200)
    except Exception as ex:
        # Record the full error server-side (owner-only RTDB) for debugging, but return a generic
        # message to the caller , don't leak exception/stack detail to clients (CodeQL py/stack-trace-exposure).
        ref(f"users/{uid}/models").update({"status": "error", "error": str(ex)})
        return https_fn.Response("internal error", status=500)


# Simulated companion collar ("Purrminator"): a scheduled history generator + manual trigger.
# Imported here so the Firebase CLI discovers `simulate` and `simulate_now` in main's namespace.
from simulator import simulate, simulate_now  # noqa: E402,F401
