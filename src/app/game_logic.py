from __future__ import annotations

import config
import Installation
import sqlite3

from typing import Literal
import random

l_GenderOptions    = Literal["masculine", "feminine"]
l_SexualityOptions = Literal["heterosexual", "homosexual", "bisexual", "asexual"]

class Player:
    def __init__(
            self, 
            Name:str, 
            Gender:   l_GenderOptions, 
            Sexuality:l_SexualityOptions,

            uncompatiblePlayers:list[str]
        ):

        self.Name, self.Gender, self.Sexuality = Name, Gender, Sexuality
        uncompatiblePlayers.append(Name)
        self.unCompatiblePlayers = uncompatiblePlayers

l_ChoiceOptions = Literal["truth", "dare"]
class Question:
    def __init__(self, choice: l_ChoiceOptions, category:str, index:int, question:str, players:list[str], TowPlayer:bool, compatible:bool):
        self.choice = choice
        self.question = question
        self.category = category
        self.index = index
        self.players = players
        self.TowPlayer = TowPlayer
        self.compatible = compatible

class GameSession:
    def __init__(self, players:list[Player], categorys:list[str], category_weights:list[int]):
        # category examples: classic, hot 
        self.players = players

        self.categorys, self.category_weights = categorys, category_weights

        self.db_conn   = sqlite3.connect(config.DB_PATH)
        self.db_cursor = self.db_conn.cursor()

        self.asked_questions: dict[str, dict[str, list[tuple[int, list[str]]]]] = {}
        for p in players:
            self.asked_questions[p.Name] = {}
            for c in categorys:
                self.asked_questions[p.Name][c] = []

    @staticmethod    
    def checkCompability(playerA:Player, playerB:Player, checkOposite=True):
        if playerA.Name in playerB.unCompatiblePlayers: return False
        
        if playerA.Sexuality == "heterosexual":
            if playerB.Gender == playerA.Gender: return False
        elif playerA.Sexuality == "homosexual":
            if playerB.Gender != playerA.Gender: return False
        if playerA.Sexuality == "asexual": return False

        if checkOposite:
            return checkCompability(playerB, playerA, False)
        return True

    def generateCategory(self):
        return random.choices(self.categorys, weights=self.category_weights, k=1)[0]
    
    def generateQuestion(self, category: str, choice: l_ChoiceOptions, player: Player):
        while True:
            self.db_cursor.execute(
                f"SELECT COUNT(*) FROM {choice}_{category}"
            )
            questions = self.db_cursor.fetchone()[0]
            if questions == 0:
                continue
            question_index = random.randrange(questions)

            self.db_cursor.execute(
                f"""
                SELECT question, TowPlayer, compatible
                FROM {choice}_{category}
                LIMIT 1 OFFSET ?
                """,
                (question_index,)
            )

            entry = self.db_cursor.fetchone()
            if entry is None:
                continue
            question_text, tow_player, compatible = entry

            history = self.asked_questions.get(
                player.Name, {}
            ).get(category, [])

            # Single player question
            if not tow_player:
                if not any(q[0] == question_index for q in history):
                    return Question(
                        choice=choice,
                        category=category,
                        index=question_index,
                        question=question_text,
                        players=[player.Name],
                        TowPlayer=False,
                        compatible=compatible
                    )
                continue

            # Two player question
            old_partners = next((q[1] for q in history if q[0] == question_index), [])
            if compatible:
                candidates = [
                    p for p in self.players
                    if p.Name != player.Name
                    and self.checkCompability(player, p)
                    and p.Name not in old_partners
                ]
            else:
                # Without compatibility restriction,
                # every other player is a possible partner.
                candidates = [
                    p for p in self.players
                    if p.Name != player.Name
                    and p.Name not in old_partners
                ]
            if not candidates:
                continue
            random_player = random.choice(candidates)

            return Question(
                choice=choice,
                category=category,
                index=question_index,
                question=question_text.format(p=random_player.Name),
                players=[player.Name, random_player.Name],
                TowPlayer=True,
                compatible=compatible
            )

    def saveQuestion(self, question:Question):
        entries = self.asked_questions[question.players[0]][question.category]

        value = list(next((v for k, v in entries if k == question.index), []))
        value.extend(question.players[1:])
         
        self.asked_questions[question.players[0]][question.category] = [
            (k, v) for k, v in entries
            if k != question.index
        ] + [(question.index, value)]

    def end(self):
        self.db_conn.close()


