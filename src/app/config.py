import os
from kivy.utils import platform


_DB_PATH = "data.db"
if platform == "android":
    from kivy.app import App

    os.makedirs(App.get_running_app(), exist_ok=True)

    DB_PATH = os.path.join(App.get_running_app()._get_user_data_dir(), _DB_PATH)
else:
    DB_PATH = _DB_PATH