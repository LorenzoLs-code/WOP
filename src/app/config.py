import os
from kivy.utils import platform


__version__ = "0.1"

APP_VERSION = __version__


_DB_PATH = "data.db"

if platform == "android":
    from kivy.app import App

    APP_DIR = App.get_running_app()._get_user_data_dir()

    os.makedirs(APP_DIR, exist_ok=True)
    DB_PATH = os.path.join(APP_DIR._get_user_data_dir(), _DB_PATH)
else:
    APP_DIR = "."

    DB_PATH = _DB_PATH