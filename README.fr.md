# Car Patent Pi — Système de Vision Artificielle Edge pour Raspberry Pi 4 (1 Go RAM)

[Español](README.md) | [English](README.en.md) | **Français** | [Português](README.pt.md)

Système léger de vision par ordinateur en périphérie (edge) pour DVR/NVR Dahua, conçu pour fonctionner dans une limite stricte de **1 Go de RAM** sur un Raspberry Pi 4.

Il met l'accent sur :
- la capture de sous-flux RTSP basse résolution avec filtrage de mouvement,
- la détection d'objets ONNX mono-thread (`personne`, `chien`, `chat`, `voiture`, `moto`, `vélo`, etc.),
- la persistance chiffrée des événements et la recherche locale via une interface web et une API par classe d'objet, caméra, plage de dates et indice de confiance.

---

## Captures d'écran

### Tableau de bord complet et recherche d'événements
![Tableau de bord complet Car Patent Pi](docs/screenshots/dashboard_full.png)

### Aperçu des caméras en direct et état du système
![Aperçu des caméras](docs/screenshots/dashboard_cameras.png)

### Preuve de détection (Sous-flux RTSP + ONNX INT8)
![Preuve de détection](docs/screenshots/evidence_detection.png)

---

## 1. Objectif

Construire un pipeline économe en ressources pour la détection d'objets sur caméras IP/DVR Dahua permettant de :
- traiter des sous-flux RTSP sans saturer le processeur ni la RAM,
- détecter et indexer les classes d'intérêt (`persona`, `perro`, `gato`, `auto`, `moto`, `bicicleta`, ou toute étiquette configurée dans `labels.txt`),
- stocker uniquement les métadonnées et preuves pertinentes afin de réduire l'empreinte mémoire et l'usure de la carte SD sur un appareil doté de 1 Go de RAM.

## 2. Principes de conception

1. **Ne jamais décoder la vidéo en pleine résolution** lorsqu'un sous-flux réduit suffit.
2. **Un seul processus d'inférence lourd en mémoire à la fois** (worker mono-thread).
3. **Budget RAM fixe et audité** par composant.
4. **Vision orientée événements** plutôt qu'enregistrement continu 24h/24.
5. **Pipeline découplé** : capture, filtrage de mouvement, file persistante, worker d'inférence et interface web s'exécutent en processus indépendants.

## 3. État actuel de l'implémentation

| Fonctionnalité | Statut | Notes |
| --- | --- | --- |
| Capture de sous-flux RTSP (`ffmpeg`) | Implémenté | `app/capture/rtsp_capture.py` |
| Frame Gate (détection de mouvement et mise en file périodique) | Implémenté | `app/gate/frame_gate.py` |
| File de tâches persistante SQLite | Implémenté | `app/db/db_queue.py` |
| Détecteur d'objets ONNX mono-thread | Implémenté | `app/worker/worker.py`, `app/worker/detector.py` |
| Base d'événements chiffrée (SQLCipher + AES-256-GCM) | Implémenté | `app/db/db_events.py`, `app/crypto/crypto_layer.py` |
| Interface web locale de recherche et API JSON (Flask) | Implémenté | `app/ui/app.py`, `app/ui/static/index.html` |
| Rapport quotidien et notifications SMTP/Telegram | Implémenté | `app/scheduler/daily_report.py` (compatible SQLCipher, SMTP et Telegram optionnels) |
| Vérification de santé (disque, mémoire, file et caméras) | Implémenté | `app/monitoring/health_check.py`, `GET /health` |
| Aperçu caméras en direct et bouton de capture manuelle | Implémenté | `GET /cameras`, `GET /cameras/<id>/latest.jpg`, `POST /cameras/<id>/snapshot` |
| Suite de tests unitaires et d'intégration | Implémenté | `tests/` (`python -m unittest discover -s tests -v`) |
| OCR de plaques d'immatriculation et détection faciale | Optionnel / Futur | Modèles recommandés à la Section 6 |

## 4. Architecture du système

### 4.1 Pipeline de haut niveau

