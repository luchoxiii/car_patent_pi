# Car Patent Pi — Edge Vision System for Raspberry Pi 4 (1 GB RAM)

[Español](README.md) | **English** | [Français](README.fr.md) | [Português](README.pt.md)

Lightweight edge computer-vision system for Dahua DVR/NVR cameras designed to run within a strict **1 GB RAM** budget on a Raspberry Pi 4.

It focuses on:
- low-resolution RTSP sub-stream capture with motion gating,
- single-threaded ONNX object detection (`person`, `dog`, `cat`, `car`, `motorcycle`, `bicycle`, etc.),
- encrypted event persistence and local web/API search by object class, camera, date range, and confidence.

---

## Screenshots

### Main Dashboard & Event Search
![Car Patent Pi Full Dashboard](docs/screenshots/dashboard_full.png)

### Live Camera Cards & System Health
![Live Camera Cards](docs/screenshots/dashboard_cameras.png)

### Detection Evidence Snapshot (RTSP Sub-Stream + ONNX INT8)
![Detection Evidence](docs/screenshots/evidence_detection.png)

---

## 1. Objective

Build a resource-efficient object detection pipeline for Dahua IP/DVR cameras that:
- processes RTSP sub-streams without overloading CPU or RAM,
- detects and indexes relevant object classes (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, or any labels configured in `labels.txt`),
- stores only relevant event metadata and evidence to minimize memory and SD-card wear on a 1 GB RAM device.

## 2. Design Principles

1. **Never decode full-resolution video** when a low-resolution sub-stream is sufficient.
2. **One inference process in memory at a time** (single-threaded worker).
3. **Fixed, audited RAM budget** per component.
4. **Event-driven vision** rather than continuous 24/7 recording.
5. **Decoupled pipeline**: capture, motion gate, persistent queue, inference worker, and UI run as independent processes.

## 3. Current Implementation Status

| Capability | Status | Notes |
| --- | --- | --- |
| RTSP sub-stream capture (`ffmpeg`) | Implemented | `app/capture/rtsp_capture.py` |
| Motion gate & periodic enqueue | Implemented | `app/gate/frame_gate.py` |
| Persistent SQLite work queue | Implemented | `app/db/db_queue.py` |
| Single-threaded ONNX object detector | Implemented | `app/worker/worker.py`, `app/worker/detector.py` |
| Encrypted event DB (SQLCipher + AES-256-GCM metadata) | Implemented | `app/db/db_events.py`, `app/crypto/crypto_layer.py` |
| Local web search UI & JSON API (Flask) | Implemented | `app/ui/app.py`, `app/ui/static/index.html` |
| Daily summary report & SMTP/Telegram notifications | Implemented | `app/scheduler/daily_report.py` (SQLCipher-compatible, optional SMTP & Telegram) |
| Disk, memory, queue & camera health check | Implemented | `app/monitoring/health_check.py`, `GET /health` |
| Live camera preview & manual snapshot button | Implemented | `GET /cameras`, `GET /cameras/<id>/latest.jpg`, `POST /cameras/<id>/snapshot` |
| Automated unit & integration test suite | Implemented | `tests/` (`python -m unittest discover -s tests -v`) |
| License plate OCR & face detection | Optional / Future | Recommended models listed in Section 6 |

## 4. System Architecture

### 4.1 High-Level Pipeline

```mermaid
flowchart LR
    subgraph DVR["Dahua DVR/NVR (IP Cameras)"]
        C1[Camera 1]
        C2[Camera 2]
    end

    subgraph RPI["Raspberry Pi 4 - 1 GB RAM"]
        direction TB
        RTSP["RTSP Capture\n(ffmpeg -> JPEG frames)"]
        GATE["Frame Gate\n(motion detection + periodic fallback)"]
        QUEUE[("Work Queue\n(SQLite on disk)")]
        WORKER["Inference Worker\n(single-threaded)"]
        MODEL["Object Detector\n(Quantized ONNX)"]
        ENC["Crypto Layer\n(SQLCipher + AES-256-GCM)"]
        DB1[("Events DB\n(events.db)")]
        SCHED["Daily Scheduler\n(systemd timer)"]
        REPORT["Daily Report\n(stdout JSON)"]
        UI["Minimal Web UI & API\n(Flask)"]
    end

    subgraph OUT["Planned Notifications"]
        MAIL["SMTP Email (Planned)"]
        TG["Telegram Bot (Planned)"]
    end

    C1 --> RTSP
    C2 --> RTSP
    RTSP --> GATE
    GATE --> QUEUE
    QUEUE --> WORKER
    WORKER --> MODEL
    MODEL --> ENC
    ENC --> DB1
    UI --> DB1
    SCHED --> REPORT
    DB1 --> REPORT
    REPORT -.-> MAIL
    REPORT -.-> TG
```

