import os
from kivy.utils import platform

__version__ = "0.1"
APP_VERSION = __version__

_DB_PATH = "data.db"

if platform == "android":
    from android.storage import app_storage_path

    APP_DIR = app_storage_path()
    os.makedirs(APP_DIR, exist_ok=True)
    DB_PATH = os.path.join(APP_DIR, _DB_PATH)
else:
    APP_DIR = "."
    DB_PATH = _DB_PATH