```mermaid
flowchart LR
    subgraph DVR["DVR/NVR Dahua (Caméras IP)"]
        C1[Caméra 1]
        C2[Caméra 2]
    end

    subgraph RPI["Raspberry Pi 4 - 1 Go RAM"]
        direction TB
        RTSP["Capture RTSP\n(ffmpeg -> images JPEG)"]
        GATE["Frame Gate\n(détection de mouvement + repli périodique)"]
        QUEUE[("File de tâches\n(SQLite sur disque)")]
        WORKER["Worker d'inférence\n(mono-thread)"]
        MODEL["Détecteur d'objets\n(ONNX quantifié)"]
        ENC["Couche de chiffrement\n(SQLCipher + AES-256-GCM)"]
        DB1[("Base Événements\n(events.db)")]
        SCHED["Planificateur quotidien\n(systemd timer)"]
        REPORT["Rapport quotidien\n(JSON sur stdout)"]
        UI["Interface Web minimale & API\n(Flask)"]
    end

    subgraph OUT["Notifications planifiées"]
        MAIL["Email SMTP (Planifié)"]
        TG["Bot Telegram (Planifié)"]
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

### 4.2 Pourquoi cette topologie

- Évite de charger plusieurs copies du modèle ONNX simultanément en RAM.
- Utilise SQLite embarqué plutôt que Redis ou PostgreSQL pour réduire les processus résidents.
- Privilégie les services `systemd` natifs plutôt que Docker afin d'éviter la surcharge mémoire sur 1 Go de RAM.
- Conserve une file persistante sur disque afin qu'aucune image en attente ne soit perdue lors d'un redémarrage.

## 5. Budget mémoire

| Composant | RAM estimée |
| --- | --- |
| Noyau + OS | ~120 Mo |
| `ffmpeg` (x2 caméras) | ~80 Mo |
| Frame Gate | ~50 Mo |
| Worker d'inférence (ONNX) | ~250–400 Mo en pic |
| SQLite + chiffrement | ~20 Mo |
| Journaux et surveillance | ~10 Mo |
| Marge de sécurité | ~150–200 Mo |

## 6. Modèles recommandés

- **Détecteur d'objets général** : YOLO-nano ou NanoDet-Plus (ONNX quantifié INT8, entrée `640x640`).
- **Classification animaux / personnes** : Intégrée au détecteur général via `labels.txt`.
- **Détection de visages (Optionnel / Planifié)** : BlazeFace ou ULFG léger.
- **OCR de plaques (Optionnel / Planifié)** : CRNN léger ou PaddleOCR-mobile (déclenché uniquement sur les détections de véhicules).

## 7. Structure du projet

Le code est conçu pour être déployé dans `/opt/vision_edge/` (les chemins par défaut du code et des unités `systemd` pointent vers ce répertoire) :

```text
car_patent_pi/                  # Déployé dans /opt/vision_edge/
├── app/
│   ├── capture/
│   │   └── rtsp_capture.py     # Boucle de capture RTSP avec ffmpeg
│   ├── crypto/
│   │   └── crypto_layer.py     # Fonctions de chiffrement/déchiffrement AES-256-GCM
│   ├── db/
│   │   ├── db_events.py        # Base d'événements (SQLCipher + métadonnées AES-GCM)
│   │   ├── db_queue.py         # File persistante d'images SQLite
│   │   ├── events_schema.sql
│   │   └── queue_schema.sql
│   ├── gate/
│   │   └── frame_gate.py       # Filtre de mouvement et nettoyage des images expirées
│   ├── monitoring/
│   │   └── health_check.py     # Vérification de l'espace disque
│   ├── scheduler/
│   │   └── daily_report.py     # Résumé quotidien du nombre d'événements
│   ├── ui/
│   │   ├── app.py              # Serveur Flask et API REST
│   │   └── static/
│   │       ├── index.html
│   │       └── style.css
│   └── worker/
│       ├── detector.py         # Inférence ONNX Runtime + NMS
│       └── worker.py           # Consommateur mono-thread de la file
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

Répertoires d'exécution à créer lors du déploiement :
- `/opt/vision_edge/models/` — Modèle ONNX (`detector.onnx`) et étiquettes (`labels.txt`)
- `/opt/vision_edge/data/` — Bases SQLite (`queue.db`, `events.db`)
- `/opt/vision_edge/logs/` — Journaux applicatifs
- `/opt/vision_edge/keys/` — Stockage des clés (si gérées par fichiers)

## 8. Interface Web et API REST

Le serveur Flask (`app/ui/app.py`) écoute par défaut sur `0.0.0.0:8080` (`UI_HOST` / `UI_PORT`) et expose :

