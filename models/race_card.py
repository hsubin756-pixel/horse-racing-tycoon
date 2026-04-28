"""
race_card.py — 출마표 + 배당률 + 게이트 추첨 + 부담 중량

실제 경마의 레이스 카드를 구현한다.
"""

from __future__ import annotations

import random
import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RaceEntryCard:
    """출마표 한 행 — 말 한 마리의 레이스 정보"""
    gate_no:    int
    horse_name: str
    jockey:     str
    weight_kg:  float          # 부담 중량
    popularity: int            # 인기 순위 (배당 기준)
    odds:       float          # 배당률
    is_player:  bool  = False
    owner_name: str   = ""
    note:       str   = ""     # "◎ 본명마" / "○ 대항" 등


@dataclass
class RaceCard:
    race_name:  str
    grade:      str
    distance_m: int
    surface:    str
    entries:    list[RaceEntryCard] = field(default_factory=list)

    def player_entry(self) -> Optional[RaceEntryCard]:
        return next((e for e in self.entries if e.is_player), None)

    def display(self) -> str:
        """출마표 텍스트 렌더링"""
        lines = [
            f"\n  {'═'*58}",
            f"  🏇  {self.race_name}  ({self.grade.upper()})  "
            f"{self.distance_m}m  {'잔디' if self.surface=='turf' else '더트'}",
            f"  {'═'*58}",
            f"  {'번':>2}  {'말 이름':<16} {'기수':<12} "
            f"{'중량':>5}  {'인기':>4}  {'배당':>6}  비고",
            f"  {'─'*58}",
        ]
        for e in sorted(self.entries, key=lambda x: x.gate_no):
            marker = "▶ " if e.is_player else "  "
            pop_star = "★" * max(0, 4 - e.popularity) if e.popularity <= 4 else ""
            lines.append(
                f"  {marker}{e.gate_no:>2}  {e.horse_name:<16} "
                f"{e.jockey:<12} {e.weight_kg:>4.1f}kg  "
                f"{e.popularity:>2}인기  {e.odds:>5.1f}배  "
                f"{pop_star}{e.note}"
            )
        lines.append(f"  {'─'*58}")
        lines.append(f"  출전 {len(self.entries)}두")
        return "\n".join(lines)


# ────────────────────────────────────────────
# 레이스 카드 생성기
# ────────────────────────────────────────────

class RaceCardGenerator:

    # 등급별 부담 중량 기준
    WEIGHT_TABLE = {
        "g1":     58.0,
        "g2":     57.0,
        "g3":     56.0,
        "open":   55.0,
        "maiden": 54.0,
    }

    def generate(
        self,
        race_name: str,
        grade: str,
        distance_m: int,
        surface: str,
        player_horse: str,
        player_jockey: str,
        player_speed: float,
        rival_entries: list[dict],   # [{name, jockey, speed, owner}]
        field_size: int,
    ) -> RaceCard:
        """
        출마표 생성.
        1. 게이트 번호 추첨
        2. 부담 중량 계산
        3. 배당률 산출
        """
        base_weight = self.WEIGHT_TABLE.get(grade, 55.0)

        # 전체 출전마 목록 구성
        all_entries = [
            {"name": player_horse, "jockey": player_jockey,
             "speed": player_speed, "owner": "당신", "is_player": True}
        ] + rival_entries

        # 부족한 자리는 익명 경쟁마로 채움
        while len(all_entries) < field_size:
            i = len(all_entries)
            spd = random.uniform(60, 82)
            all_entries.append({
                "name": f"경쟁마{i+1:02d}", "jockey": f"기수{i+1}",
                "speed": spd, "owner": "", "is_player": False,
            })

        # 게이트 번호 추첨 (1~field_size 랜덤)
        gate_numbers = list(range(1, len(all_entries) + 1))
        random.shuffle(gate_numbers)

        # 속도 기반으로 인기 순위 결정
        sorted_by_speed = sorted(all_entries, key=lambda x: x["speed"], reverse=True)
        popularity_rank = {e["name"]: i+1 for i, e in enumerate(sorted_by_speed)}

        # 배당률 계산 (인기가 높을수록 낮은 배당)
        def calc_odds(pop: int, total: int) -> float:
            base = 1.0 + (pop / total) * 25.0
            noise = random.uniform(0.8, 1.2)
            return round(max(1.1, base * noise), 1)

        # 부담 중량 (상위 인기마는 +0.5~1.0kg)
        def calc_weight(pop: int) -> float:
            bonus = max(0.0, (4 - pop) * 0.5)
            return base_weight + bonus

        card = RaceCard(race_name, grade, distance_m, surface)
        for i, entry in enumerate(all_entries):
            pop  = popularity_rank[entry["name"]]
            note = ""
            if pop == 1:   note = "◎"
            elif pop == 2: note = "○"
            elif pop == 3: note = "▲"

            card.entries.append(RaceEntryCard(
                gate_no    = gate_numbers[i],
                horse_name = entry["name"],
                jockey     = entry["jockey"],
                weight_kg  = calc_weight(pop),
                popularity = pop,
                odds       = calc_odds(pop, len(all_entries)),
                is_player  = entry.get("is_player", False),
                owner_name = entry.get("owner", ""),
                note       = note,
            ))

        return card

    def player_gate_effect(self, gate_no: int,
                           distance_m: int) -> float:
        """
        게이트 번호가 레이스 스코어에 주는 보정.
        단거리: 안쪽 유리 / 장거리: 중간 유리
        """
        field_mid = 9  # 중간 기준
        if distance_m < 1600:
            # 단거리 — 안쪽일수록 유리
            return round((field_mid - gate_no) * 0.15, 2)
        elif distance_m >= 2400:
            # 장거리 — 중간이 유리
            return round(-abs(gate_no - field_mid) * 0.10, 2)
        else:
            return 0.0

    def weight_penalty(self, weight_kg: float, grade: str) -> float:
        """
        부담 중량 페널티.
        기준(54kg)보다 무거울수록 스코어 감소.
        """
        base = 54.0
        diff = weight_kg - base
        return round(-diff * 0.25, 2)
