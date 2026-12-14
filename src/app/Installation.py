import config

import sqlite3
import requests

def install_QuestionsDB(language="en"):
    
    base_url = "https://githubusercontent.com/LorenzoLs-code/WOP"

    # get qestion Language
    lang_response = requests.get(f"{base_url}/refs/heads/main/src/resources/lang/{language}.json", timeout=10)
    lang_response.raise_for_status()

    lang:dict[str, list[str]] = lang_response.json()

    # get question Index
    index_response = requests.get(f"{base_url}/refs/heads/main/src/resources/index.json", timeout=10)
    index_response.raise_for_status()

    index:dict[str, list[tuple[bool, bool]]] = lang_response.json()


    conn = sqlite3.connect(config.DB_PATH)
    cursor = conn.cursor()

    for category, infos in index.items():    
        # category examples: truth_hot, dare_classic

        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {category} (
                question TEXT,
                TowPlayer BOOL,
                compatible BOOL
            )
        """)

        for q_index, (TowPlayer, compatible) in enumerate(infos, start=0):
            cursor.execute(
                F"INSERT INTO {category} (question, TowPlayer, compatible) VALUES (?, ?, ?)",
                (lang[category][q_index], TowPlayer, compatible)
            )

        conn.commit()
        conn.close()
