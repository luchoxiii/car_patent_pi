# Car Patent Pi — Sistema de Visão Computacional Edge para Raspberry Pi 4 (1 GB RAM)

[Español](README.md) | [English](README.en.md) | [Français](README.fr.md) | **Português**

Sistema leve de visão computacional edge para DVR/NVR Dahua projetado para operar dentro de um limite estrito de **1 GB de RAM** em um Raspberry Pi 4.

Ele se concentra em:
- captura de sub-stream RTSP em baixa resolução com filtro de movimento,
- detecção de objetos com ONNX em thread única (`pessoa`, `cachorro`, `gato`, `carro`, `moto`, `bicicleta`, etc.),
- persistência criptografada de eventos e busca local via interface web e API por classe de objeto, câmera, intervalo de datas e confiança.

---

## Capturas de tela

### Painel completo e busca de eventos
![Painel completo Car Patent Pi](docs/screenshots/dashboard_full.png)

### Cartões de câmeras ao vivo e saúde do sistema
![Cartões de câmeras](docs/screenshots/dashboard_cameras.png)

### Evidência de detecção (Sub-stream RTSP + ONNX INT8)
![Evidência de detecção](docs/screenshots/evidence_detection.png)

---

## 1. Objetivo

Construir um pipeline eficiente de detecção de objetos para câmeras IP/DVR Dahua que permita:
- processar sub-streams RTSP sem sobrecarregar CPU ou RAM,
- detectar e indexar classes de interesse (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, ou qualquer rótulo definido em `labels.txt`),
- armazenar apenas os metadados e evidências necessários para minimizar o uso de RAM e o desgaste do cartão SD em um dispositivo com 1 GB de RAM.

## 2. Princípios de design

1. **Nunca decodificar vídeo em resolução total** quando um sub-stream reduzido for suficiente.
2. **Apenas um processo pesado de inferência em memória por vez** (worker single-threaded).
3. **Orçamento fixo e auditado de RAM** por componente.
4. **Visão orientada a eventos** em vez de gravação contínua 24/7.
5. **Pipeline desacoplado**: captura, filtro de movimento, fila persistente, worker de inferência e interface web executam como processos independentes.

## 3. Status atual da implementação

| Funcionalidade | Status | Notas |
| --- | --- | --- |
| Captura de sub-stream RTSP (`ffmpeg`) | Implementado | `app/capture/rtsp_capture.py` |
| Frame Gate (detecção de movimento e enfileiramento periódico) | Implementado | `app/gate/frame_gate.py` |
| Fila de trabalho persistente em SQLite | Implementado | `app/db/db_queue.py` |
| Detector de objetos ONNX single-threaded | Implementado | `app/worker/worker.py`, `app/worker/detector.py` |
| Banco de eventos criptografado (SQLCipher + AES-256-GCM) | Implementado | `app/db/db_events.py`, `app/crypto/crypto_layer.py` |
| Interface web local de busca e API JSON (Flask) | Implementado | `app/ui/app.py`, `app/ui/static/index.html` |
| Relatório diário e notificações SMTP/Telegram | Implementado | `app/scheduler/daily_report.py` (compatível com SQLCipher, SMTP e Telegram opcionais) |
| Verificação de saúde (disco, memória, fila e câmeras) | Implementado | `app/monitoring/health_check.py`, `GET /health` |
| Pré-visualização de câmeras e botão de snapshot manual | Implementado | `GET /cameras`, `GET /cameras/<id>/latest.jpg`, `POST /cameras/<id>/snapshot` |
| Suíte de testes unitários e de integração | Implementado | `tests/` (`python -m unittest discover -s tests -v`) |
| OCR de placas e detecção facial | Opcional / Futuro | Modelos recomendados na Seção 6 |

## 4. Arquitetura do sistema

### 4.1 Pipeline de alto nível

