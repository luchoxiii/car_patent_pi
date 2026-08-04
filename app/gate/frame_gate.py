import os
import sys
import time
import cv2
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from app.db.db_queue import ensure_queue_db, enqueue_frame

FRAME_BASE = os.getenv('FRAME_OUTPUT_BASE', '/tmp/vision_edge/frames')
MOTION_THRESHOLD = float(os.getenv('GATE_MOTION_THRESHOLD', '12.0'))
MAX_FRAME_AGE_SECONDS = int(os.getenv('GATE_MAX_FRAME_AGE_SECONDS', '45'))
FORCE_ENQUEUE_SECONDS = int(os.getenv('GATE_FORCE_ENQUEUE_SECONDS', '30'))
POLL_INTERVAL_SECONDS = float(os.getenv('GATE_POLL_INTERVAL_SECONDS', '0.5'))


def find_frame_directories(base_dir):
    return [p for p in Path(base_dir).iterdir() if p.is_dir()]


def scan_frames_for_camera(camera_dir, last_frame_name):
    frame_files = sorted(camera_dir.glob('*.jpg'))
    selected = []
    for frame_file in frame_files:
        if last_frame_name and frame_file.name <= last_frame_name:
            continue
        selected.append(frame_file)
    return selected


def has_motion(previous_gray, current_gray):
    if previous_gray is None:
        return False
    delta = cv2.absdiff(previous_gray, current_gray)
    mean_value = float(delta.mean())
    return mean_value >= MOTION_THRESHOLD


def process_camera(camera_dir, camera_id, previous_gray, last_frame_name, last_enqueue):
    frame_files = scan_frames_for_camera(camera_dir, last_frame_name)
    current_gray = previous_gray
    for frame_file in frame_files:
        image = cv2.imread(str(frame_file))
        if image is None:
            frame_file.unlink(missing_ok=True)
            continue

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        motion = has_motion(current_gray, gray)
        timestamp = datetime.utcnow().isoformat()
        age_seconds = (datetime.utcnow() - datetime.fromtimestamp(frame_file.stat().st_mtime)).total_seconds()
        should_enqueue = motion or ((datetime.utcnow() - last_enqueue).total_seconds() >= FORCE_ENQUEUE_SECONDS)

        if should_enqueue:
            enqueue_frame(camera_id, str(frame_file), timestamp)
            print(f'Enqueued frame {frame_file.name} camera={camera_id} motion={motion} age={age_seconds:.1f}')
            last_enqueue = datetime.utcnow()
            last_frame_name = frame_file.name
            current_gray = gray
        else:
            print(f'Skipped frame {frame_file.name} camera={camera_id} motion={motion} age={age_seconds:.1f}')

        if age_seconds > MAX_FRAME_AGE_SECONDS:
            frame_file.unlink(missing_ok=True)
            print(f'Removed stale frame {frame_file.name} camera={camera_id}')

    return current_gray, last_frame_name, last_enqueue


def main():
    ensure_queue_db()
    last_gray = {}
    last_frame_name = {}
    last_enqueue = {}

    for camera_dir in find_frame_directories(FRAME_BASE):
        camera_name = camera_dir.name
        last_gray[camera_name] = None
        last_frame_name[camera_name] = None
        last_enqueue[camera_name] = datetime.utcnow()

    while True:
        for camera_dir in find_frame_directories(FRAME_BASE):
            camera_name = camera_dir.name
            previous_gray = last_gray.get(camera_name)
            frame_name = last_frame_name.get(camera_name)
            enqueue_time = last_enqueue.get(camera_name, datetime.utcnow())
            next_gray, next_frame, next_enqueue = process_camera(
                camera_dir,
                camera_name,
                previous_gray,
                frame_name,
                enqueue_time,
            )
            last_gray[camera_name] = next_gray
            last_frame_name[camera_name] = next_frame
            last_enqueue[camera_name] = next_enqueue

        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == '__main__':
    main()
