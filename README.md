# Car Patent Pi — Sistema de Visión Artificial Edge para Raspberry Pi 4 (1 GB RAM)

**Español** | [English](README.en.md) | [Français](README.fr.md) | [Português](README.pt.md)

Sistema liviano de visión artificial edge para DVR/NVR Dahua diseñado para operar dentro de un presupuesto estricto de **1 GB de RAM** en una Raspberry Pi 4.

Se enfoca en:
- captura RTSP en sub-stream de baja resolución con filtrado por movimiento,
- detección de objetos con ONNX en un único hilo (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, etc.),
- persistencia cifrada de eventos y búsqueda local mediante interfaz web y API por clase, cámara, rango de fechas y confianza.

---

## Capturas de pantalla

### Panel principal y búsqueda de eventos
![Panel completo de Car Patent Pi](docs/screenshots/dashboard_full.png)

### Vista de cámaras en vivo y estado del sistema
![Vista de cámaras y estado](docs/screenshots/dashboard_cameras.png)

### Evidencia de detección (sub-stream RTSP + ONNX INT8)
![Evidencia de detección](docs/screenshots/evidence_detection.png)

---

## 1. Objetivo

Construir un pipeline eficiente de detección de objetos para cámaras IP/DVR Dahua que permita:
- procesar sub-streams RTSP sin saturar CPU ni memoria RAM,
- detectar e indexar clases de interés (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, o cualquier etiqueta definida en `labels.txt`),
- almacenar solo los metadatos y la evidencia necesaria para minimizar el uso de RAM y el desgaste de la tarjeta SD en un dispositivo de 1 GB de RAM.

## 2. Principios de diseño

1. **Nunca decodificar video a resolución completa** si un sub-stream reducido es suficiente.
2. **Un solo proceso de inferencia pesado en memoria a la vez** (worker single-threaded).
3. **Presupuesto de RAM fijo y auditado** por componente.
4. **Visión orientada a eventos** en lugar de grabación continua 24/7.
5. **Pipeline desacoplado**: captura, filtrado de movimiento, cola persistente, worker de inferencia e interfaz web corren como procesos independientes.

## 3. Estado actual de implementación

| Funcionalidad | Estado | Notas |
| --- | --- | --- |
| Captura RTSP en sub-stream (`ffmpeg`) | Implementado | `app/capture/rtsp_capture.py` |
| Frame Gate (detección de movimiento y encolado periódico) | Implementado | `app/gate/frame_gate.py` |
| Cola de trabajo persistente en SQLite | Implementado | `app/db/db_queue.py` |
| Detector de objetos ONNX single-threaded | Implementado | `app/worker/worker.py`, `app/worker/detector.py` |
| Base de datos de eventos cifrada (SQLCipher + AES-256-GCM) | Implementado | `app/db/db_events.py`, `app/crypto/crypto_layer.py` |
| Interfaz web local de búsqueda y API JSON (Flask) | Implementado | `app/ui/app.py`, `app/ui/static/index.html` |
| Informe diario y notificaciones SMTP/Telegram | Implementado | `app/scheduler/daily_report.py` (compatible con SQLCipher, SMTP y Telegram opcionales) |
| Chequeo de salud (disco, memoria, cola y cámaras) | Implementado | `app/monitoring/health_check.py`, `GET /health` |
| Visor de cámaras en vivo y botón de snapshot manual | Implementado | `GET /cameras`, `GET /cameras/<id>/latest.jpg`, `POST /cameras/<id>/snapshot` |
| Suite de pruebas unitarias e integración | Implementado | `tests/` (`python -m unittest discover -s tests -v`) |
| OCR de patentes y detección de rostros | Opcional / Futuro | Modelos recomendados en la Sección 6 |

## 4. Arquitectura del sistema

### 4.1 Flujo de alto nivel