```mermaid
flowchart LR
    subgraph DVR["DVR/NVR Dahua (Câmeras IP)"]
        C1[Câmera 1]
        C2[Câmera 2]
    end

    subgraph RPI["Raspberry Pi 4 - 1 GB RAM"]
        direction TB
        RTSP["Captura RTSP\n(ffmpeg -> frames JPEG)"]
        GATE["Frame Gate\n(detecção de movimento + fallback periódico)"]
        QUEUE[("Fila de trabalho\n(SQLite em disco)")]
        WORKER["Worker de inferência\n(single-threaded)"]
        MODEL["Detector de objetos\n(ONNX quantizado)"]
        ENC["Camada de criptografia\n(SQLCipher + AES-256-GCM)"]
        DB1[("Banco de Eventos\n(events.db)")]
        SCHED["Agendador diário\n(systemd timer)"]
        REPORT["Relatório diário\n(JSON no stdout)"]
        UI["Interface Web mínima & API\n(Flask)"]
    end

    subgraph OUT["Notificações planejadas"]
        MAIL["Email SMTP (Planejado)"]
        TG["Bot Telegram (Planejado)"]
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

### 4.2 Por que esta topologia

- Evita carregar múltiplas cópias do modelo ONNX na RAM ao mesmo tempo.
- Usa SQLite embarcado em vez de Redis ou PostgreSQL para reduzir processos residentes.
- Prefere serviços nativos do `systemd` em vez de Docker para evitar sobrecarga de memória em 1 GB de RAM.
- Mantém uma fila persistente em disco para não perder frames pendentes em caso de reinicialização.

## 5. Orçamento de memória

| Componente | RAM estimada |
| --- | --- |
| Kernel + OS | ~120 MB |
| `ffmpeg` (x2 câmeras) | ~80 MB |
| Frame Gate | ~50 MB |
| Worker de inferência (ONNX) | ~250–400 MB de pico |
| SQLite + criptografia | ~20 MB |
| Logs e monitoramento | ~10 MB |
| Margem de segurança | ~150–200 MB |

## 6. Modelos recomendados

- **Detector geral de objetos**: YOLO-nano ou NanoDet-Plus (ONNX quantizado INT8, entrada `640x640`).
- **Classificação de animais/pessoas**: Integrada ao detector geral por meio de `labels.txt`.
- **Detector de rostos (Opcional / Planejado)**: BlazeFace ou ULFG leve.
- **OCR de placas (Opcional / Planejado)**: CRNN leve ou PaddleOCR-mobile (acionado apenas em detecções de veículos).

## 7. Estrutura do projeto

O código foi projetado para ser implantado em `/opt/vision_edge/` (os caminhos padrão no código e nas unidades `systemd` apontam para esse diretório):

```text
car_patent_pi/                  # Implantado em /opt/vision_edge/
├── app/
│   ├── capture/
│   │   └── rtsp_capture.py     # Loop de captura RTSP com ffmpeg
│   ├── crypto/
│   │   └── crypto_layer.py     # Funções de criptografia/descriptografia AES-256-GCM
│   ├── db/
│   │   ├── db_events.py        # Banco de eventos (SQLCipher + metadados AES-GCM)
│   │   ├── db_queue.py         # Fila persistente de frames em SQLite
│   │   ├── events_schema.sql
│   │   └── queue_schema.sql
│   ├── gate/
│   │   └── frame_gate.py       # Filtro de movimento e limpeza de frames expirados
│   ├── monitoring/
│   │   └── health_check.py     # Verificação de uso de disco
│   ├── scheduler/
│   │   └── daily_report.py     # Resumo diário de contagem de eventos
│   ├── ui/
│   │   ├── app.py              # Servidor Flask e API REST
│   │   └── static/
│   │       ├── index.html
│   │       └── style.css
│   └── worker/
│       ├── detector.py         # Inferência com ONNX Runtime + NMS
│       └── worker.py           # Consumidor single-threaded da fila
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

Diretórios de execução a criar durante a implantação:
- `/opt/vision_edge/models/` — Modelo ONNX (`detector.onnx`) e rótulos (`labels.txt`)
- `/opt/vision_edge/data/` — Bancos SQLite (`queue.db`, `events.db`)
- `/opt/vision_edge/logs/` — Logs da aplicação
- `/opt/vision_edge/keys/` — Armazenamento de chaves (caso gerenciadas por arquivos)

## 8. Interface Web e API REST

O servidor Flask (`app/ui/app.py`) escuta em `0.0.0.0:8080` por padrão (`UI_HOST` / `UI_PORT`) e expõe:

- `GET /` — Interface web mínima para filtrar eventos por câmera, classe de objeto e confiança mínima, além de exibir o resumo de detecções.
- `GET /health` — Retorna `{"status": "ok"}`.
- `GET /summary` — Retorna a contagem total de eventos agrupados por `object_class`.
- `GET /events` — Consulta eventos com parâmetros opcionais: `object_class`, `camera_id`, `start_ts`, `end_ts`, `min_confidence` (retorna até os 100 resultados mais recentes).
- `GET /search` — Endpoint alternativo compatível com `object_class`, `camera_id` e `min_confidence`.

## 9. Pré-requisitos

