import os
import sqlite3
import hashlib
import json
from typing import Optional

try:
    from pysqlcipher3 import dbapi2 as sqlcipher
except ImportError:
    sqlcipher = None

DB_PATH = '/opt/vision_edge/data/events.db'
CRYPTO_KEY = os.getenv('CRYPTO_KEY')


def _derive_aes_key() -> bytes:
    if not CRYPTO_KEY:
        raise RuntimeError('CRYPTO_KEY is required for AES encryption')
    return hashlib.sha256(CRYPTO_KEY.encode('utf-8')).digest()


def _get_connection():
    db_dir = os.path.dirname(DB_PATH)
    os.makedirs(db_dir, exist_ok=True)
    if sqlcipher and CRYPTO_KEY:
        conn = sqlcipher.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('PRAGMA key = ?;', (CRYPTO_KEY,))
        cursor.execute('PRAGMA cipher_memory_security = ON;')
    else:
        conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_event_db():
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, camera_id TEXT NOT NULL, object_class TEXT NOT NULL, confidence REAL NOT NULL, frame_path TEXT NOT NULL, detected_at TEXT NOT NULL, metadata TEXT)'
    )
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_camera_class_date ON events(camera_id, object_class, detected_at)')
    conn.commit()
    conn.close()


def save_event(camera_id: str, object_class: str, confidence: float, frame_path: str, detected_at: str, metadata: Optional[str] = None):
    conn = _get_connection()
    cursor = conn.cursor()
    encrypted_metadata = None
    if metadata is not None and CRYPTO_KEY:
        from app.crypto.crypto_layer import encrypt_data
        encrypted_metadata = encrypt_data(_derive_aes_key(), metadata.encode('utf-8')).hex()
    else:
        encrypted_metadata = metadata

    cursor.execute(
        'INSERT INTO events (camera_id, object_class, confidence, frame_path, detected_at, metadata) VALUES (?, ?, ?, ?, ?, ?)',
        (camera_id, object_class, confidence, frame_path, detected_at, encrypted_metadata)
    )
    conn.commit()
    conn.close()


def _decrypt_metadata(raw_value: Optional[str]) -> Optional[dict]:
    if raw_value is None:
        return None
    if CRYPTO_KEY and raw_value:
        from app.crypto.crypto_layer import decrypt_data
        try:
            payload = bytes.fromhex(raw_value)
            decrypted = decrypt_data(_derive_aes_key(), payload)
            return json.loads(decrypted.decode('utf-8'))
        except Exception:
            return {'encrypted': True}
    return json.loads(raw_value) if raw_value else None


def search_events(object_class=None, camera_id=None, start_ts=None, end_ts=None, min_confidence=None):
    conn = _get_connection()
    cursor = conn.cursor()
    clauses = []
    params = []

    if object_class:
        clauses.append('object_class = ?')
        params.append(object_class)
    if camera_id:
        clauses.append('camera_id = ?')
        params.append(camera_id)
    if start_ts:
        clauses.append('detected_at >= ?')
        params.append(start_ts)
    if end_ts:
        clauses.append('detected_at <= ?')
        params.append(end_ts)
    if min_confidence is not None:
        clauses.append('confidence >= ?')
        params.append(min_confidence)

    query = 'SELECT * FROM events'
    if clauses:
        query += ' WHERE ' + ' AND '.join(clauses)
    query += ' ORDER BY detected_at DESC LIMIT 100'

    cursor.execute(query, params)
    rows = cursor.fetchall()
    events = []
    for row in rows:
        event = dict(row)
        event['metadata'] = _decrypt_metadata(event.get('metadata'))
        events.append(event)

    conn.close()
    return events


def get_event_counts():
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT object_class, COUNT(*) AS count FROM events GROUP BY object_class ORDER BY count DESC')
    rows = cursor.fetchall()
    conn.close()
    return {row['object_class']: row['count'] for row in rows}