class Information:
    @staticmethod
    def getGenders() -> list[str]:
        return ["masculine", "feminine"]

    @staticmethod
    def getSexualitys() -> list[str]:
        return ["heterosexual", "homosexual", "bisexual", "asexual"]
    
    @staticmethod
    def getCategorys() -> list[str]:
        conn   = sqlite3.connect(config.DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != '_metadata' AND name != 'custom_questions'")
        existing_tables = [r[0] for r in cursor.fetchall()]

        conn.close()
        categorys = {r.removeprefix("truth_").removeprefix("dare_") for r in existing_tables}
        return sorted(categorys)


class CustomQuestions:
    @staticmethod
    def getCustoms() -> dict[str, list[tuple[int, str, bool, bool]]]:
        with sqlite3.connect(config.DB_PATH) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS custom_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT,
                question TEXT,
                TowPlayer BOOL,
                compatible BOOL   
                )
            """)
            cursor.execute("SELECT id, category, question, TowPlayer, compatible FROM custom_questions ORDER BY id ASC")
            entrys = cursor.fetchall()

        custom_questions:dict[str, list[tuple[int, str, bool, bool]]] = {}
        for id, category, question, TowPlayer, compatible in entrys:
            custom_questions.setdefault(category, []).append((id, question, bool(TowPlayer), bool(compatible)))
        
        return custom_questions

    @staticmethod
    def createCustom(election:l_ChoiceOptions, category:str, question:str, TowPlayer:bool, compatible:bool):
        with sqlite3.connect(config.DB_PATH) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS custom_questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT,
                    question TEXT,
                    TowPlayer BOOL,
                    compatible BOOL
                )
            """)

            cursor.execute(
                """
                INSERT INTO custom_questions (category, question, TowPlayer, compatible)
                VALUES (?, ?, ?, ?)
                """,
                (f"{election}_{category}", question, TowPlayer, compatible)
            )
            new_id = cursor.lastrowid

            cursor.execute(
                f'INSERT INTO {election}_{category} (question, TowPlayer, compatible, cqid) VALUES (?, ?, ?, ?)',
                (question, TowPlayer, compatible, new_id)
            )

            return new_id

    @staticmethod
    def deleteCustom(ID:int):
        with sqlite3.connect(config.DB_PATH) as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT category FROM custom_questions WHERE id = ?", (ID,))
            row = cursor.fetchone()

            if row is None:
                return False

            category = row[0]

            cursor.execute("DELETE FROM custom_questions WHERE id = ?", (ID,))
            deleted = cursor.rowcount > 0

            cursor.execute(f"DELETE FROM {category} WHERE cqid = ?", (ID,))

            return deleted

    @staticmethod
    def _insertAllCustoms():
        """This func is ONLY for a on_start case"""
        customs = CustomQuestions.getCustoms()

        with sqlite3.connect(config.DB_PATH) as conn:
            cursor = conn.cursor()
            
            for category, c_questions in customs.items():
                for id, question, TowPlayer, compatible in c_questions:
                    cursor.execute(
                        f'INSERT INTO {category} (question, TowPlayer, compatible, cqid) VALUES (?, ?, ?, ?)',
                        (question, TowPlayer, compatible, id)
                    )

class QuestionLanguage:
    @staticmethod
    def getOptions() -> list[str]:
        return ["en"]

    @staticmethod
    def updateLanguage(language: str | None = None):
        Installation.update_QuestionsDB(language)
        CustomQuestions._insertAllCustoms()


def on_start():
    with sqlite3.connect(config.DB_PATH) as conn:
        cursor = conn.cursor()

        saved_version = cursor.execute("PRAGMA user_version").fetchone()[0]

        if saved_version == 0:
            Installation.update_QuestionsDB("en")
            
            cursor.execute(f"PRAGMA user_version = {config.APP_VERSION}")

        elif saved_version < config.APP_VERSION:
            Installation.update_QuestionsDB()
            CustomQuestions._insertAllCustoms()

            cursor.execute(f"PRAGMA user_version = {config.APP_VERSION}")