- **Hardware**: Raspberry Pi 4 (1 GB de RAM ou superior) com Raspberry Pi OS (64 bits recomendado).
- **Pacotes do sistema**:
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip ffmpeg libsqlcipher-dev sqlcipher
  ```
- **Arquivos do modelo**: Coloque um modelo ONNX de detecção de objetos em `/opt/vision_edge/models/detector.onnx` e suas classes (uma por linha) em `/opt/vision_edge/models/labels.txt` (ou ajuste os caminhos via variáveis de ambiente).

## 10. Configuração (Variáveis de ambiente)

Crie um arquivo `.env` na raiz do projeto (`/opt/vision_edge/.env`). Abaixo está a referência completa das variáveis suportadas:

```env
# Captura de câmera / RTSP
CAMERA_ID=camera_1
RTSP_URL=rtsp://usuario:senha@192.168.1.100:554/cam/realmonitor?channel=1&subtype=1
# Alternativas opcionais por câmera se RTSP_URL não estiver definida:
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

# Worker de inferência
MODEL_ONNX_PATH=/opt/vision_edge/models/detector.onnx
LABELS_PATH=/opt/vision_edge/models/labels.txt
WORKER_QUEUE_WAIT_SECONDS=1.0
DETECTION_CONFIDENCE_THRESHOLD=0.4

# Segurança / Criptografia
CRYPTO_KEY=substitua-por-uma-chave-secreta-forte

# Interface Web
UI_HOST=0.0.0.0
UI_PORT=8080
```

> **Dica (`tmpfs`):** No Raspberry Pi OS, `/tmp` pode ficar no cartão SD caso não esteja montado como `tmpfs`. Para manter os frames JPEG temporários em RAM e reduzir o desgaste do SD, monte `/tmp` como `tmpfs` ou defina `FRAME_OUTPUT_BASE=/dev/shm/vision_edge/frames`.

## 11. Início rápido (Manual / Desenvolvimento)

1. Clone ou copie o repositório em `/opt/vision_edge` e crie um ambiente virtual:
   ```bash
   cd /opt/vision_edge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Crie os diretórios de execução:
   ```bash
   mkdir -p /opt/vision_edge/data /opt/vision_edge/logs /opt/vision_edge/models /opt/vision_edge/keys
   ```
3. Coloque `detector.onnx` e `labels.txt` em `/opt/vision_edge/models/`.
4. Crie `/opt/vision_edge/.env` usando o modelo da Seção 10.
5. Inicie cada componente (em terminais separados ou via `tmux`):
   ```bash
   # 1. Captura RTSP
   python3 app/capture/rtsp_capture.py

   # 2. Frame Gate (filtro de movimento e envio para a fila)
   python3 app/gate/frame_gate.py

   # 3. Worker de inferência
   python3 app/worker/worker.py

   # 4. Interface Web e API (disponível em http://<ip-raspberry>:8080)
   python3 app/ui/app.py
   ```

## 12. Implantação em produção com systemd

O diretório `systemd/` fornece todas as unidades de produção (configuradas para usar `/opt/vision_edge/.venv/bin/python3`, `/opt/vision_edge/.env` e `CAMERA_ID=camera_%i` por instância):
- `vision-capture@.service` — Serviço de captura RTSP por câmera (`MemoryMax=120M`).
- `vision-gate.service` — Serviço Frame Gate de filtragem por movimento (`MemoryMax=120M`).
- `vision-worker.service` — Worker de inferência ONNX single-threaded (`MemoryMax=400M`).
- `vision-ui.service` — Serviço de interface web e API REST (`MemoryMax=120M`).
- `vision-report.service` e `vision-report.timer` — Executa o relatório diário todas as noites às `23:59:00` (`MemoryMax=100M`).

Instalar e ativar os serviços:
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

## 13. Testes, segurança e privacidade

- **Executar a suíte de testes**:
  ```bash
  python3 -m unittest discover -s tests -v
  ```
- **Criptografia**: Quando `CRYPTO_KEY` está definida, o campo `metadata` de cada evento é criptografado com **AES-256-GCM** (`app/crypto/crypto_layer.py`), e `events.db` é criptografado com **SQLCipher** caso `pysqlcipher3` esteja instalado.
- **Mascaramento de credenciais**: Senhas em URLs RTSP são mascaradas antes de registrar logs em `app/capture/rtsp_capture.py`.
- **Exposição na rede**: Restrinja o acesso à interface Flask (`UI_PORT`) à sua rede local ou acesse por meio de VPN ou proxy reverso com autenticação.
- **Proteção contra path traversal**: Os identificadores de câmera e os downloads em `/evidence/<filename>` são estritamente validados.

## 14. Licença

Este projeto está licenciado sob a **Licença MIT**. Consulte [LICENSE](LICENSE) para mais detalhes.
