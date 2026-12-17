import config

import sqlite3
import requests

def update_QuestionsDB(language: str | None = None):
    base_url = "https://githubusercontent.com/LorenzoLs-code/WOP"
    
    conn = sqlite3.connect(config.DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS _metadata (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    cursor.execute("SELECT value FROM _metadata WHERE key = 'language'")
    row = cursor.fetchone()
    current_lang = row[0] if row else None

    target_lang = language if language else (current_lang if current_lang else "en")

    try:
        lang_response = requests.get(f"{base_url}/src/resources/lang/{target_lang}.json", timeout=10)
        lang_response.raise_for_status()
        lang_data: dict[str, list[str]] = lang_response.json()

        index_response = requests.get(f"{base_url}/src/resources/index.json", timeout=10)
        index_response.raise_for_status()
        index_data: dict[str, list[list[bool]]] = index_response.json()

    except requests.RequestException as e:
        conn.close()
        raise ConnectionError(f"Error downloadung data: {e}")

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != '_metadata' AND name != 'custom_questions'")
    existing_tables = [r[0] for r in cursor.fetchall()]

    for table in existing_tables:
        if table not in index_data:
            cursor.execute(f'DROP TABLE IF EXISTS "{table}"')

    for category, infos in index_data.items():
        if category not in lang_data:
            print(f"Warning: Category '{category}' isn't in {target_lang}.json.")
            continue
            
        cursor.execute(f'DROP TABLE IF EXISTS "{category}"')
        cursor.execute(f"""
            CREATE TABLE "{category}" (
                question TEXT,
                TowPlayer BOOL,
                compatible BOOL,
                cqid INTEGER
            )
        """)

        rows_to_insert = []
        for q_index, (tow_player, compatible) in enumerate(infos):
            if q_index < len(lang_data[category]):
                rows_to_insert.append((lang_data[category][q_index], tow_player, compatible))

        cursor.executemany(
            f'INSERT INTO {category} (question, TowPlayer, compatible) VALUES (?, ?, ?)',
            rows_to_insert
        )
        
    cursor.execute("""
        INSERT INTO _metadata (key, value) VALUES ('language', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
    """, (target_lang,))

    conn.commit()
    conn.close()
    print(f"Database updated !!! (language: {target_lang}).")