```mermaid
flowchart LR
    subgraph DVR["DVR/NVR Dahua (Cámaras IP)"]
        C1[Cámara 1]
        C2[Cámara 2]
    end

    subgraph RPI["Raspberry Pi 4 - 1 GB RAM"]
        direction TB
        RTSP["Capturador RTSP\n(ffmpeg -> frames JPEG)"]
        GATE["Frame Gate\n(detección de movimiento + respaldo periódico)"]
        QUEUE[("Cola de trabajo\n(SQLite en disco)")]
        WORKER["Worker de inferencia\n(single-threaded)"]
        MODEL["Detector de objetos\n(ONNX cuantizado)"]
        ENC["Capa de cifrado\n(SQLCipher + AES-256-GCM)"]
        DB1[("DB Eventos\n(events.db)")]
        SCHED["Scheduler diario\n(systemd timer)"]
        REPORT["Informe diario\n(JSON en stdout)"]
        UI["Interfaz web mínima y API\n(Flask)"]
    end

    subgraph OUT["Notificaciones planificadas"]
        MAIL["Email SMTP (Planificado)"]
        TG["Bot Telegram (Planificado)"]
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

### 4.2 Por qué esta topología

- Evita cargar múltiples copias del modelo ONNX en RAM de forma simultánea.
- Usa SQLite embebido en lugar de Redis o PostgreSQL para minimizar procesos residentes.
- Prefiere servicios nativos de `systemd` sobre Docker para evitar consumo extra en 1 GB de RAM.
- Mantiene una cola persistente en disco para no perder frames pendientes ante reinicios.

## 5. Presupuesto de memoria

| Componente | RAM estimada |
| --- | --- |
| Kernel + OS | ~120 MB |
| `ffmpeg` (x2 cámaras) | ~80 MB |
| Frame Gate | ~50 MB |
| Worker de inferencia (ONNX) | ~250–400 MB pico |
| SQLite + cifrado | ~20 MB |
| Logs y monitoreo | ~10 MB |
| Margen de seguridad | ~150–200 MB |

## 6. Modelos recomendados

- **Detector de objetos general**: YOLO-nano o NanoDet-Plus (ONNX cuantizado INT8, entrada `640x640`).
- **Clasificación de animales/personas**: Integrada en el detector general mediante `labels.txt`.
- **Detector de rostros (Opcional / Planificado)**: BlazeFace o ULFG ligero.
- **OCR de patentes (Opcional / Planificado)**: CRNN pequeño o PaddleOCR-mobile (solo para detecciones de vehículos).

## 7. Estructura del proyecto

El código está pensado para desplegarse en `/opt/vision_edge/` (las rutas por defecto del código y de las unidades `systemd` apuntan a ese directorio):

```text
car_patent_pi/                  # Desplegado en /opt/vision_edge/
├── app/
│   ├── capture/
│   │   └── rtsp_capture.py     # Bucle de captura RTSP con ffmpeg
│   ├── crypto/
│   │   └── crypto_layer.py     # Funciones de cifrado/descifrado AES-256-GCM
│   ├── db/
│   │   ├── db_events.py        # DB de eventos (SQLCipher + metadatos AES-GCM)
│   │   ├── db_queue.py         # Cola persistente de frames en SQLite
│   │   ├── events_schema.sql
│   │   └── queue_schema.sql
│   ├── gate/
│   │   └── frame_gate.py       # Filtro de movimiento y limpieza de frames antiguos
│   ├── monitoring/
│   │   └── health_check.py     # Chequeo de espacio en disco
│   ├── scheduler/
│   │   └── daily_report.py     # Resumen diario de conteos de eventos
│   ├── ui/
│   │   ├── app.py              # Servidor Flask y API REST
│   │   └── static/
│   │       ├── index.html
│   │       └── style.css
│   └── worker/
│       ├── detector.py         # Inferencia con ONNX Runtime + NMS
│       └── worker.py           # Consumidor single-threaded de la cola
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

Directorios de ejecución a crear durante el despliegue:
- `/opt/vision_edge/models/` — Modelo ONNX (`detector.onnx`) y etiquetas (`labels.txt`)
- `/opt/vision_edge/data/` — Bases de datos SQLite (`queue.db`, `events.db`)
- `/opt/vision_edge/logs/` — Registros de aplicación
- `/opt/vision_edge/keys/` — Almacenamiento de claves (si se gestionan en archivos)

## 8. Interfaz web y API REST

El servidor Flask (`app/ui/app.py`) escucha en `0.0.0.0:8080` por defecto (`UI_HOST` / `UI_PORT`) y expone:

- `GET /` — Interfaz web mínima para filtrar eventos por cámara, clase de objeto y confianza mínima, junto con un resumen de conteos.
- `GET /health` — Devuelve `{"status": "ok"}`.
- `GET /summary` — Devuelve el total de eventos agrupados por `object_class`.
- `GET /events` — Consulta eventos con parámetros opcionales: `object_class`, `camera_id`, `start_ts`, `end_ts`, `min_confidence` (devuelve hasta los 100 resultados más recientes).
- `GET /search` — Endpoint de consulta compatible con `object_class`, `camera_id` y `min_confidence`.

## 9. Prerrequisitos

