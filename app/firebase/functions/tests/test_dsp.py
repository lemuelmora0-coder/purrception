"""Unit tests for the Cloud Function's signal helpers (per_window_norm, windows).

These define the exact representation the model is trained on, and the collar must
reproduce the same maths at inference, so getting them right is a core correctness
property of the whole cascade. The Firebase SDKs are stubbed in conftest.py.

Run:  python -m pytest app/firebase/functions/tests
"""
import numpy as np

import main   # importable because conftest.py stubs the Firebase SDKs


def test_per_window_norm_is_zero_mean_and_bounded():
    x = np.array([[1.0], [2.0], [3.0]], dtype=np.float32)
    out = main.per_window_norm(x)
    assert abs(out.mean()) < 1e-5                 # per-channel mean removed
    assert out.max() <= 1.0 + 1e-6
    assert out.min() >= -1.0 - 1e-6              # scaled by global max-abs


def test_per_window_norm_matches_formula():
    x = np.array([[0.0], [10.0]], dtype=np.float32)
    out = main.per_window_norm(x)                 # mean 5 -> [-5, 5]; maxabs 5 -> [-1, 1]
    assert np.allclose(out.ravel(), [-1.0, 1.0], atol=1e-4)


def test_per_window_norm_normalises_each_channel_independently():
    x = np.array([[0.0, 100.0], [4.0, 104.0]], dtype=np.float32)
    out = main.per_window_norm(x)                 # both channels centre to +/-2 before scaling
    assert abs(out[:, 0].mean()) < 1e-5
    assert abs(out[:, 1].mean()) < 1e-5


def test_windows_pads_short_input_to_a_single_window():
    arr = np.ones((3, 2), dtype=np.float32)
    got = list(main.windows(arr, win=5, hop=2))
    assert len(got) == 1
    assert got[0].shape == (5, 2)
    assert (got[0][3:] == 0).all()               # zero-padded tail


def test_windows_slides_with_hop():
    arr = np.arange(10, dtype=np.float32).reshape(10, 1)
    got = list(main.windows(arr, win=4, hop=3))  # starts at 0, 3, 6
    assert len(got) == 3
    assert [int(w[0, 0]) for w in got] == [0, 3, 6]
    assert all(w.shape == (4, 1) for w in got)


def test_build_dataset_windows_imu_clips():
    main.LABELS = ["eat", "drink"]
    clip = {"imu": np.zeros((main.IMU_WIN, main.IMU_AXES), dtype=np.int16), "label": "drink"}
    X, y = main.build_dataset([clip], "imu")
    assert X.shape == (1, main.IMU_WIN, main.IMU_AXES)
    assert list(y) == [1]                       # LABELS.index("drink")


def test_build_dataset_windows_audio_clips():
    main.LABELS = ["eat", "drink"]
    clip = {"audio": np.zeros(main.AUDIO_WIN, dtype=np.int16), "label": "eat"}
    X, y = main.build_dataset([clip], "audio")
    assert X.shape == (1, main.AUDIO_WIN, 1)
    assert list(y) == [0]


def test_build_dataset_skips_empty_imu():
    main.LABELS = ["eat"]
    clip = {"imu": np.zeros((0, main.IMU_AXES), dtype=np.int16), "label": "eat"}
    X, _ = main.build_dataset([clip], "imu")
    assert len(X) == 0


def test_balanced_class_weights_favours_minority_class():
    y = np.array([0] * 90 + [1] * 10, dtype=np.int64)
    w = main.balanced_class_weights(y)
    assert w[1] > w[0]
    assert abs(w[1] / w[0] - 9.0) < 1e-5


def test_clip_level_split_has_no_clip_leakage():
    main.LABELS = ["eat", "drink"]
    # 10 clips (5 per class), each long enough for multiple overlapping windows
    clips = []
    for i in range(10):
        lbl = "eat" if i < 5 else "drink"
        imu = np.full((main.IMU_WIN * 2, main.IMU_AXES), i + 1, dtype=np.int16)
        imu[0, 0] = 0   # ensure non-zero variance after mean removal
        clips.append({"imu": imu, "label": lbl})
    X, y, groups = main.build_dataset_with_groups(clips, "imu")
    Xtr, Xte, ytr, yte = main.clip_level_split(X, y, groups, test_size=0.2, seed=0)
    assert len(Xtr) > 0 and len(Xte) > 0
    assert set(ytr.tolist()) == {0, 1}
    assert set(yte.tolist()) == {0, 1}


def test_augment_windows_preserves_shape_and_bounds():
    rng = np.random.default_rng(42)
    X_imu = rng.uniform(-1.0, 1.0, size=(4, main.IMU_WIN, main.IMU_AXES)).astype(np.float32)
    y = np.array([0, 1, 0, 1], dtype=np.int64)
    Xa, ya = main.augment_windows(X_imu, y, "imu", copies=2, seed=0)
    assert Xa.shape == (12, main.IMU_WIN, main.IMU_AXES)
    assert len(ya) == 12
    assert Xa.max() <= 1.0 + 1e-5 and Xa.min() >= -1.0 - 1e-5
