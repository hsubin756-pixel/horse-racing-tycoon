"""
life_stage.py — 말의 나이별 인생 시스템

2세: 데뷔. 빠른 성장. 경기 수 제한.
3세: 클래식. 드라마 절정. 삼관 도전.
4세: 전성기. 시즌 종료마다 은퇴 여부 선택.
5세+: 노마. 효율 감소. 부상 리스크 상승.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional


# ────────────────────────────────────────────
# 나이별 파라미터
# ────────────────────────────────────────────

AGE_PARAMS: dict[int, dict] = {
    2: {
        "training_mult":    1.20,   # 훈련 효율 120%
        "injury_risk":      0.03,   # 부상 확률 3%
        "race_limit":       6,      # 시즌 최대 출전 수
        "fatigue_recovery": 1.20,   # 피로 회복 빠름
        "stage_label":      "데뷔 시즌",
        "flavor":           "이 말의 가능성은 아직 아무도 모릅니다.",
    },
    3: {
        "training_mult":    1.10,
        "injury_risk":      0.06,
        "race_limit":       10,
        "fatigue_recovery": 1.10,
        "stage_label":      "클래식 시즌",
        "flavor":           "이 시즌을 놓치면 클래식은 영원히 없습니다.",
    },
    4: {
        "training_mult":    1.00,
        "injury_risk":      0.08,
        "race_limit":       14,
        "fatigue_recovery": 1.00,
        "stage_label":      "전성기",
        "flavor":           "성숙한 힘이 이제야 발휘되기 시작합니다.",
    },
    5: {
        "training_mult":    0.85,
        "injury_risk":      0.12,
        "race_limit":       12,
        "fatigue_recovery": 0.90,
        "stage_label":      "베테랑",
        "flavor":           "경험이 실력을 보완합니다. 그러나 시간은 흐릅니다.",
    },
    6: {
        "training_mult":    0.70,
        "injury_risk":      0.16,
        "race_limit":       10,
        "fatigue_recovery": 0.80,
        "stage_label":      "노마",
        "flavor":           "전성기는 지났습니다. 그러나 이 말에겐 아직 이야기가 남아 있습니다.",
    },
    7: {
        "training_mult":    0.55,
        "injury_risk":      0.22,
        "race_limit":       8,
        "fatigue_recovery": 0.70,
        "stage_label":      "전설의 노마",
        "flavor":           "7세. 이 나이까지 달리는 말은 거의 없습니다. 전설이 되고 있습니다.",
    },
}

def get_age_params(age: int) -> dict:
    """나이에 맞는 파라미터 반환 (7세 이상은 7세 기준)"""
    return AGE_PARAMS.get(age, AGE_PARAMS[7])


# ────────────────────────────────────────────
# 나이별 특별 이벤트 풀
# ────────────────────────────────────────────

DEBUT_EVENTS = [
    {
        "title":   "첫 조교 인상",
        "desc":    "오늘 조교에서 이 말이 범상치 않은 움직임을 보였습니다.",
        "effect":  {"mental_state": +5, "fitness": +3},
        "flavor":  "조교사가 눈을 빛냈습니다.",
    },
    {
        "title":   "기수와의 첫 만남",
        "desc":    "기수가 말 등에 처음 올라탄 날, 둘 사이에 무언가 통하는 것이 있었습니다.",
        "effect":  {"jockey_affinity": +0.05},
        "flavor":  "이 조합이 어디까지 갈 수 있을지 기대됩니다.",
    },
    {
        "title":   "2세 라이벌 등장",
        "desc":    "같은 세대에 강력한 라이벌이 나타났습니다. 언젠가 반드시 대결하게 될 것입니다.",
        "effect":  {"mental_state": +8},
        "flavor":  "라이벌이 있어야 진짜 강해집니다.",
    },
    {
        "title":   "비 오는 날의 훈련",
        "desc":    "예상치 못한 빗속 훈련. 이 말은 흔들리지 않았습니다.",
        "effect":  {"mental_state": +10},
        "flavor":  "악조건에서 강한 말은 레이스에서도 강합니다.",
    },
]

CLASSIC_EVENTS = [
    {
        "title":   "클래식 전야",
        "desc":    "삼관 첫 레이스를 앞두고 마구가 조용합니다. 이 말도, 기수도, 마주도.",
        "effect":  {"mental_state": +5},
        "flavor":  "침묵 속에 드라마가 시작됩니다.",
    },
    {
        "title":   "숙명의 라이벌",
        "desc":    "언론에서 이 말과 라이벌의 대결을 '세기의 대결'로 부르기 시작했습니다.",
        "effect":  {"mental_state": +12, "popularity": +8},
        "flavor":  "라이벌이 있어야 전설이 됩니다.",
    },
    {
        "title":   "클래식 트라이얼 우승",
        "desc":    "트라이얼에서 압도적인 우승. 클래식 본선이 기대됩니다.",
        "effect":  {"mental_state": +15, "popularity": +10},
        "flavor":  "이제 이 말의 이름을 모르는 사람이 없습니다.",
    },
    {
        "title":   "삼관 도전의 압박",
        "desc":    "삼관 도전이 화제가 되면서 말의 주변이 소란스러워졌습니다.",
        "effect":  {"mental_state": -8, "fatigue": +5},
        "flavor":  "관심이 때로는 짐이 됩니다.",
    },
]

PRIME_EVENTS = [
    {
        "title":   "전성기의 확신",
        "desc":    "레이스 전날 밤, 조교사가 조용히 말했습니다. '이 말은 지금이 진짜다.'",
        "effect":  {"base_speed_bonus": +1.5, "mental_state": +10},
        "flavor":  "전성기는 한 번입니다. 지금입니다.",
    },
    {
        "title":   "해외 원정 제안",
        "desc":    "해외 레이스팀으로부터 원정 제안이 왔습니다.",
        "effect":  {"popularity": +15, "fame": +10},
        "flavor":  "이 말의 이름이 해외에도 알려졌습니다.",
    },
    {
        "title":   "시대의 최강 대결",
        "desc":    "이 시대 최강의 말들이 한 레이스에 모였습니다.",
        "effect":  {"mental_state": +8},
        "flavor":  "역사는 이런 순간에 만들어집니다.",
    },
]

VETERAN_EVENTS = [
    {
        "title":   "노마의 기적",
        "desc":    "나이에도 불구하고 이 말의 눈빛은 여전히 청명합니다.",
        "effect":  {"mental_state": +15, "popularity": +12},
        "flavor":  "노마라고 얕보지 마십시오.",
    },
    {
        "title":   "팬들의 염원",
        "desc":    "관중석에서 이 말의 이름을 부르는 목소리가 끊이지 않습니다.",
        "effect":  {"mental_state": +20, "popularity": +15},
        "flavor":  "팬의 사랑이 이 말을 달리게 합니다.",
    },
    {
        "title":   "체력의 한계",
        "desc":    "조교사가 걱정스러운 표정으로 말합니다. '슬슬 한계가 보입니다.'",
        "effect":  {"fatigue": +15, "injury_risk_bonus": +0.05},
        "flavor":  "언젠가는 끝이 옵니다. 그 날이 가까워지고 있습니다.",
    },
    {
        "title":   "마지막 전성기",
        "desc":    "믿기 어렵게도 이 노마는 여전히 성장하고 있습니다.",
        "effect":  {"base_speed_bonus": +2.0, "mental_state": +15},
        "flavor":  "나이는 숫자일 뿐입니다.",
    },
    {
        "title":   "은퇴의 계절",
        "desc":    "목장에서 연락이 왔습니다. '이제 쉬게 해주시는 것이 어떨까요.'",
        "effect":  {"mental_state": -10},
        "flavor":  "결단의 시간이 다가오고 있습니다.",
    },
]


def get_age_event(age: int) -> Optional[dict]:
    """나이에 맞는 랜덤 이벤트 반환"""
    if age == 2 and random.random() < 0.35:
        return random.choice(DEBUT_EVENTS)
    elif age == 3 and random.random() < 0.40:
        return random.choice(CLASSIC_EVENTS)
    elif age == 4 and random.random() < 0.30:
        return random.choice(PRIME_EVENTS)
    elif age >= 5 and random.random() < 0.45:
        return random.choice(VETERAN_EVENTS)
    return None


# ────────────────────────────────────────────
# 부상 시스템
# ────────────────────────────────────────────

INJURY_TYPES = [
    {
        "name":       "경미한 부상",
        "severity":   "minor",
        "prob_weight": 60,
        "effect":     {"fatigue": +25, "fitness": -15},
        "recovery_weeks": 2,
        "desc":       "가벼운 근육 염좌. 2주 휴양이 필요합니다.",
        "retire":     False,
    },
    {
        "name":       "중증 부상",
        "severity":   "major",
        "prob_weight": 30,
        "effect":     {"fatigue": +40, "fitness": -30, "base_speed": -2.0},
        "recovery_weeks": 6,
        "desc":       "인대 손상. 장기 휴양이 필요합니다. 전성기 이전 실력 회복이 어렵습니다.",
        "retire":     False,
    },
    {
        "name":       "골절",
        "severity":   "fatal",
        "prob_weight": 10,
        "effect":     {},
        "recovery_weeks": 0,
        "desc":       "골절로 더 이상 출전이 불가능합니다. 은퇴가 불가피합니다.",
        "retire":     True,
    },
]


def roll_injury(age: int, bone_density: float, extra_risk: float = 0.0) -> Optional[dict]:
    """
    부상 판정.
    연령·골밀도·추가 리스크를 반영.
    반환: 부상 dict or None
    """
    params    = get_age_params(age)
    base_risk = params["injury_risk"] + extra_risk
    density_mod = max(0, 0.85 - bone_density) * 0.3   # 골밀도 낮을수록 위험

    total_risk = base_risk + density_mod
    if random.random() > total_risk:
        return None

    # 부상 종류 선택 (확률 가중치)
    weights  = [i["prob_weight"] for i in INJURY_TYPES]
    injury   = random.choices(INJURY_TYPES, weights=weights, k=1)[0]
    return injury


# ────────────────────────────────────────────
# 종마 은퇴 화면 데이터
# ────────────────────────────────────────────

def get_stallion_value(horse, g1_wins: int, triple_crown: bool) -> dict:
    """종마로서의 가치 계산"""
    base = 500
    g1_bonus   = g1_wins * 300
    triple_bonus = 1500 if triple_crown else 0
    earn_bonus = min(2000, horse.earnings // 10)

    total = base + g1_bonus + triple_bonus + earn_bonus
    return {
        "stud_fee":    total,          # 교배료 (만엔)
        "tier":        "S" if total >= 3000 else ("A" if total >= 1500 else "B"),
        "description": (
            f"G1 {g1_wins}승" +
            (" + 삼관왕" if triple_crown else "") +
            f" | 총 상금 {horse.earnings:,}만엔"
        ),
    }


STALLION_SPEECHES = [
    "수고했습니다. 이제 네 피가 다음 세대를 만들 것입니다.",
    "달리는 것을 그만하는 날, 진짜 전설이 시작됩니다.",
    "경주마로서의 삶이 끝났습니다. 이제 아버지의 삶이 시작됩니다.",
    "이 말의 혈통은 영원히 이어집니다.",
]
