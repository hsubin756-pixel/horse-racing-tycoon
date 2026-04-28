"""
events.py — 랜덤 스토리 이벤트 시스템

이벤트 카테고리:
  HORSE   — 말의 성격·상태 이벤트 (훈련 거부, 특별한 움직임 등)
  STAFF   — 스태프 이탈·스카우트 제의
  MEDIA   — 미디어 노출, 팬 증가
  RIVAL   — 라이벌의 도발·행동
  WEATHER — 기상 이벤트 (레이스 당일 날씨)
  SPECIAL — 특별 이벤트 (전설적 순간)
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Callable


class EventCategory(Enum):
    HORSE   = "horse"
    STAFF   = "staff"
    MEDIA   = "media"
    RIVAL   = "rival"
    WEATHER = "weather"
    SPECIAL = "special"


@dataclass
class GameEvent:
    event_id:    str
    category:    EventCategory
    title:       str
    description: str
    choices:     list[dict]      # [{"label": "...", "effect": {...}}]
    # effect 예: {"budget": -100, "fame": +20, "fitness": -10}
    trigger_prob: float = 0.15   # 기본 발동 확률
    condition:    Optional[str] = None  # 발동 조건 설명


# ────────────────────────────────────────────
# 이벤트 라이브러리
# ────────────────────────────────────────────

HORSE_EVENTS = [
    GameEvent(
        "horse_refuse_training",
        EventCategory.HORSE,
        "훈련 거부",
        lambda h, s, g: (
            f"오늘 아침 {h}이(가) 조교장 앞에서 멈춰 서더니 꼼짝도 하지 않습니다. "
            f"{g}관리사가 달래보지만 쉽지 않아 보입니다."
        ),
        choices=[
            {"label": "무리하게 진행",
             "effect": {"fatigue": +15, "mental": -10, "note": "훈련은 강행했지만 말의 스트레스가 올랐습니다."}},
            {"label": "오늘은 쉬게 한다",
             "effect": {"fatigue": -5, "mental": +5, "note": "말에게 휴식을 줬습니다. 내일은 나아질 것입니다."}},
        ],
        trigger_prob=0.12,
        condition="temperament=hot or nervous",
    ),
    GameEvent(
        "horse_special_movement",
        EventCategory.HORSE,
        "심상치 않은 움직임",
        lambda h, s, g: (
            f"{s}조교사가 흥분한 표정으로 연락했습니다. "
            f"\"{h}의 오늘 갤럽이 심상치 않았습니다. "
            f"제가 이 일을 20년 했는데 이런 움직임은 처음 봤어요.\" "
            f"말의 잠재력이 드러나기 시작하는 걸까요?"
        ),
        choices=[
            {"label": "훈련을 강화한다",
             "effect": {"speed_bonus": +2, "fatigue": +10, "note": "한 단계 더 성장했습니다."}},
            {"label": "현 페이스를 유지한다",
             "effect": {"note": "차분하게 지켜봅니다. 좋은 흐름입니다."}},
        ],
        trigger_prob=0.08,
    ),
    GameEvent(
        "horse_injury_scare",
        EventCategory.HORSE,
        "부상 우려",
        lambda h, s, g: (
            f"{g}관리사가 걱정스러운 표정으로 보고합니다. "
            f"\"오늘 아침 {h}의 앞다리를 짚어보니 "
            f"평소보다 열감이 느껴집니다. "
            f"작은 신호지만 무시하기 어렵습니다.\""
        ),
        choices=[
            {"label": "즉시 수의사를 부른다 (-50만엔)",
             "effect": {"budget": -50, "injury_risk": -0.3, "note": "수의사의 처치로 부상을 예방했습니다."}},
            {"label": "좀 더 지켜본다",
             "effect": {"injury_risk": +0.2, "note": "지켜보기로 했습니다. 상태에 주의가 필요합니다."}},
        ],
        trigger_prob=0.10,
        condition="fatigue > 60",
    ),
    GameEvent(
        "horse_fan_letter",
        EventCategory.HORSE,
        "팬레터 도착",
        lambda h, s, g: (
            f"마사로 팬레터가 한 뭉치 도착했습니다. "
            f"\"{h}을(를) 처음 본 날부터 응원하고 있어요. "
            f"부탁드리니 꼭 G1에서 보여주세요!\" "
            f"팬들의 기대가 느껴집니다."
        ),
        choices=[
            {"label": "팬들에게 화답하겠다 (SNS 공개)",
             "effect": {"fame": +10, "popularity": +5, "note": "화제가 됐습니다."}},
            {"label": "조용히 받아두겠다",
             "effect": {"mental": +3, "note": "말도 이 기운을 느끼는 것 같습니다."}},
        ],
        trigger_prob=0.15,
    ),
    GameEvent(
        "horse_diet",
        EventCategory.HORSE,
        "체중 변화",
        lambda h, s, g: (
            f"{g}관리사가 보고합니다. "
            f"\"{h}의 마체중이 지난주보다 8kg 늘었습니다. "
            f"식욕이 좋다는 건 컨디션이 좋다는 뜻이지만 "
            f"너무 늘면 레이스에 영향을 줄 수 있습니다.\""
        ),
        choices=[
            {"label": "조사량을 조절한다",
             "effect": {"fitness": +5, "note": "적절한 마체중 관리."}},
            {"label": "그냥 둔다",
             "effect": {"fatigue": -5, "note": "자연스럽게 두기로 했습니다."}},
        ],
        trigger_prob=0.10,
    ),
]

STAFF_EVENTS = [
    GameEvent(
        "trainer_poached",
        EventCategory.STAFF,
        "조교사 스카우트 제의",
        lambda h, s, g: (
            f"명문 마사에서 {s}조교사에게 스카우트 제의가 들어왔습니다. "
            f"조교사가 당신에게 솔직하게 털어놓습니다. "
            f"\"사실 좋은 조건을 제시받았습니다. "
            f"하지만 {h}와의 여정을 포기하기가 쉽지 않습니다...\""
        ),
        choices=[
            {"label": "주급을 올려준다 (현재 +30만엔/주)",
             "effect": {"budget_weekly": -30, "staff_loyalty": +30,
                        "note": "조교사가 남기로 결정했습니다."}},
            {"label": "붙잡지 않는다",
             "effect": {"trainer_leave": True,
                        "note": "조교사가 떠났습니다. 새 조교사를 구해야 합니다."}},
        ],
        trigger_prob=0.08,
        condition="trainer.reputation > 0.70",
    ),
    GameEvent(
        "groom_bond",
        EventCategory.STAFF,
        "관리사와 말의 유대",
        lambda h, s, g: (
            f"오늘 조교 후 {g}관리사가 {h}의 등을 쓰다듬고 있었습니다. "
            f"평소 예민했던 {h}이(가) 눈을 감고 가만히 있습니다. "
            f"두 사람(?) 사이에 뭔가 통하는 게 있는 것 같습니다."
        ),
        choices=[
            {"label": "따뜻하게 지켜본다",
             "effect": {"bond": +0.15, "mental": +8,
                        "note": "유대감이 깊어졌습니다."}},
        ],
        trigger_prob=0.12,
    ),
    GameEvent(
        "jockey_injury",
        EventCategory.STAFF,
        "기수 부상",
        lambda h, s, g: (
            f"주전 기수가 다른 레이스에서 낙마해 부상을 입었습니다. "
            f"다음 레이스까지 복귀가 어려울 것 같습니다. "
            f"대체 기수를 찾아야 합니다."
        ),
        choices=[
            {"label": "다른 소속 기수를 배정한다",
             "effect": {"jockey_change": True,
                        "note": "새 기수로 레이스에 임합니다. 궁합이 낮을 수 있습니다."}},
            {"label": "레이스 출전을 다음으로 미룬다",
             "effect": {"note": "신중한 판단입니다."}},
        ],
        trigger_prob=0.07,
    ),
]

MEDIA_EVENTS = [
    GameEvent(
        "tv_feature",
        EventCategory.MEDIA,
        "TV 다큐멘터리 출연",
        lambda h, s, g: (
            f"경마 전문 채널에서 {h}의 스토리를 다큐멘터리로 제작하고 싶다는 "
            f"연락이 왔습니다. 촬영은 1주일 정도 걸린다고 합니다."
        ),
        choices=[
            {"label": "수락한다 (훈련 -1주)",
             "effect": {"fame": +30, "popularity": +15, "training_skip": 1,
                        "note": "방송 후 팬이 크게 늘었습니다."}},
            {"label": "거절한다 (훈련 우선)",
             "effect": {"note": "집중하기로 했습니다."}},
        ],
        trigger_prob=0.06,
        condition="race_count >= 3",
    ),
    GameEvent(
        "newspaper_article",
        EventCategory.MEDIA,
        "신문 기사",
        lambda h, s, g: (
            f"스포츠 신문에 {h}에 관한 기사가 실렸습니다. "
            f"\"주목의 신예, {h}. 혈통에서 느껴지는 범상치 않은 기운.\" "
            f"기사 덕분에 인기가 조금 올랐습니다."
        ),
        choices=[
            {"label": "확인했습니다",
             "effect": {"fame": +8, "popularity": +3, "note": ""}},
        ],
        trigger_prob=0.15,
    ),
    GameEvent(
        "sponsor_offer",
        EventCategory.MEDIA,
        "스폰서 제의",
        lambda h, s, g: (
            f"음료 회사에서 {h}의 마방에 로고를 붙이고 싶다고 연락이 왔습니다. "
            f"계약금 200만엔, 조건은 다음 시즌 G3 이상 출전이라고 합니다."
        ),
        choices=[
            {"label": "계약한다 (+200만엔)",
             "effect": {"budget": +200, "fame": +5,
                        "note": "스폰서 계약 완료. 다음 시즌 G3에 출전해야 합니다."}},
            {"label": "거절한다",
             "effect": {"note": "부담 없이 가기로 했습니다."}},
        ],
        trigger_prob=0.08,
        condition="fame >= 20",
    ),
]

RIVAL_EVENTS = [
    GameEvent(
        "rival_challenge",
        EventCategory.RIVAL,
        "라이벌의 도발",
        lambda h, s, g: (
            f"라이벌 마주가 인터뷰에서 이렇게 말했습니다. "
            f"\"솔직히 {h}은(는) 우리 말의 상대가 되지 않습니다. "
            f"다음에 직접 만나서 증명해 드리죠.\""
        ),
        choices=[
            {"label": "응수한다 (다음 레이스에서 상대한다)",
             "effect": {"mental": +10, "rival_encounter": True,
                        "note": "말도 투지가 올랐습니다."}},
            {"label": "무시한다",
             "effect": {"note": "흔들리지 않는 것이 최선입니다."}},
        ],
        trigger_prob=0.10,
    ),
    GameEvent(
        "rival_retired",
        EventCategory.RIVAL,
        "라이벌 은퇴",
        lambda h, s, g: (
            f"오랫동안 당신의 앞을 막아왔던 라이벌 마사의 명마가 은퇴를 선언했습니다. "
            f"수많은 명승부를 함께 만들어온 상대였습니다. "
            f"라이벌이 없어진 허전함이 밀려옵니다."
        ),
        choices=[
            {"label": "경의를 표한다",
             "effect": {"fame": +5, "note": "팬들이 당신의 스포츠맨십에 박수를 보냈습니다."}},
        ],
        trigger_prob=0.05,
        condition="rival_wins >= 2",
    ),
]

SPECIAL_EVENTS = [
    GameEvent(
        "legendary_race",
        EventCategory.SPECIAL,
        "전설적인 레이스",
        lambda h, s, g: (
            f"오늘 {h}의 레이스는 경마 역사에 남을 것입니다. "
            f"도주라는 큰 실수를 딛고 다시 스퍼트를 올려 역전한 그 장면을 "
            f"관중들은 평생 잊지 못할 것입니다."
        ),
        choices=[
            {"label": "이 순간을 기억하겠습니다",
             "effect": {"fame": +50, "guts_reveal": True,
                        "note": "이 레이스가 말의 전설이 됐습니다."}},
        ],
        trigger_prob=0.0,  # 수동 트리거
    ),
]

# ────────────────────────────────────────────
# 훈련 연동 이벤트 (신규)
# ────────────────────────────────────────────

TRAINING_EVENTS = [
    GameEvent(
        "breakthrough_gallop",
        EventCategory.HORSE,
        "조교 돌파",
        "오늘 갤럽 조교에서 {horse}가 평소와 다른 움직임을 보였습니다！ 조교사가 눈을 빛냈습니다.",
        choices=[
            {"label": "기대가 됩니다", "effect": {"speed_bonus": 1.5, "mental_state": 5}},
        ],
        trigger_prob=0.12,
        condition="fatigue <= 40",
    ),
    GameEvent(
        "jockey_chemistry",
        EventCategory.STAFF,
        "기수와의 케미",
        "{horse}와 기수가 합동 훈련에서 완벽한 호흡을 보였습니다。다음 레이스가 기대됩니다.",
        choices=[
            {"label": "좋은 신호입니다", "effect": {"jockey_affinity_all": 0.05, "mental_state": 8}},
        ],
        trigger_prob=0.10,
        condition="race_count >= 3",
    ),
    GameEvent(
        "rival_provocation",
        EventCategory.RIVAL,
        "라이벌의 도발",
        "라이벌 마주가 미디어에서 '{horse}는 아직 진짜 강자를 만나지 못했다'고 발언했습니다.",
        choices=[
            {"label": "무시한다",         "effect": {"mental_state": -3}},
            {"label": "레이스로 증명한다", "effect": {"mental_state": 10, "fame": 5}},
        ],
        trigger_prob=0.15,
        condition="fame >= 20",
    ),
    GameEvent(
        "fan_letter",
        EventCategory.MEDIA,
        "팬레터 도착",
        "{horse}를 응원하는 팬레터가 수백 통 쏟아졌습니다。말이 활기를 되찾은 것 같습니다.",
        choices=[
            {"label": "말에게 읽어준다", "effect": {"mental_state": 12, "popularity": 5}},
        ],
        trigger_prob=0.12,
        condition="fame >= 10",
    ),
    GameEvent(
        "injury_scare",
        EventCategory.HORSE,
        "부상 징후",
        "훈련 중 {horse}가 왼쪽 앞다리를 약간 절뚝였습니다。조교사가 걱정스럽게 지켜봤습니다.",
        choices=[
            {"label": "즉시 휴양시킨다",    "effect": {"fatigue": -20, "fitness": -5}},
            {"label": "가볍게 상태 확인한다", "effect": {"fatigue": -10, "injury_risk": 0.05}},
        ],
        trigger_prob=0.10,
        condition="fatigue > 60",
    ),
    GameEvent(
        "good_morning",
        EventCategory.HORSE,
        "컨디션 최고조",
        "오늘 아침 {horse}의 움직임이 예사롭지 않습니다。관리사 {groom}이 '오늘은 다르다'고 말합니다.",
        choices=[
            {"label": "훈련 강도를 높인다", "effect": {"speed_bonus": 2.0, "fatigue": 5}},
            {"label": "그대로 유지한다",    "effect": {"mental_state": 8,  "fitness": 5}},
        ],
        trigger_prob=0.10,
        condition="fatigue <= 30",
    ),
    GameEvent(
        "media_feature",
        EventCategory.MEDIA,
        "미디어 특집",
        "스포츠 신문이 {horse}를 차세대 스타로 특집 보도했습니다。구독자 반응이 뜨겁습니다.",
        choices=[
            {"label": "인터뷰에 응한다",  "effect": {"fame": 15, "mental_state": -3}},
            {"label": "조용히 훈련한다", "effect": {"fame": 5,  "mental_state": 5}},
        ],
        trigger_prob=0.08,
        condition="fame >= 30",
    ),
    GameEvent(
        "rival_appears",
        EventCategory.RIVAL,
        "강적 등장",
        "경마계에 강력한 신인마가 등장했습니다。관계자들은 '{horse}의 최대 라이벌이 될 것'이라고 말합니다.",
        choices=[
            {"label": "의식하지 않는다",   "effect": {"mental_state": 3}},
            {"label": "더 열심히 훈련한다", "effect": {"mental_state": 10, "fatigue": 5}},
        ],
        trigger_prob=0.10,
        condition="race_count >= 5",
    ),
    GameEvent(
        "trainer_advice",
        EventCategory.STAFF,
        "조교사의 특별 조언",
        "{trainer} 조교사가 {horse}의 약점을 발견하고 특별 프로그램을 제안했습니다.",
        choices=[
            {"label": "제안을 받아들인다", "effect": {"stamina_bonus": 2.0, "speed_bonus": 1.0}},
            {"label": "현재대로 유지한다", "effect": {}},
        ],
        trigger_prob=0.12,
        condition="trainer.reputation > 0.70",
    ),
    GameEvent(
        "big_race_pressure",
        EventCategory.HORSE,
        "대레이스 부담",
        "다음 G1 레이스를 앞두고 {horse}의 정신적 압박이 커 보입니다。마구가 조용합니다.",
        choices=[
            {"label": "특별 케어를 한다",   "effect": {"mental_state": 15, "fatigue": -10}},
            {"label": "평소대로 내버려둔다", "effect": {"mental_state": -5}},
        ],
        trigger_prob=0.15,
        condition="fame >= 40",
    ),
]

# 전체 이벤트에 추가
ALL_EVENTS = HORSE_EVENTS + STAFF_EVENTS + MEDIA_EVENTS + RIVAL_EVENTS + TRAINING_EVENTS


# ────────────────────────────────────────────
# 이벤트 엔진
# ────────────────────────────────────────────

class EventEngine:

    def __init__(self):
        self.fired: list[str] = []

    def check_events(
        self,
        horse_name:    str,
        trainer_name:  str,
        groom_name:    str,
        horse_fatigue: float,
        horse_race_count: int,
        owner_fame:    int,
        trainer_rep:   float,
        week:          int,
    ) -> Optional[GameEvent]:
        candidates = []
        for event in ALL_EVENTS:
            recent = [e for e in self.fired[-10:] if e == event.event_id]
            if len(recent) >= 2:
                continue
            cond = event.condition or ""
            if "fatigue > 60"            in cond and horse_fatigue   <= 60: continue
            if "fatigue <= 40"           in cond and horse_fatigue   >  40: continue
            if "fatigue <= 30"           in cond and horse_fatigue   >  30: continue
            if "trainer.reputation > 0.70" in cond and trainer_rep  <= 0.70: continue
            if "race_count >= 3"         in cond and horse_race_count < 3:  continue
            if "race_count >= 5"         in cond and horse_race_count < 5:  continue
            if "fame >= 10"              in cond and owner_fame      < 10:  continue
            if "fame >= 20"              in cond and owner_fame      < 20:  continue
            if "fame >= 30"              in cond and owner_fame      < 30:  continue
            if "fame >= 40"              in cond and owner_fame      < 40:  continue
            candidates.append(event)

        if not candidates:
            return None

        for event in random.sample(candidates, len(candidates)):
            if random.random() < event.trigger_prob:
                self.fired.append(event.event_id)
                return event
        return None

    def resolve_event(
        self, event: GameEvent, choice_idx: int,
        horse_name: str, trainer_name: str, groom_name: str
    ) -> dict:
        return event.choices[choice_idx]["effect"]

    def build_description(
        self, event: GameEvent,
        horse_name: str, trainer_name: str, groom_name: str
    ) -> str:
        desc = event.description
        if callable(desc):
            return desc(horse_name, trainer_name, groom_name)
        return (desc
                .replace("{horse}", horse_name)
                .replace("{trainer}", trainer_name)
                .replace("{groom}", groom_name))
