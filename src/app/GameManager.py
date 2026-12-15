from __future__ import annotations

import config
import Installation

import sqlite3

from typing import Literal
import random

l_GenderOptions    = Literal["masculine", "female"]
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
        uncompatiblePlayers.append[Name]
        self.unCompatiblePlayers = uncompatiblePlayers

l_ChoiceOptions = Literal["truth", "dare"]
class Question:
    def __init__(self, choice: l_ChoiceOptions, category:str, index:int, question:str, players:list[str], TowPlayer:bool):
        self.choice = choice
        self.question, self.category, self.index, self.players, self.TowPlayer, self.compatible = question, category, index, players, TowPlayer

class GameSession:
    def __init__(self, players:list[Player], categorys:list[str], category_weights:list[int]):
        # category examples: classic, hot 
        self.players = players, categorys

        self.categorys, self.category_weights = categorys, category_weights

        self.db_conn   = sqlite3.connect(config.DB_PATH)
        self.db_cursor = self.db_conn.cursor()

        self.asked_questions:dict[str, dict[str, list[tuple[int, list[str]]]]]
        for p in players:
            self.asked_questions[p.Name] = {}
            for c in categorys:
                self.asked_questions[p.Name][c] = []


    @staticmethod    
    def checkCompability(playerA:Player, playerB:Player):
        if playerA.Name in playerB.unCompatiblePlayers: return False
        if playerB.Name in playerA.unCompatiblePlayers: return False

        return True

    def generateCategory(self):
        return random.choices(self.categorys, weights=self.category_weights, k=1)[0]
    
    def generateQuestion(self, category:setattr, choice: l_ChoiceOptions, player: Player):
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
                        TowPlayer=False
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
                TowPlayer=True
            )

    def saveQuestion(self, question:Question):
        entries = self.asked_questions[question.players[0]][question.category]

        value = list(next((v for k, v in entries if k == question.index), []))
        value.extend(question.players[1:])
         
        self.asked_questions[question.players[0]][question.category] = [
            (k, v) for k, v in entries
            if k != question.index
        ] + [(question.index, value)]




class Information:
    @staticmethod
    def getGenders():
        return l_GenderOptions

    @staticmethod
    def getSexualitys():
        return l_SexualityOptions
    
    @staticmethod
    def getCategorys() -> list[str]:
        conn   = sqlite3.connect(config.DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != '_metadata'")
        existing_tables = [r[0] for r in cursor.fetchall()]

        conn.close()
        categorys = {r.removeprefix("truth_").removeprefix("dare_") for r in existing_tables}
        return sorted(categorys)

class QuestionLanguage:
    @staticmethod
    def getOpteions() -> str:
        return ["en"]

    @staticmethod
    def updateLanguage(language: str | None = None):
        Installation.update_QuestionsDB(language)


        



