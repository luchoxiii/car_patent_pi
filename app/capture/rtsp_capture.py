import os
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv

load_dotenv(dotenv_path=ROOT_DIR / '.env')

CAMERA_ID = os.getenv('CAMERA_ID', 'camera_1')
RTSP_URL = os.getenv('RTSP_URL')
OUTPUT_BASE = os.getenv('FRAME_OUTPUT_BASE', '/tmp/vision_edge/frames')
FRAME_WIDTH = int(os.getenv('FRAME_WIDTH', '640'))
FRAME_HEIGHT = int(os.getenv('FRAME_HEIGHT', '360'))
FRAME_FPS = int(os.getenv('FRAME_FPS', '2'))
JPEG_QUALITY = int(os.getenv('JPEG_QUALITY', '8'))
RTSP_TRANSPORT = os.getenv('RTSP_TRANSPORT', 'tcp')
RESTART_DELAY = int(os.getenv('CAPTURE_RESTART_DELAY', '5'))


def resolve_rtsp_url():
    if RTSP_URL:
        return RTSP_URL
    camera_suffix = CAMERA_ID.replace('camera_', '').upper()
    fallback_keys = [f'RTSP_URL_{camera_suffix}', f'DVR_CAM{camera_suffix}_RTSP']
    for key in fallback_keys:
        value = os.getenv(key)
        if value:
            return value
    raise RuntimeError('RTSP_URL is required in environment or via DVR_CAMx_RTSP/DVR_CAMERA_ID_URL fallback')

CAMERA_OUTPUT_DIR = os.path.join(OUTPUT_BASE, CAMERA_ID)
os.makedirs(CAMERA_OUTPUT_DIR, exist_ok=True)


def build_ffmpeg_cmd(rtsp_url):
    return [
        'ffmpeg',
        '-rtsp_transport', RTSP_TRANSPORT,
        '-i', rtsp_url,
        '-vf', f'scale={FRAME_WIDTH}:{FRAME_HEIGHT},fps={FRAME_FPS}',
        '-q:v', str(JPEG_QUALITY),
        '-f', 'image2',
        os.path.join(CAMERA_OUTPUT_DIR, 'frame_%08d.jpg')
    ]


def start_capture():
    rtsp_url = resolve_rtsp_url()
    while True:
        cmd = build_ffmpeg_cmd(rtsp_url)
        print('Starting capture for %s: %s' % (CAMERA_ID, rtsp_url))
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate()
        print('Capture stopped for %s, exit code=%s' % (CAMERA_ID, process.returncode))
        if stdout:
            print(stdout.decode('utf-8', errors='ignore'))
        if stderr:
            print(stderr.decode('utf-8', errors='ignore'))
        time.sleep(RESTART_DELAY)


if __name__ == '__main__':
    start_capture()
