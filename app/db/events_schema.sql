CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id TEXT NOT NULL,
    object_class TEXT NOT NULL,
    confidence REAL NOT NULL,
    frame_path TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    metadata TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_camera_class_date ON events(camera_id, object_class, detected_at);
