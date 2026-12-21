<h1 align="center">PURRCEPTION</h1>
<p align="center">
  <strong>ESP32-Based Edge-AI IMU and Sound Bio-Logging for Leopard Cat (<em>Prionailurus javanensis</em>) Release-Readiness</strong>
</p>

<p align="center">
  <a href="https://nsqpurrception.streamlit.app">
    <img src="https://static.streamlit.io/badges/streamlit_badge_black_white.svg" alt="Open Live Dashboard">
  </a>
  <a href="https://github.com/lemuelmora0-coder/purrception/actions/workflows/build-apk.yml">
    <img src="https://github.com/lemuelmora0-coder/purrception/actions/workflows/build-apk.yml/badge.svg" alt="Build Purrception Android APK">
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Collar-XIAO%20nRF52840%20Sense%20%C2%B7%20Zephyr-172B45" alt="XIAO nRF52840 Sense">
  <img src="https://img.shields.io/badge/Station-XIAO%20ESP32--S3%20%C2%B7%20ESP--IDF-254B70" alt="XIAO ESP32-S3">
  <img src="https://img.shields.io/badge/Edge--AI-TensorFlow%20Lite%20Micro%20(int8)-E9B947" alt="TFLM">
  <img src="https://img.shields.io/badge/Mobile-Android%20Kotlin%20APK%20%2B%20BLE-172B45" alt="Android APK">
  <img src="https://img.shields.io/badge/Cloud-Firebase%20RTDB%20%C2%B7%20Streamlit-254B70" alt="Firebase and Streamlit">
</p>

---

## Overview

**Purrception** is an observer-free, non-invasive Edge-AI bio-logging platform developed for the **National Science Quest (NSQ) 2027 — Robotics and Intelligent Machines Category** by **Columban College, Inc.**

Wild felines — including the threatened **Philippine Leopard Cat (*Prionailurus javanensis*)** — instinctively mask signs of illness, pain, and captivity-induced stress, while direct human observation alters natural behavior. Purrception runs quantized kinematic (6-axis IMU) and acoustic (PDM microphone) neural networks directly on a lightweight wearable collar, relaying compact 8-byte behavioral telemetry through an ESP32-S3 gateway to a real-time web dashboard and companion Android app. Current hardware, model, and behavioral validation is conducted ethically using **domestic cats (*Felis catus*)** as behavioral proxies.

- **Live Web Dashboard:** [nsqpurrception.streamlit.app](https://nsqpurrception.streamlit.app/)
- **Android Companion App (`Purrception.apk`):** Download the latest build from [GitHub Actions → Build Purrception Android APK](https://github.com/lemuelmora0-coder/purrception/actions/workflows/build-apk.yml)

---

## System Architecture

```text
  Feline Subject (Domestic Proxy for Prionailurus javanensis)
       │
       ▼
  Wearable Collar   Seeed XIAO nRF52840 Sense · Zephyr RTOS · 100 mAh LiPo
                    LSM6DS3TR-C 6-axis IMU + PDM Mic · int8 TFLM Cascade
                    3-window smoother · Activity Gate · USB Charging auto-pause
       │  BLE (8-byte telemetry / BLE 2M clip stream / BLE OTA)
       ▼
  Base Station      Seeed XIAO ESP32-S3 · ESP-IDF · USB-powered Gateway
                    Relays telemetry & episodes · Open-Meteo ambient weather
                    Wireless BLE Wi-Fi provisioning (Purrception-Station)
       │  Wi-Fi / HTTPS
       ▼
  Firebase RTDB     Real-time telemetry, episode history & per-device tokens
       │
       ├──► Web Dashboard   Streamlit (Light/Dark themes, RRI, Analytics, PDF/CSV Reports)
       └──► Android App     Native Kotlin APK (Live Monitor + Wireless BLE Station Setup)
```

---

## Key Features

- **Confidence-Gated Edge-AI Cascade:** Runs an int8 quantized IMU model continuously when active and triggers the audio confirmation model only when IMU confidence is uncertain — preserving battery and privacy (raw audio is never stored or streamed during production monitoring).
- **3-Window Majority-Vote Smoother & Millisecond Latency Logging:** Eliminates single-window classification jitter on-device and instruments real `imu` / `aud` inference times.
- **Automatic USB Charging Detection (`0xFD`) & 100 mA Fast-Charge:** Detects USB `VBUS` on the nRF52840 to pause behavioral logging during charging (preventing false `Resting` episodes without interrupting other collars on the same base station).
- **Leopard Cat Release-Readiness Index (RRI, 0–100):** Observational proof-of-concept composite score combining:
  - **35% Crepuscular Alignment** — Dawn (05:00–08:00) and dusk (17:00–20:00) active-minute concentration.
  - **30% Behavioral Diversity** — Normalized Shannon entropy across detected behaviors.
  - **35% Routine Stability** — Rolling z-score consistency against the subject's individual baseline.
- **Native Android App (`Purrception.apk`) with Wireless BLE Provisioning:** View live monitoring on Android and reconfigure the ESP32-S3 station's 2.4 GHz Wi-Fi wirelessly over Bluetooth LE (no USB cable required).
- **Zero-Cost Local Training Pipeline (`local_backend.py`):** Clip-level stratified splitting, balanced class weights, 3D IMU & audio augmentation, EarlyStopping, and automatic LAN IP syncing (`config/backendUrl`) so models can be trained on any teammate's laptop and pushed over BLE OTA.

---

## Repository Structure

```text
purrception/
├── firmware/
│   ├── collar/          XIAO nRF52840 Sense firmware (Zephyr / TFLM / BLE / OTA)
│   ├── station/         XIAO ESP32-S3 gateway firmware (ESP-IDF / NimBLE / BLE Provisioning)
│   ├── common/          Shared BLE wire & OTA protocol headers
│   └── test/            C unit tests for activity gate, audio codec & classifier smoother
├── app/
│   ├── dashboard/       Streamlit web dashboard + Firebase static front-end (account / dev)
│   └── firebase/        RTDB security rules, training pipeline & local_backend.py
├── mobile/
│   └── android/         Native Kotlin Android app (Purrception.apk + Station BLE setup)
├── hardware/            3D-printable PETG shells, TPU skin & assembly photos
└── .github/workflows/   Automated tests & Android APK cloud builds
```

---

## Running Local Training (`local_backend.py`) on Any Laptop

Live monitoring works 24/7 on [nsqpurrception.streamlit.app](https://nsqpurrception.streamlit.app/) with no local setup. To record new labeled clips and retrain models locally:

```powershell
# 1. Install Python 3.11, then install dependencies:
pip install tensorflow scikit-learn numpy requests

# 2. Start the local clip & training server (on the same 2.4 GHz Wi-Fi as the station):
python app\firebase\local_backend.py
```

Open `+ Record & Train` on the dashboard from that laptop — it automatically syncs your laptop's LAN IP to the ESP32-S3 station via Firebase.

---

## Research Proponents

**Columban College, Inc. — Basic Education Department (Asinan, Olongapo City)**
*Official Entry · National Science Quest 2027 · Robotics and Intelligent Machines*

- **Lemuel Mora**
- **Jumarc Aeron Raguine**
- **Alliyah Reighne Garcia**
