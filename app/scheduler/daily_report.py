import os
import sys
import sqlite3
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(dotenv_path=ROOT_DIR / '.env')

DB_PATH = '/opt/vision_edge/data/events.db'


def generate_report():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT object_class, COUNT(*) AS count FROM events GROUP BY object_class ORDER BY count DESC')
    rows = cursor.fetchall()
    conn.close()
    report = {
        'generated_at': datetime.utcnow().isoformat(),
        'summary': [{'object_class': row[0], 'count': row[1]} for row in rows]
    }
    print(report)
    return report


if __name__ == '__main__':
    generate_report()