### 4.2 Why This Topology

- Prevents loading multiple copies of the ONNX model in RAM simultaneously.
- Uses embedded SQLite instead of Redis or PostgreSQL to minimize resident memory.
- Uses native `systemd` services instead of Docker to avoid container runtime overhead on 1 GB RAM.
- Keeps a disk-backed queue so pending frames survive service restarts.

## 5. Memory Budget

| Component | Estimated RAM |
| --- | --- |
| Kernel + OS | ~120 MB |
| `ffmpeg` (x2 cameras) | ~80 MB |
| Frame Gate | ~50 MB |
| Inference Worker (ONNX) | ~250–400 MB peak |
| SQLite + Encryption | ~20 MB |
| Logs & Monitoring | ~10 MB |
| Safety Margin | ~150–200 MB |

## 6. Recommended Models

- **General Object Detector**: YOLO-nano or NanoDet-Plus (quantized INT8 ONNX, input `640x640`).
- **Animal / Person Classification**: Built into the general object detector via `labels.txt`.
- **Face Detection (Optional / Planned)**: BlazeFace or lightweight ULFG.
- **License Plate OCR (Optional / Planned)**: Lightweight CRNN or PaddleOCR-mobile (triggered only on vehicle detections).

## 7. Project Structure

The codebase is designed to be deployed at `/opt/vision_edge/` (default paths in the code and `systemd` units point there):

```text
car_patent_pi/                  # Deployed to /opt/vision_edge/
├── app/
│   ├── capture/
│   │   └── rtsp_capture.py     # ffmpeg RTSP sub-stream capture loop
│   ├── crypto/
│   │   └── crypto_layer.py     # AES-256-GCM encrypt/decrypt helpers
│   ├── db/
│   │   ├── db_events.py        # Events DB (SQLCipher + AES-GCM metadata)
│   │   ├── db_queue.py         # Persistent SQLite frame queue
│   │   ├── events_schema.sql
│   │   └── queue_schema.sql
│   ├── gate/
│   │   └── frame_gate.py       # Motion gate & stale-frame cleanup
│   ├── monitoring/
│   │   └── health_check.py     # Disk usage health check
│   ├── scheduler/
│   │   └── daily_report.py     # Daily event count summary
│   ├── ui/
│   │   ├── app.py              # Flask server & REST API
│   │   └── static/
│   │       ├── index.html
│   │       └── style.css
│   └── worker/
│       ├── detector.py         # ONNX Runtime inference + NMS
│       └── worker.py           # Single-threaded queue consumer
├── systemd/
│   ├── vision-capture@.service
│   ├── vision-gate.service
│   ├── vision-worker.service
│   ├── vision-report.service
│   └── vision-report.timer
├── requirements.txt
├── LICENSE
└── README.md
```

Runtime directories to create during deployment:
- `/opt/vision_edge/models/` — ONNX model (`detector.onnx`) and class labels (`labels.txt`)
- `/opt/vision_edge/data/` — SQLite databases (`queue.db`, `events.db`)
- `/opt/vision_edge/logs/` — Application logs
- `/opt/vision_edge/keys/` — Key storage (if managing keys via files)

## 8. Web UI and REST API

The Flask server (`app/ui/app.py`) listens on `0.0.0.0:8080` by default (`UI_HOST` / `UI_PORT`) and exposes:

- `GET /` — Minimal web interface to filter events by camera, object class, and minimum confidence, plus a detection count summary.
- `GET /health` — Returns `{"status": "ok"}`.
- `GET /summary` — Returns total event counts grouped by `object_class`.
- `GET /events` — Queries events with optional query parameters: `object_class`, `camera_id`, `start_ts`, `end_ts`, `min_confidence` (returns up to 100 most recent results).
- `GET /search` — Alias query endpoint supporting `object_class`, `camera_id`, and `min_confidence`.

## 9. Prerequisites

