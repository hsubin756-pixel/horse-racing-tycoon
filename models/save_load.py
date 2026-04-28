"""
save_load.py — 게임 세이브/로드 시스템

저장 형식: JSON (사람이 읽을 수 있음)
저장 위치: saves/ 폴더
슬롯: 3개 (슬롯1~3)

저장 내용:
  - 말 (능력치·혈통·전적·기성·특수스킬)
  - 마주 (자금·명성·이름)
  - 조교사·관리사 정보
  - 현재 시즌·주차
  - G1 우승 수·삼관 여부
  - 마구 전체 말 목록
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import Optional, Any

SAVE_DIR = "saves"
SAVE_SLOTS = 3
SAVE_VERSION = "1.0"


def _ensure_dir():
    os.makedirs(SAVE_DIR, exist_ok=True)


def _slot_path(slot: int) -> str:
    return os.path.join(SAVE_DIR, f"slot{slot}.json")


# ────────────────────────────────────────────
# 직렬화 (객체 → dict)
# ────────────────────────────────────────────

def _serialize_horse(horse) -> dict:
    """Horse 객체 → dict"""
    return {
        "name":          horse.name,
        "age":           horse.age,
        "temperament":   horse.temperament.value,
        # 능력치
        "speed":         getattr(horse, '_speed',   getattr(horse, 'speed',   70.0)),
        "stamina":       getattr(horse, '_stamina', getattr(horse, 'stamina', 65.0)),
        "acceleration":  horse.acceleration,
        "guts":          horse._guts,
        # 컨디션
        "fitness":       horse.fitness,
        "fatigue":       horse.fatigue,
        "mental_state":  horse.mental_state,
        # 전적
        "race_count":    horse.race_count,
        "win_count":     horse.win_count,
        "earnings":      horse.earnings,
        "grade_wins":    getattr(horse, 'grade_wins', {}),
        # 혈통
        "pedigree": {
            "sire_name":         horse.pedigree.sire_name,
            "dam_name":          horse.pedigree.dam_name,
            "surface_aptitude":  horse.pedigree.surface_aptitude,
            "distance_aptitude": horse.pedigree.distance_aptitude,
            "potential_ceiling": horse.pedigree.potential_ceiling,
            "sire_g1_wins":      horse.pedigree.sire_g1_wins,
        },
        # 마체
        "conformation": {
            "height":        horse.conformation.height,
            "weight":        horse.conformation.weight,
            "stride_length": horse.conformation.stride_length,
            "muscle_quality":horse.conformation.muscle_quality,
            "bone_density":  horse.conformation.bone_density,
        },
        # 기타
        "special_skills":    getattr(horse, 'special_skills', []),
        "jockey_affinity":   getattr(horse, 'jockey_affinity', {}),
        # 기성 보너스
        "temp_train_mult":   getattr(horse, '_temp_train_mult',   1.0),
        "temp_fatigue_mult": getattr(horse, '_temp_fatigue_mult', 1.0),
        "temp_guts_bonus":   getattr(horse, '_temp_guts_bonus',   0.0),
    }


def _serialize_owner(owner) -> dict:
    return {
        "owner_id":   owner.owner_id,
        "name":       owner.name,
        "stable_name":owner.stable_name,
        "budget":     owner.budget,
        "fame":       owner.fame,
        "seasons_played": getattr(owner, 'seasons_played', 0),
    }


def _serialize_trainer(trainer) -> dict:
    return {
        "staff_id":    trainer.staff_id,
        "name":        trainer.name,
        "weekly_salary":trainer.weekly_salary,
        "reputation":  trainer.reputation,
        "true_skill":  getattr(trainer, 'true_skill', 0.7),
        "tier":        getattr(trainer, 'tier', 'B'),
        "specialty_surface":  getattr(trainer, 'specialty_surface',  None),
        "specialty_distance": getattr(trainer, 'specialty_distance', None),
        "conditioning_bonus": getattr(trainer, 'conditioning_bonus', 0.5),
        "eye_for_talent":     getattr(trainer, 'eye_for_talent',     0.5),
        "description":        getattr(trainer, 'description', ''),
    }


def _serialize_groom(groom) -> dict:
    return {
        "staff_id":           groom.staff_id,
        "name":               groom.name,
        "weekly_salary":      groom.weekly_salary,
        "reputation":         groom.reputation,
        "temperament_affinity": getattr(groom, 'temperament_affinity', []),
    }


def _serialize_jockeys(jockeys: dict) -> list:
    result = []
    for jid, j in jockeys.items():
        result.append({
            "staff_id":      j.staff_id,
            "name":          j.name,
            "weekly_salary": j.weekly_salary,
            "reputation":    j.reputation,
            "jockey_type":   j.jockey_type.value,
            "tier":          getattr(j, 'tier', 'C'),
            "preferred_pace":getattr(j, 'preferred_pace', 'mid'),
            "gate_skill":    getattr(j, 'gate_skill', 0.6),
            "pace_reading":  getattr(j, 'pace_reading', 0.6),
            "control_skill": getattr(j, 'control_skill', 0.6),
            "drive_power":   getattr(j, 'drive_power', 0.6),
            "whip_timing":   getattr(j, 'whip_timing', 0.6),
            "patience":      getattr(j, 'patience', 0.6),
            "positioning":   getattr(j, 'positioning', 0.6),
            "big_race_skill":getattr(j, 'big_race_skill', 0.6),
            "win_rate":      getattr(j, 'win_rate', 0.1),
            "is_rookie":     getattr(j, 'is_rookie', False),
            "description":   getattr(j, 'description', ''),
        })
    return result


# ────────────────────────────────────────────
# 역직렬화 (dict → 객체)
# ────────────────────────────────────────────

def _deserialize_horse(d: dict):
    from models.horse import Horse, Pedigree, Conformation
    from models.enums import Temperament

    pedigree = Pedigree(
        sire_name         = d["pedigree"]["sire_name"],
        dam_name          = d["pedigree"]["dam_name"],
        surface_aptitude  = d["pedigree"]["surface_aptitude"],
        distance_aptitude = d["pedigree"]["distance_aptitude"],
        potential_ceiling = d["pedigree"]["potential_ceiling"],
        sire_g1_wins      = d["pedigree"].get("sire_g1_wins", 0),
    )
    conf = Conformation(
        height        = d["conformation"]["height"],
        weight        = d["conformation"]["weight"],
        stride_length = d["conformation"]["stride_length"],
        muscle_quality= d["conformation"]["muscle_quality"],
        bone_density  = d["conformation"]["bone_density"],
    )
    temp = Temperament(d["temperament"])
    horse = Horse(d["name"], d["age"], pedigree, conf, temp)

    # 능력치 복원
    horse._speed        = d.get("speed",        70.0)
    horse._stamina      = d.get("stamina",       65.0)
    horse.acceleration  = d.get("acceleration",  60.0)
    horse._guts         = d.get("guts",          0.7)
    horse.fitness       = d.get("fitness",       80.0)
    horse.fatigue       = d.get("fatigue",       20.0)
    horse.mental_state  = d.get("mental_state",  70.0)
    horse.race_count    = d.get("race_count",    0)
    horse.win_count     = d.get("win_count",     0)
    horse.earnings      = d.get("earnings",      0)
    horse.grade_wins    = d.get("grade_wins",    {})
    horse.special_skills   = d.get("special_skills", [])
    horse.jockey_affinity  = d.get("jockey_affinity", {})

    # 기성 보너스 복원
    horse._temp_train_mult   = d.get("temp_train_mult",   1.0)
    horse._temp_fatigue_mult = d.get("temp_fatigue_mult", 1.0)
    horse._temp_guts_bonus   = d.get("temp_guts_bonus",   0.0)

    return horse


def _deserialize_owner(d: dict):
    from models.owner import Owner
    owner = Owner(d["owner_id"], d["name"], d["stable_name"],
                  budget=d["budget"])
    owner.fame = d.get("fame", 0)
    owner.seasons_played = d.get("seasons_played", 0)
    return owner


def _deserialize_trainer(d: dict):
    from models.staff import Trainer
    from models.enums import StaffRole
    trainer = Trainer.__new__(Trainer)
    trainer.staff_id       = d["staff_id"]
    trainer.name           = d["name"]
    trainer.role           = StaffRole.TRAINER
    trainer.weekly_salary  = d["weekly_salary"]
    trainer.reputation     = d["reputation"]
    trainer.true_skill     = d.get("true_skill", 0.7)
    trainer.tier           = d.get("tier", "B")
    trainer.specialty_surface  = d.get("specialty_surface")
    trainer.specialty_distance = d.get("specialty_distance")
    trainer.conditioning_bonus = d.get("conditioning_bonus", 0.5)
    trainer.eye_for_talent     = d.get("eye_for_talent", 0.5)
    trainer.description        = d.get("description", "")
    trainer.is_hired           = True
    trainer.seasons_with_player = 0
    return trainer


def _deserialize_groom(d: dict):
    from models.staff import Groom
    return Groom(d["staff_id"], d["name"], d["weekly_salary"],
                 d["reputation"], d.get("temperament_affinity", []))


def _deserialize_jockeys(jlist: list) -> dict:
    from models.staff import Jockey, JockeyType
    from models.enums import StaffRole
    result = {}
    for d in jlist:
        j = Jockey.__new__(Jockey)
        j.staff_id       = d["staff_id"]
        j.name           = d["name"]
        j.role           = StaffRole.JOCKEY
        j.weekly_salary  = d["weekly_salary"]
        j.reputation     = d["reputation"]
        j.jockey_type    = JockeyType(d["jockey_type"])
        j.tier           = d.get("tier", "C")
        j.preferred_pace = d.get("preferred_pace", "mid")
        j.gate_skill     = d.get("gate_skill",     0.6)
        j.pace_reading   = d.get("pace_reading",   0.6)
        j.control_skill  = d.get("control_skill",  0.6)
        j.drive_power    = d.get("drive_power",    0.6)
        j.whip_timing    = d.get("whip_timing",    0.6)
        j.patience       = d.get("patience",       0.6)
        j.positioning    = d.get("positioning",    0.6)
        j.big_race_skill = d.get("big_race_skill", 0.6)
        j._win_rate      = d.get("win_rate",       0.1)  # property 우회
        j.is_rookie      = d.get("is_rookie",      False)
        j.description    = d.get("description",    "")
        j.is_hired       = True
        j.rides_with_player = 0
        result[j.staff_id] = j
    return result


# ────────────────────────────────────────────
# 공개 API
# ────────────────────────────────────────────

def save_game(
    slot: int,
    horse, owner, trainer, groom, jockeys,
    tm, pop,
    g1_wins: int        = 0,
    triple_crown: bool  = False,
    classic_wins: dict  = None,
    season_races: int   = 0,
    season_wins:  int   = 0,
    season_prize: int   = 0,
    stable_horses: list = None,
) -> bool:
    """게임 상태를 슬롯에 저장. 성공 시 True."""
    _ensure_dir()
    try:
        data = {
            "version":      SAVE_VERSION,
            "saved_at":     datetime.now().strftime("%Y-%m-%d %H:%M"),
            "slot":         slot,
            # 핵심 상태
            "horse":        _serialize_horse(horse),
            "owner":        _serialize_owner(owner),
            "trainer":      _serialize_trainer(trainer),
            "groom":        _serialize_groom(groom),
            "jockeys":      _serialize_jockeys(jockeys),
            # 시즌 정보
            "current_season": tm.current_season,
            "current_week":   tm.current_week,
            # 게임 진행
            "g1_wins":      g1_wins,
            "triple_crown": triple_crown,
            "classic_wins": classic_wins or {},
            "season_races": season_races,
            "season_wins":  season_wins,
            "season_prize": season_prize,
            # 마구 전체 말
            "stable_horses": [_serialize_horse(h) for h in (stable_horses or [horse])],
        }
        with open(_slot_path(slot), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[저장 오류] {e}")
        return False


def load_game(slot: int) -> Optional[dict]:
    """슬롯에서 게임 상태 로드. 없으면 None."""
    path = _slot_path(slot)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        print(f"[로드 오류] {e}")
        return None


def restore_game(data: dict):
    """
    dict → 게임 객체들로 복원.
    반환: (horse, owner, trainer, groom, jockeys,
           season, week, g1_wins, triple_crown,
           classic_wins, stable_horses)
    """
    horse   = _deserialize_horse(data["horse"])
    owner   = _deserialize_owner(data["owner"])
    trainer = _deserialize_trainer(data["trainer"])
    groom   = _deserialize_groom(data["groom"])
    jockeys = _deserialize_jockeys(data["jockeys"])

    stable_horses = [_deserialize_horse(h) for h in data.get("stable_horses", [data["horse"]])]

    return (
        horse, owner, trainer, groom, jockeys,
        data.get("current_season", 1),
        data.get("current_week",   1),
        data.get("g1_wins",        0),
        data.get("triple_crown",   False),
        data.get("classic_wins",   {}),
        data.get("season_races",   0),
        data.get("season_wins",    0),
        data.get("season_prize",   0),
        stable_horses,
    )


def get_slot_info(slot: int) -> Optional[dict]:
    """슬롯 요약 정보 (저장 화면용)"""
    data = load_game(slot)
    if data is None:
        return None
    h = data["horse"]
    o = data["owner"]
    return {
        "saved_at":  data.get("saved_at", "?"),
        "horse":     h["name"],
        "age":       h["age"],
        "season":    data.get("current_season", 1),
        "week":      data.get("current_week",   1),
        "budget":    o["budget"],
        "g1_wins":   data.get("g1_wins", 0),
        "race_count":h.get("race_count", 0),
        "win_count": h.get("win_count",  0),
    }
