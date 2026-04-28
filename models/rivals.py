"""
rivals.py — 라이벌 마주 + NPC 명마 시스템

라이벌 타입:
  명문파  — 항상 강한 말을 보유. 이기기 어렵지만 이겼을 때 의미가 크다.
  신흥파  — 플레이어와 비슷한 수준에서 출발. 같이 성장하는 라이벌.
  데이터파 — 분석형. 조건이 맞을 때만 출전. 방심하면 큰 코 다친다.
  감성파  — 인기 말을 가짐. 배당은 낮지만 팬이 많다.

각 라이벌의 명마는 이름이 있고, 레이스에 반복 등장해 서사를 만든다.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional


# ────────────────────────────────────────────
# 경주마 이름 풀 (일본식 영어 조합)
# ────────────────────────────────────────────

HORSE_NAMES = [
    # 자연/신화
    "Tenku no Tsubasa", "Arashi no Mae", "Hanabi Hime",
    "Morning Star",     "Black Thunder", "Steel Will",
    "Silver Arrow",     "Golden Wings",  "Rising Sun",
    "Crystal Storm",    "Ocean Dream",   "Midnight Fire",
    # 강인함
    "Iron Fist",        "Diamond Rush",  "Brave Knight",
    "Wild Tempest",     "Storm Chaser",  "Thunder Road",
    "Blazing Trail",    "Bold Horizon",  "Fierce Spirit",
    # 우아함
    "Cherry Blossom",   "Moon Shadow",   "Pearl Dancer",
    "Silk Ribbon",      "Gentle Breeze", "Starlit Night",
    "Azure Dream",      "White Comet",   "Silver Mist",
    # 전설적
    "Phantom King",     "Shadow Legend", "Eternal Flame",
    "Last Emperor",     "Crown Glory",   "Noble Warrior",
    "Sacred Heart",     "Divine Wind",   "Ancient Power",
    "Crimson Glory",    "Dark Crusader", "Blue Pharaoh",
    # 속도
    "Flash Gordon",     "Speed Demon",   "Lightning Bolt",
    "Sonic Boom",       "Turbo Charge",  "Rapid Fire",
    # 랜덤 조합용
    "Red Dawn",         "Blue Flame",    "Green Valley",
    "Gold Rush",        "Sky Dancer",    "Earth Shaker",
    "Wind Walker",      "Rain Maker",    "Sun Seeker",
    "Star Gazer",       "Deep Blue",     "High Noon",
]

_used_names: list[str] = []


def get_unique_horse_name() -> str:
    """중복 없는 말 이름 반환"""
    global _used_names
    available = [n for n in HORSE_NAMES if n not in _used_names]
    if not available:
        _used_names = []
        available = HORSE_NAMES[:]
    name = random.choice(available)
    _used_names.append(name)
    return name


@dataclass
class RivalHorse:
    name:       str
    owner_name: str
    base_speed: float          # 레이스 능력 기준
    temperament: str
    specialty:  str            # "turf_long" / "dirt_sprint" 등
    wins:       int   = 0
    races:      int   = 0
    is_retired: bool  = False
    is_legend:  bool  = False  # G1 3승 이상

    @property
    def win_rate(self) -> float:
        return self.wins / max(1, self.races)

    def race_score(self, distance_m: int, surface: str) -> float:
        """이 라이벌 말의 레이스 스코어 (경쟁마 생성용)"""
        score = self.base_speed
        if surface in self.specialty and "long" in self.specialty and distance_m >= 2200:
            score += 5.0
        if surface in self.specialty and "sprint" in self.specialty and distance_m <= 1400:
            score += 5.0
        noise = random.gauss(0, 3.0)
        return max(10.0, score + noise)


@dataclass
class RivalOwner:
    owner_id:   str
    name:       str
    stable:     str
    archetype:  str            # "명문" / "신흥" / "데이터" / "감성"
    horses:     list[RivalHorse] = field(default_factory=list)
    rivalry_level: int = 0     # 플레이어와의 라이벌 강도 (맞대결 누적)
    quote:      str  = ""      # 라이벌의 대사

    def active_horse(self) -> Optional[RivalHorse]:
        active = [h for h in self.horses if not h.is_retired]
        return active[0] if active else None

    def after_race(self, horse_name: str, pos: int) -> None:
        for h in self.horses:
            if h.name == horse_name:
                h.races += 1
                if pos == 1:
                    h.wins += 1
                    if h.wins >= 3:
                        h.is_legend = True


# ────────────────────────────────────────────
# 라이벌 풀
# ────────────────────────────────────────────

def create_rival_pool() -> list[RivalOwner]:
    """게임 시작 시 라이벌 마주 풀을 생성한다."""
    rivals = [

        RivalOwner(
            "r_meibun", "카이도 류세이", "카이도 스테이블", "명문",
            horses=[
                RivalHorse("Tenku no Tsubasa", "카이도 류세이",
                           88.0, "calm", "turf_long"),
                RivalHorse("Arashi no Mae",    "카이도 류세이",
                           82.0, "hot",  "turf_mile"),
            ],
            quote="우리 마사가 역대 최강입니다. 당신의 말이 우리를 이길 수 있겠소?",
        ),

        RivalOwner(
            "r_rookie", "하시모토 유이", "선라이즈 스테이블", "신흥",
            horses=[
                RivalHorse("Morning Star",    "하시모토 유이",
                           72.0, "brave", "turf_intermediate"),
            ],
            quote="저도 언젠가 G1을 꼭 잡겠습니다. 지금은 배우는 중이에요.",
        ),

        RivalOwner(
            "r_data", "오노 켄이치", "로직 스테이블", "데이터",
            horses=[
                RivalHorse("Algorithm",    "오노 켄이치",
                           79.0, "calm",  "dirt_mile"),
                RivalHorse("Cold Reason",  "오노 켄이치",
                           75.0, "calm",  "turf_sprint"),
            ],
            quote="데이터가 전부입니다. 감정으로 마필을 운영하는 마주는 반드시 실패합니다.",
        ),

        RivalOwner(
            "r_emotion", "미야자와 사쿠라", "하나 스테이블", "감성",
            horses=[
                RivalHorse("Hanabi Hime",  "미야자와 사쿠라",
                           76.0, "hot",   "turf_mile"),
            ],
            quote="저는 말이 좋아서 마주가 됐어요. 성적보다 말과의 인연이 소중합니다.",
        ),

        RivalOwner(
            "r_veteran", "구로다 타케시", "구로다 스테이블", "명문",
            horses=[
                RivalHorse("Black Thunder", "구로다 타케시",
                           85.0, "brave", "dirt_long"),
                RivalHorse("Steel Will",    "구로다 타케시",
                           80.0, "calm",  "turf_intermediate"),
            ],
            quote="30년을 버텨온 마주다. 쉽게 이기려 하지 마라.",
        ),
    ]
    return rivals


# ────────────────────────────────────────────
# 라이벌 관련 서사 생성
# ────────────────────────────────────────────

class RivalSystem:
    def __init__(self):
        self.rivals = create_rival_pool()
        self.encounter_log: list[dict] = []

    def get_rivals_for_race(
        self,
        grade: str,
        distance_m: int,
        surface: str,
        field_size: int,
    ) -> list[tuple[RivalHorse, RivalOwner]]:
        """
        레이스 등급에 맞는 라이벌 말을 선택한다.
        G1이면 명문 라이벌이 반드시 포함된다.
        """
        participants: list[tuple[RivalHorse, RivalOwner]] = []

        for owner in self.rivals:
            horse = owner.active_horse()
            if not horse:
                continue
            # 등급 필터 (G1엔 명문/베테랑만, 하위엔 모두)
            if grade == "g1" and owner.archetype not in ("명문", "데이터"):
                if random.random() > 0.3:
                    continue
            if grade in ("g2", "g3") and random.random() > 0.6:
                continue
            if grade in ("open", "maiden") and random.random() > 0.5:
                continue
            participants.append((horse, owner))

        return participants[:min(3, field_size - 1)]


    def generate_week_news(self, week: int, season: int,
                           calendar: list) -> list[str]:
        """
        이번 주 라이벌 레이스 결과 뉴스를 생성한다.
        주요 레이스가 있는 주에 라이벌 마주 뉴스를 1~2개 띄운다.
        """
        import random
        news = []

        # 이번 주에 G1/G2 레이스가 있으면 라이벌 뉴스 생성
        this_week_races = [r for r in calendar
                           if getattr(r,'week',0)==week
                           and hasattr(r,'grade')
                           and r.grade.value in ("g1","g2")]

        if not this_week_races or random.random() > 0.7:
            return news

        race = random.choice(this_week_races)
        rival_owner = random.choice(self.rivals)
        rival_horse = rival_owner.active_horse()
        if not rival_horse:
            return news

        # 라이벌 승패 결정 (30% 우승, 30% 입상, 40% 패배)
        roll = random.random()
        race_name = getattr(race, 'name', '레이스')

        if roll < 0.30:
            news.append(
                f"📰 {rival_owner.name}의 {rival_horse.name}이(가) "
                f"{race_name}을(를) 제패했습니다！"
            )
            rival_owner.fame = min(100, rival_owner.fame + 10)
        elif roll < 0.60:
            pos = random.choice([2,3])
            news.append(
                f"📰 {rival_owner.name}의 {rival_horse.name}이(가) "
                f"{race_name} {pos}착으로 입상했습니다."
            )
        else:
            news.append(
                f"📰 {race_name}: "
                f"{rival_horse.name}은 {random.randint(4,8)}착에 그쳤습니다."
            )

        # 추가 경마계 소식 (30% 확률)
        if random.random() < 0.3:
            extra_news = [
                f"🐴 {random.choice(self.rivals).name}이(가) 이번 시즌 새 말을 영입했습니다.",
                f"📊 이번 시즌 현재 리딩 마주는 {self.rivals[0].name}입니다.",
                f"🏆 {race_name} 우승 상금은 {getattr(race,'prize_base',1000):,}만엔입니다.",
            ]
            news.append(random.choice(extra_news))

        return news

    def record_encounter(
        self,
        player_horse: str,
        rival_horse: str,
        rival_owner: str,
        player_pos: int,
        rival_pos: int,
        race_name: str,
    ) -> Optional[str]:
        """
        라이벌 맞대결 기록 + 반응 메시지 생성.
        """
        self.encounter_log.append({
            "player": player_horse,
            "rival":  rival_horse,
            "owner":  rival_owner,
            "player_pos": player_pos,
            "rival_pos":  rival_pos,
            "race":   race_name,
        })

        # 라이벌 강도 상승
        for owner in self.rivals:
            if owner.name == rival_owner:
                owner.rivalry_level += 1
                break

        # 반응 메시지
        if player_pos < rival_pos:
            reactions = [
                f"  [{rival_owner}] \"{rival_horse}에게 졌다니... "
                f"다음엔 반드시 설욕하겠습니다.\"",
                f"  [{rival_owner}] 침묵. 그의 눈빛이 말합니다 — '다음엔 없다.'",
            ]
        elif player_pos > rival_pos:
            reactions = [
                f"  [{rival_owner}] \"{rival_horse}가 이겼습니다. "
                f"당신의 말도 훌륭했지만 오늘은 우리가 한 수 위였습니다.\"",
                f"  [{rival_owner}] 여유로운 미소. \"좋은 레이스였습니다.\"",
            ]
        else:
            reactions = [
                f"  [{rival_owner}] \"흥미롭군요. 다시 만납시다.\"",
            ]
        return random.choice(reactions)

    def rivalry_narrative(self, rival_owner_id: str) -> Optional[str]:
        """누적 라이벌 관계에 따른 서사 텍스트"""
        owner = next((o for o in self.rivals if o.owner_id == rival_owner_id), None)
        if not owner:
            return None
        lvl = owner.rivalry_level
        if lvl >= 5:
            return (f"  {owner.name}과(와)의 라이벌 관계가 깊어졌습니다. "
                    f"경마 팬들 사이에서 두 마사의 대결이 화제가 되고 있습니다.")
        if lvl >= 3:
            return f"  {owner.name}은(는) 이제 당신을 의식하고 있습니다."
        return None