- **Hardware**: Raspberry Pi 4 (1 GB RAM or higher) running Raspberry Pi OS (64-bit recommended).
- **System packages**:
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip ffmpeg libsqlcipher-dev sqlcipher
  ```
- **Model files**: Place an ONNX object detection model at `/opt/vision_edge/models/detector.onnx` and its newline-separated class names at `/opt/vision_edge/models/labels.txt` (or override via environment variables).

## 10. Configuration (Environment Variables)

Create a `.env` file in the project root (`/opt/vision_edge/.env`). Below is a complete reference of supported environment variables:

```env
# Camera / RTSP Capture
CAMERA_ID=camera_1
RTSP_URL=rtsp://user:password@192.168.1.100:554/cam/realmonitor?channel=1&subtype=1
# Optional per-camera fallbacks when RTSP_URL is not set:
# DVR_CAM1_RTSP=rtsp://...
# DVR_CAM2_RTSP=rtsp://...
FRAME_OUTPUT_BASE=/tmp/vision_edge/frames
FRAME_WIDTH=640
FRAME_HEIGHT=360
FRAME_FPS=2
JPEG_QUALITY=8
RTSP_TRANSPORT=tcp
CAPTURE_RESTART_DELAY=5

# Frame Gate
GATE_MOTION_THRESHOLD=12.0
GATE_MAX_FRAME_AGE_SECONDS=45
GATE_FORCE_ENQUEUE_SECONDS=30
GATE_POLL_INTERVAL_SECONDS=0.5

# Inference Worker
MODEL_ONNX_PATH=/opt/vision_edge/models/detector.onnx
LABELS_PATH=/opt/vision_edge/models/labels.txt
WORKER_QUEUE_WAIT_SECONDS=1.0
DETECTION_CONFIDENCE_THRESHOLD=0.4

# Security / Encryption
CRYPTO_KEY=replace-with-a-strong-secret-key

# Web UI
UI_HOST=0.0.0.0
UI_PORT=8080
```

> **Tip (`tmpfs`):** On Raspberry Pi OS, `/tmp` may be on the SD card unless configured as `tmpfs`. To keep temporary JPEG frames in RAM and reduce SD wear, mount `/tmp` as `tmpfs` or set `FRAME_OUTPUT_BASE=/dev/shm/vision_edge/frames`.

## 11. Quick Start (Manual / Development)

1. Clone or copy the repository to `/opt/vision_edge` and create a virtual environment:
   ```bash
   cd /opt/vision_edge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Create the runtime directories:
   ```bash
   mkdir -p /opt/vision_edge/data /opt/vision_edge/logs /opt/vision_edge/models /opt/vision_edge/keys
   ```
3. Place `detector.onnx` and `labels.txt` inside `/opt/vision_edge/models/`.
4. Create `/opt/vision_edge/.env` using the template in Section 10.
5. Start each component (in separate terminals or via `tmux`/background processes):
   ```bash
   # 1. RTSP capture
   python3 app/capture/rtsp_capture.py

   # 2. Frame Gate (motion filter & queue feeder)
   python3 app/gate/frame_gate.py

   # 3. Inference Worker
   python3 app/worker/worker.py

   # 4. Web UI & API (available at http://<raspberry-ip>:8080)
   python3 app/ui/app.py
   ```

## 12. Production Deployment with systemd

The `systemd/` directory provides all production unit files (configured to use `/opt/vision_edge/.venv/bin/python3`, `/opt/vision_edge/.env`, and per-camera `CAMERA_ID=camera_%i`):
- `vision-capture@.service` — Per-camera RTSP sub-stream capture service (`MemoryMax=120M`).
- `vision-gate.service` — Frame Gate motion filter service (`MemoryMax=120M`).
- `vision-worker.service` — Single-threaded ONNX inference worker (`MemoryMax=400M`).
- `vision-ui.service` — Web UI & REST API service (`MemoryMax=120M`).
- `vision-report.service` & `vision-report.timer` — Runs the daily report every night at `23:59:00` (`MemoryMax=100M`).

Install and enable the services:
```bash
sudo cp systemd/*.service /etc/systemd/system/
sudo cp systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vision-capture@1.service
sudo systemctl enable --now vision-capture@2.service
sudo systemctl enable --now vision-gate.service
sudo systemctl enable --now vision-worker.service
sudo systemctl enable --now vision-ui.service
sudo systemctl enable --now vision-report.timer
```

## 13. Testing, Security & Privacy

- **Run the test suite**:
  ```bash
  python3 -m unittest discover -s tests -v
  ```
- **Encryption**: When `CRYPTO_KEY` is set, event `metadata` is encrypted with **AES-256-GCM** (`app/crypto/crypto_layer.py`), and `events.db` is encrypted with **SQLCipher** if `pysqlcipher3` is installed.
- **Credential masking**: RTSP passwords are masked before logging in `app/capture/rtsp_capture.py`.
- **Network exposure**: Restrict the Flask UI (`UI_PORT`) to your LAN or access it over a VPN/reverse proxy with authentication.
- **Path-traversal protection**: Camera IDs and `/evidence/<filename>` downloads are strictly validated against directory traversal.

## 14. License

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for details.
