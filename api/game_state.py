"""
api/game_state.py — 게임 상태 관리

설계 원칙:
  지금은 JSON 파일 기반 단일 세션.
  인터페이스(GameStateManager)를 추상화해 두어
  나중에 Redis/PostgreSQL로 교체 시 구현체만 바꾸면 된다.

  → 면접 어필: "확장성을 고려한 설계입니다.
    현재는 파일 기반이지만 인터페이스는 캐시/DB와 동일합니다."
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Optional

from models.enums import Temperament, TrainingType
from models.horse import Horse, Pedigree, Conformation
from models.staff import Trainer, Groom, Jockey, JockeyType
from models.owner import Owner
from models.race import Race
from models.turn_manager import TurnManager, PlayerAction, WeeklyReport
from models.popularity import PopularityManager
from models.classic_calendar import MilestoneTracker, RACE_CALENDAR
from models.enums import RaceGrade, SurfaceType

STATE_PATH = Path(__file__).parent.parent / "data" / "game_state.json"


# ────────────────────────────────────────────
# 게임 초기화 헬퍼
# ────────────────────────────────────────────

def _make_starter_horse() -> Horse:
    """시작 말 — 중간 잠재력, HOT 기성으로 드라마 보장"""
    pedigree = Pedigree(
        sire_name="Deep Impact", dam_name="Air Groove",
        surface_aptitude={"turf": 0.82, "dirt": 0.45},
        distance_aptitude={
            "sprint": 0.58, "mile": 0.78,
            "intermediate": 0.88, "long": 0.65
        },
        potential_ceiling=0.80,
        sire_g1_wins=2,
    )
    conf = Conformation(160.0, 452.0, 0.76, 0.72, 0.70)
    horse = Horse("SakuraDream", 2, pedigree, conf, Temperament.HOT)
    horse.special_skills      = []
    horse.inbreeding_penalty  = 0.0
    return horse


def _make_starter_staff() -> tuple[Trainer, Groom, dict]:
    trainer = Trainer("tr1", "Yamamoto Kenji", 80, 0.72,
                      "turf", "intermediate")
    groom   = Groom("gr1", "Tanaka Yuki", 40, 0.65, ["hot", "nervous"])
    jockeys = {
        "j_ctrl": Jockey("j_ctrl", "Ikezoe (제어형)", 65, 0.70,
                         JockeyType.CONTROLLER, "back"),
        "j_push": Jockey("j_push", "Takeuchi (강완형)", 60, 0.68,
                         JockeyType.PUSHER, "back"),
        "j_tact": Jockey("j_tact", "Matsuda (전술형)", 55, 0.66,
                         JockeyType.TACTICIAN, "mid"),
    }
    return trainer, groom, jockeys


# ────────────────────────────────────────────
# 게임 상태 컨테이너
# ────────────────────────────────────────────

class GameState:
    """
    한 게임 세션의 전체 상태.
    TurnManager + PopularityManager + MilestoneTracker 를 묶는다.
    """

    def __init__(self):
        self.horse:       Horse             = _make_starter_horse()
        self.owner:       Owner             = Owner(
            "player", "Player", "Sakura Stable", budget=5_000
        )
        trainer, groom, jockeys            = _make_starter_staff()
        self.trainer:     Trainer           = trainer
        self.groom:       Groom             = groom
        self.jockeys:     dict[str, Jockey] = jockeys
        self.popularity:  PopularityManager = PopularityManager(
            self.horse.name, charisma=round(random.uniform(0.3, 0.85), 3)
        )
        self.milestones:  MilestoneTracker  = MilestoneTracker()
        self.race_history: list[dict]       = []

        # TurnManager
        self.tm = TurnManager(
            self.horse, self.trainer, self.groom,
            self.owner, self.jockeys,
            race_calendar=self._build_calendar(),
        )

    def _build_calendar(self) -> list[Race]:
        """classic_calendar의 정의를 Race 객체로 변환"""
        from models.classic_calendar import RACE_CALENDAR as CAL
        races = []
        for r in CAL:
            races.append(Race(
                race_id=r.race_id, name=r.name,
                grade=r.grade, surface=r.surface,
                distance_m=r.distance_m, field_size=r.field_size,
                age_min=r.min_age,
                age_max=r.max_age,
                is_classic=r.is_classic,
            ))
        return races

    def get_report(self) -> WeeklyReport:
        self.tm.current_week   = self.tm.current_week
        self.tm.current_season = self.tm.current_season
        return self.tm.generate_report()

    def advance(self, action: PlayerAction) -> dict:
        result  = self.tm.advance_turn(action)

        # 근성 드러남 연동
        guts_narrative = None
        if result.race_result and result.race_result.get("incidents"):
            for inc_text in result.race_result["incidents"]:
                if "도주" in inc_text and result.race_result.get("finish_pos", 99) <= 3:
                    guts_info = self.horse.reveal_guts("runaway_comeback")
                    guts_narrative = guts_info["narrative"]
                    break

        # 마일스톤 체크
        new_milestones = self._check_milestones(result)

        # 인기 업데이트
        if result.race_result:
            rr = result.race_result
            self.popularity.update_after_race(
                race_name=rr.get("race_name", ""),
                grade="open",
                finish_pos=rr.get("finish_pos", 99),
                field_size=rr.get("field_size", 12),
                had_incident=bool(rr.get("incidents")),
                margin=2.0,
                week=self.tm.current_week,
                season=self.tm.current_season,
                owner_fame=self.owner.fame,
            )

        return {
            "turn_result":      result,
            "guts_narrative":   guts_narrative,
            "new_milestones":   new_milestones,
            "popularity_label": self.popularity.popularity_label(),
        }

    def _check_milestones(self, result) -> list[dict]:
        achieved = []
        w        = self.tm.current_week

        if self.horse.win_count >= 1:
            m = self.milestones.check_and_achieve("first_win", w)
            if m:
                achieved.append({"name": m.name, "reward": m.reward})
                self.owner.receive(m.reward.get("budget", 0))
                self.owner.add_fame(m.reward.get("fame", 0))

        if result.race_result and result.race_result.get("finish_pos") == 1:
            grade = result.race_result.get("grade", "")
            if grade in ("g3", "g2", "g1"):
                m = self.milestones.check_and_achieve("g3_win", w)
                if m:
                    achieved.append({"name": m.name, "reward": m.reward})
                    self.owner.receive(m.reward.get("budget", 0))

        return achieved

    def jockey_list(self) -> list[dict]:
        return [
            {
                "jockey_id":   jid,
                "name":        j.name,
                "type":        j.jockey_type.value,
                "type_label":  j.type_label(),
                "win_rate":    f"{j.win_rate*100:.1f}%",
                "rides":       j.career_rides,
            }
            for jid, j in self.jockeys.items()
        ]


# ────────────────────────────────────────────
# 싱글톤 + 간단한 저장/복원
# (지금은 메모리 기반, 실제 배포 시 Redis로 교체 가능)
# ────────────────────────────────────────────

_game_state: Optional[GameState] = None


def get_game_state() -> GameState:
    global _game_state
    if _game_state is None:
        _game_state = GameState()
    return _game_state


def reset_game_state() -> GameState:
    global _game_state
    _game_state = GameState()
    return _game_state
