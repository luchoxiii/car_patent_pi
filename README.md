# Car Pantent para Raspberry Pi 4 - 1GB RAM

Sistema de visión artificial edge para DVR Dahua con dos funcionalidades clave:
- visualización de cámaras en vivo y snapshots de evidencia,
- búsqueda de objetos por clase (perro, gato, persona, vehículo, etc.) en los eventos registrados.

## 0. Objetivo

Construir un sistema completo para detección de objetos en video de cámaras Dahua, que permita:
- ver las cámaras desde la Raspberry Pi o una interfaz local mínima,
- buscar eventos por clases de detección (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, etc.),
- registrar y guardar solo lo necesario para minimizar RAM y almacenamiento en un dispositivo con 1 GB de RAM.

## 1. Principios de diseño

1. Nunca decodificar video a resolución completa si no es necesario.
2. Un solo proceso de inferencia pesado en memoria a la vez.
3. Presupuesto de RAM fijo y auditado por componente.
4. Priorizar la visión por eventos, no la grabación continua.
5. Separar la captura, el filtrado, la cola y la inferencia.

## 2. Arquitectura general

### 2.1 Visión de alto nivel

```mermaid
flowchart LR
    subgraph DVR["DVR/NVR Dahua (2 cámaras IP)"]
        C1[Cámara 1]
        C2[Cámara 2]
    end

    subgraph RPI["Raspberry Pi 4 - 1GB RAM"]
        direction TB
        RTSP["Capturador RTSP\n(ffmpeg -> frames JPEG a tmpfs)"]
        SAMPLER["Sampler / Frame Gate\n(motion gate + FPS limiter)"]
        QUEUE["Cola de trabajo\n(SQLite-based, disco)"]
        WORKER["Worker de inferencia\n(single-threaded)"]
        MODEL["Detector objetos\n(ONNX cuantizado)"]
        SEARCH["Módulo de búsqueda\n(clases, condiciones)"]
        ENC["Capa de cifrado\n(AES-256-GCM)"]
        DB1[("DB Eventos\ncifrada")]
        SCHED["Scheduler diario\n(systemd timer)"]
        REPORT["Generador de informe"]
        UI["Interfaz mínima\nweb/local"]
    end

    subgraph OUT["Salidas"]
        MAIL["Email SMTP"]
        TG["Bot Telegram"]
    end

    C1 --> RTSP
    C2 --> RTSP
    RTSP --> SAMPLER
    SAMPLER --> QUEUE
    QUEUE --> WORKER
    WORKER --> MODEL
    MODEL --> SEARCH
    SEARCH --> ENC
    ENC --> DB1
    UI --> DB1
    SCHED --> REPORT
    DB1 --> REPORT
    REPORT --> MAIL
    REPORT --> TG
```

### 2.2 Por qué esta topología

- Evita dos instancias del mismo modelo de detección en RAM.
- Usa SQLite en disco en vez de Redis o Postgres para minimizar procesos residentes.
- Prefiere systemd nativo sobre Docker en Raspberry Pi 1GB.
- Mantiene la cola persistente para poder reiniciar sin perder eventos.

## 3. Funcionalidades principales

### 3.1 Visualización de cámaras

- Captura sub-stream RTSP de las cámaras Dahua en baja resolución.
- Genera snapshots periódicos y eventos de interés.
- Entrega un visor mínimo local (HTML + JavaScript liviano o CLI) con las cámaras disponibles.
- El visor muestra:
  - estado del stream,
  - última detección relevante,
  - botón de snapshot manual,
  - información de la cámara.

### 3.2 Búsqueda por objetos

- El sistema detecta clases de interés: `persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, y más.
- Los eventos se indexan en la base de datos cifrada con metadatos útiles.
- La interfaz permite buscar por:
  - clase de objeto,
  - cámara,
  - fecha/hora,
  - confianza mínima,
  - tipo de evento.
- La búsqueda devuelve eventos que luego pueden revisarse con evidencia visual mínima.

## 4. Flujo de procesamiento

1. Captura RTSP con ffmpeg en sub-stream reducido.
2. Frame Gate con detección de movimiento y FPS limit.
3. Cola SQLite persistente en disco.
4. Worker de inferencia único y single-threaded.
5. Detección de objetos y clasificación de clases.
6. Opcional: OCR de placa solo para vehículos.
7. Persistencia cifrada de eventos.
8. Interfaz de consulta / búsqueda.

## 5. Presupuesto de memoria

- Kernel + OS: ~120 MB
- ffmpeg x2: ~80 MB
- Frame Gate: ~50 MB
- Worker de inferencia: ~250-400 MB pico
- SQLite + cifrado: ~20 MB
- Logs y monitoreo: ~10 MB
- Margen de seguridad: ~150-200 MB

## 6. Modelos recomendados

- Detector de objetos general: YOLO-nano o NanoDet-Plus INT8.
- Detector de rostro: BlazeFace o ULFG ligero.
- Clasificación de animales/personas: integrado en el detector general.
- OCR placa: CRNN pequeño o PaddleOCR-mobile (opcional).

## 7. Estructura de directorios sugerida

```
/opt/vision_edge/
├── app/
│   ├── capture/
│   ├── gate/
│   ├── worker/
│   ├── db/
│   ├── ui/
│   ├── crypto/
│   ├── scheduler/
│   └── monitoring/
├── models/
├── data/
├── logs/
├── keys/
├── systemd/
├── requirements.txt
└── README.md
```

## 8. Búsqueda y UI

- La interfaz de usuario se basa en un servidor HTTP liviano o una página estática que consume JSON.
- Permite buscar por clases detectadas, cámara, ventana temporal y confianza.
- Muestra resultados con la evidencia mínima disponible.
- Incluye un cuadro de búsqueda por texto y filtros:
  - `persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, etc.
  - `cámara`, `fecha`, `nivel de confianza`.
- Admite comandos simples para "buscar perro" o "buscar personas".

## 9. Seguridad y privacidad

- Cifrado AES-256-GCM para datos sensibles.
- SQLite embebida, sin servidor adicional.
- Interfaz local protegida, idealmente solo accesible por red local o VPN.
- Almacenamiento de evidencia opcional y con retención acotada.

## 11. Despliegue rápido

1. Crear el entorno Python y dependencias:
   ```bash
   cd /opt/vision_edge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copiar `.env.example` a `.env` y ajustar RTSP / claves.
3. Crear los directorios de datos:
   ```bash
   mkdir -p /opt/vision_edge/data /opt/vision_edge/logs /opt/vision_edge/models /opt/vision_edge/keys
   ```
4. Iniciar la interfaz local:
   ```bash
   python3 app/ui/app.py
   ```
5. Iniciar el worker:
   ```bash
   python3 app/worker/worker.py
   ```
6. Iniciar la puerta de cuadro:
   ```bash
   python3 app/gate/frame_gate.py
   ```

## 12. Systemd para producción

- `vision-capture@.service`: servicio por cámara para capturar RTSP en sub-stream.
- `vision-worker.service`: worker de inferencia único.
- `vision-report.timer`: ejecuta `vision-report.service` cada noche.

Habilitar y arrancar los servicios:
```bash
sudo cp systemd/*.service /etc/systemd/system/
sudo cp systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vision-capture@1.service
sudo systemctl enable --now vision-capture@2.service
sudo systemctl enable --now vision-worker.service
sudo systemctl enable --now vision-report.timer
```
