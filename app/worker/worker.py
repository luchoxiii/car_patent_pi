import os
import sys
import time
import json
import traceback
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(dotenv_path=ROOT_DIR / '.env')

from app.db.db_queue import ensure_queue_db, fetch_pending_event, mark_processing, mark_done, mark_failed
from app.db.db_events import ensure_event_db, save_event
from app.worker.detector import ObjectDetector

QUEUE_WAIT_SECONDS = float(os.getenv('WORKER_QUEUE_WAIT_SECONDS', '1.0'))
MIN_CONFIDENCE = float(os.getenv('DETECTION_CONFIDENCE_THRESHOLD', '0.4'))


def load_detector():
    model_path = os.getenv('MODEL_ONNX_PATH', '/opt/vision_edge/models/detector.onnx')
    labels_path = os.getenv('LABELS_PATH', '/opt/vision_edge/models/labels.txt')
    return ObjectDetector(model_path=model_path, labels_path=labels_path)


def process_queue():
    pending = fetch_pending_event()
    if pending is None:
        time.sleep(QUEUE_WAIT_SECONDS)
        return

    event_id = pending['id']
    camera_id = pending['camera_id']
    frame_path = pending['frame_path']
    print(f'Processing queue item id={event_id} camera={camera_id} frame={frame_path}')

    mark_processing(event_id)

    try:
        image_path = Path(frame_path)
        if not image_path.exists():
            raise FileNotFoundError(f'Frame image not found: {frame_path}')

        detections = detector.detect(str(image_path), min_confidence=MIN_CONFIDENCE)
        detected_at = datetime.utcnow().isoformat()
        if detections:
            for detection in detections:
                save_event(
                    camera_id=camera_id,
                    object_class=detection['label'],
                    confidence=float(detection['confidence']),
                    frame_path=str(image_path),
                    detected_at=detected_at,
                    metadata=json.dumps({
                        'bbox': detection['bbox'],
                        'source': 'onnx',
                    }),
                )
            print(f'Saved {len(detections)} events for frame {frame_path}')
        else:
            print(f'No detections above threshold for frame {frame_path}')

        mark_done(event_id)
    except Exception as exc:
        error_text = ''.join(traceback.format_exception_only(type(exc), exc)).strip()
        print(f'Queue item {event_id} failed: {error_text}')
        mark_failed(event_id, error_text)


if __name__ == '__main__':
    ensure_queue_db()
    ensure_event_db()
    detector = load_detector()

    while True:
        process_queue()