- `GET /` — Interface web minimale pour filtrer les événements par caméra, classe d'objet et confiance minimale, avec un résumé des détections.
- `GET /health` — Retourne `{"status": "ok"}`.
- `GET /summary` — Retourne le nombre total d'événements regroupés par `object_class`.
- `GET /events` — Interroge les événements avec les paramètres optionnels : `object_class`, `camera_id`, `start_ts`, `end_ts`, `min_confidence` (retourne jusqu'aux 100 résultats les plus récents).
- `GET /search` — Point de terminaison alternatif prenant en charge `object_class`, `camera_id` et `min_confidence`.

## 9. Prérequis

- **Matériel** : Raspberry Pi 4 (1 Go de RAM ou plus) sous Raspberry Pi OS (64 bits recommandé).
- **Paquets système** :
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip ffmpeg libsqlcipher-dev sqlcipher
  ```
- **Fichiers du modèle** : Placez un modèle ONNX de détection d'objets dans `/opt/vision_edge/models/detector.onnx` et ses classes (une par ligne) dans `/opt/vision_edge/models/labels.txt` (ou personnalisez les chemins via les variables d'environnement).

## 10. Configuration (Variables d'environnement)

Créez un fichier `.env` à la racine du projet (`/opt/vision_edge/.env`). Voici la référence complète des variables prises en charge :

```env
# Capture caméra / RTSP
CAMERA_ID=camera_1
RTSP_URL=rtsp://utilisateur:motdepasse@192.168.1.100:554/cam/realmonitor?channel=1&subtype=1
# Alternatives optionnelles par caméra si RTSP_URL n'est pas défini :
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

# Worker d'inférence
MODEL_ONNX_PATH=/opt/vision_edge/models/detector.onnx
LABELS_PATH=/opt/vision_edge/models/labels.txt
WORKER_QUEUE_WAIT_SECONDS=1.0
DETECTION_CONFIDENCE_THRESHOLD=0.4

# Sécurité / Chiffrement
CRYPTO_KEY=remplacer-par-une-cle-secrete-forte

# Interface Web
UI_HOST=0.0.0.0
UI_PORT=8080
```

> **Astuce (`tmpfs`) :** Sous Raspberry Pi OS, `/tmp` peut résider sur la carte SD sauf s'il est monté en `tmpfs`. Pour conserver les images JPEG temporaires en RAM et limiter l'usure de la carte SD, montez `/tmp` en `tmpfs` ou définissez `FRAME_OUTPUT_BASE=/dev/shm/vision_edge/frames`.

## 11. Démarrage rapide (Manuel / Développement)

1. Cloner ou copier le dépôt dans `/opt/vision_edge` et créer un environnement virtuel :
   ```bash
   cd /opt/vision_edge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Créer les répertoires d'exécution :
   ```bash
   mkdir -p /opt/vision_edge/data /opt/vision_edge/logs /opt/vision_edge/models /opt/vision_edge/keys
   ```
3. Placer `detector.onnx` et `labels.txt` dans `/opt/vision_edge/models/`.
4. Créer `/opt/vision_edge/.env` à partir du modèle de la Section 10.
5. Démarrer chaque composant (dans des terminaux séparés ou via `tmux`) :
   ```bash
   # 1. Capture RTSP
   python3 app/capture/rtsp_capture.py

   # 2. Frame Gate (filtre de mouvement et alimentation de la file)
   python3 app/gate/frame_gate.py

   # 3. Worker d'inférence
   python3 app/worker/worker.py

   # 4. Interface Web et API (accessible sur http://<ip-raspberry>:8080)
   python3 app/ui/app.py
   ```

## 12. Déploiement en production avec systemd

Le répertoire `systemd/` contient toutes les unités de production (configurées pour utiliser `/opt/vision_edge/.venv/bin/python3`, `/opt/vision_edge/.env` et `CAMERA_ID=camera_%i` par instance) :
- `vision-capture@.service` — Service de capture RTSP par caméra (`MemoryMax=120M`).
- `vision-gate.service` — Service Frame Gate de filtrage par mouvement (`MemoryMax=120M`).
- `vision-worker.service` — Worker d'inférence ONNX mono-thread (`MemoryMax=400M`).
- `vision-ui.service` — Service d'interface web et d'API REST (`MemoryMax=120M`).
- `vision-report.service` et `vision-report.timer` — Exécute le rapport quotidien chaque soir à `23:59:00` (`MemoryMax=100M`).

Installer et activer les services :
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

## 13. Tests, sécurité et confidentialité

- **Exécuter la suite de tests** :
  ```bash
  python3 -m unittest discover -s tests -v
  ```
- **Chiffrement** : Lorsque `CRYPTO_KEY` est défini, le champ `metadata` de chaque événement est chiffré en **AES-256-GCM** (`app/crypto/crypto_layer.py`), et `events.db` est chiffré avec **SQLCipher** si `pysqlcipher3` est installé.
- **Masquage des identifiants** : Les mots de passe des URL RTSP sont masqués avant journalisation dans `app/capture/rtsp_capture.py`.
- **Exposition réseau** : Limitez l'accès à l'interface Flask (`UI_PORT`) au réseau local ou utilisez un VPN / proxy inverse avec authentification.
- **Protection contre le path traversal** : Les identifiants de caméras et les téléchargements sur `/evidence/<filename>` sont strictement validés.

## 14. Licence

Ce projet est distribué sous **Licence MIT**. Consultez le fichier [LICENSE](LICENSE) pour plus de détails.
