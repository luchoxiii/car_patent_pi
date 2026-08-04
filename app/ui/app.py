import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(dotenv_path=ROOT_DIR / '.env')

from flask import Flask, jsonify, request, send_from_directory
from app.db.db_events import get_event_counts, search_events

STATIC_DIR = ROOT_DIR / 'app' / 'ui' / 'static'

app = Flask(__name__)


@app.route('/health')
def health():
    return jsonify({'status': 'ok'})


@app.route('/')
def index():
    return send_from_directory(STATIC_DIR, 'index.html')


@app.route('/search')
def search():
    object_class = request.args.get('object_class')
    camera_id = request.args.get('camera_id')
    min_confidence = float(request.args.get('min_confidence', 0.0))
    results = search_events(object_class=object_class, camera_id=camera_id, min_confidence=min_confidence)
    return jsonify(results)


@app.route('/summary')
def summary():
    return jsonify(get_event_counts())


@app.route('/events')
def events():
    object_class = request.args.get('object_class')
    camera_id = request.args.get('camera_id')
    start_ts = request.args.get('start_ts')
    end_ts = request.args.get('end_ts')
    min_confidence = float(request.args.get('min_confidence', 0.0))
    results = search_events(
        object_class=object_class,
        camera_id=camera_id,
        start_ts=start_ts,
        end_ts=end_ts,
        min_confidence=min_confidence,
    )
    return jsonify(results)


if __name__ == '__main__':
    host = os.getenv('UI_HOST', '0.0.0.0')
    port = int(os.getenv('UI_PORT', 8080))
    app.run(host=host, port=port)
