import os
import sys
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))


def check_disk_space(path='/opt/vision_edge'):
    total, used, free = shutil.disk_usage(path)
    return {
        'total': total,
        'used': used,
        'free': free,
        'percent_used': used / total * 100
    }


def check():
    return {
        'disk': check_disk_space(),
        'status': 'ok'
    }


if __name__ == '__main__':
    print(check())
