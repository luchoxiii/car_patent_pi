import sqlite3

QUEUE_DB = '/opt/vision_edge/data/queue.db'


def get_queue_connection():
    db_dir = os.path.dirname(QUEUE_DB)
    os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(QUEUE_DB)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_queue_db():
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute(
        'CREATE TABLE IF NOT EXISTS queue (id INTEGER PRIMARY KEY AUTOINCREMENT, camera_id TEXT NOT NULL, frame_path TEXT NOT NULL, captured_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT "pending", attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT)'
    )
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_queue_status ON queue(status, id)')
    conn.commit()
    conn.close()


def enqueue_frame(camera_id, frame_path, captured_at):
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO queue (camera_id, frame_path, captured_at, status) VALUES (?, ?, ?, ?)',
        (camera_id, frame_path, captured_at, 'pending')
    )
    conn.commit()
    conn.close()


def fetch_pending_event():
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM queue WHERE status = "pending" ORDER BY id LIMIT 1')
    row = cursor.fetchone()
    conn.close()
    return row


def mark_processing(event_id):
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE queue SET status = "processing" WHERE id = ?', (event_id,))
    conn.commit()
    conn.close()


def mark_done(event_id):
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE queue SET status = "done" WHERE id = ?', (event_id,))
    conn.commit()
    conn.close()


def mark_failed(event_id, error):
    conn = get_queue_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE queue SET status = "failed", attempts = attempts + 1, last_error = ? WHERE id = ?', (error, event_id))
    conn.commit()
    conn.close()
