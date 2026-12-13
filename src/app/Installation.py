import sqlite3
import requests

def install_QuestionsDB():
    base_url = "https://..."

    # get qestion Language
    lang_response = requests.get(f"{base_url}/...", timeout=10)
    lang_response.raise_for_status()
    lang = lang_response.json()

    # get question Index
    index_response = requests.get(f"{base_url}/...", timeout=10)
    index_response.raise_for_status()
    index = lang_response.json()

    for category, infos in index:
        for q_index, (TowPlayer, liking) in enumerate(infos):