- **Hardware**: Raspberry Pi 4 (1 GB de RAM o superior) con Raspberry Pi OS (se recomienda 64 bits).
- **Paquetes del sistema**:
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip ffmpeg libsqlcipher-dev sqlcipher
  ```
- **Archivos del modelo**: Colocar un modelo ONNX de detección de objetos en `/opt/vision_edge/models/detector.onnx` y sus clases (una por línea) en `/opt/vision_edge/models/labels.txt` (o configurar otras rutas por variables de entorno).

## 10. Configuración (Variables de entorno)

Crea un archivo `.env` en la raíz del proyecto (`/opt/vision_edge/.env`). A continuación se detallan todas las variables soportadas:

```env
# Captura de cámara / RTSP
CAMERA_ID=camera_1
RTSP_URL=rtsp://usuario:password@192.168.1.100:554/cam/realmonitor?channel=1&subtype=1
# Alternativas opcionales por cámara si no se define RTSP_URL:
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

# Worker de inferencia
MODEL_ONNX_PATH=/opt/vision_edge/models/detector.onnx
LABELS_PATH=/opt/vision_edge/models/labels.txt
WORKER_QUEUE_WAIT_SECONDS=1.0
DETECTION_CONFIDENCE_THRESHOLD=0.4

# Seguridad / Cifrado
CRYPTO_KEY=reemplazar-por-una-clave-secreta-segura

# Interfaz web
UI_HOST=0.0.0.0
UI_PORT=8080
```

> **Consejo (`tmpfs`):** En Raspberry Pi OS, `/tmp` puede residir en la tarjeta SD salvo que se monte como `tmpfs`. Para mantener los frames JPEG temporales en RAM y reducir el desgaste de la SD, monta `/tmp` como `tmpfs` o define `FRAME_OUTPUT_BASE=/dev/shm/vision_edge/frames`.

## 11. Despliegue rápido (Manual / Desarrollo)

1. Clonar o copiar el repositorio en `/opt/vision_edge` y crear el entorno virtual:
   ```bash
   cd /opt/vision_edge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Crear los directorios de datos:
   ```bash
   mkdir -p /opt/vision_edge/data /opt/vision_edge/logs /opt/vision_edge/models /opt/vision_edge/keys
   ```
3. Colocar `detector.onnx` y `labels.txt` dentro de `/opt/vision_edge/models/`.
4. Crear `/opt/vision_edge/.env` usando la plantilla de la Sección 10.
5. Iniciar cada componente (en terminales separadas o mediante `tmux`/procesos en segundo plano):
   ```bash
   # 1. Captura RTSP
   python3 app/capture/rtsp_capture.py

   # 2. Frame Gate (filtro de movimiento y alimentación de cola)
   python3 app/gate/frame_gate.py

   # 3. Worker de inferencia
   python3 app/worker/worker.py

   # 4. Interfaz web y API (disponible en http://<ip-raspberry>:8080)
   python3 app/ui/app.py
   ```

## 12. Despliegue en producción con systemd

El directorio `systemd/` incluye todas las unidades de producción (configuradas para usar `/opt/vision_edge/.venv/bin/python3`, `/opt/vision_edge/.env` y `CAMERA_ID=camera_%i` por instancia):
- `vision-capture@.service` — Servicio de captura RTSP por cámara (`MemoryMax=120M`).
- `vision-gate.service` — Servicio Frame Gate de filtrado por movimiento (`MemoryMax=120M`).
- `vision-worker.service` — Worker de inferencia ONNX single-threaded (`MemoryMax=400M`).
- `vision-ui.service` — Servicio de interfaz web y API REST (`MemoryMax=120M`).
- `vision-report.service` y `vision-report.timer` — Ejecuta el informe diario cada noche a las `23:59:00` (`MemoryMax=100M`).

Instalar y habilitar los servicios:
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

## 13. Pruebas, seguridad y privacidad

- **Ejecutar la suite de tests**:
  ```bash
  python3 -m unittest discover -s tests -v
  ```
- **Cifrado**: Cuando `CRYPTO_KEY` está configurada, el campo `metadata` de cada evento se cifra con **AES-256-GCM** (`app/crypto/crypto_layer.py`), y `events.db` se cifra con **SQLCipher** si `pysqlcipher3` está instalado.
- **Enmascaramiento de credenciales**: Las contraseñas en URLs RTSP se ocultan antes de imprimir logs en `app/capture/rtsp_capture.py`.
- **Exposición de red**: Restringe el acceso a la interfaz Flask (`UI_PORT`) a tu red local o accede mediante VPN o proxy inverso con autenticación.
- **Protección contra path traversal**: Tanto los `camera_id` como las descargas en `/evidence/<filename>` están validados contra recorrido de directorios.

## 14. Licencia

Este proyecto está bajo la **Licencia MIT**. Consulta [LICENSE](LICENSE) para más detalles.
