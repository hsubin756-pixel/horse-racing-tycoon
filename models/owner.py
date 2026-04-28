"""
owner.py — 마주(Owner) + 마사(Stable) 도메인 모델

마주는 게임의 플레이어 대리인이다.
직접 말을 몰지 않고 '자원 배분과 판단'만 한다.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Owner:
    """
    마주 — 게임 플레이어의 경제·명성 상태

    budget    : 운영 자금 (만엔). 주급·구매·치료비가 나가고 상금이 들어온다
    fame      : 명성 포인트. 높을수록 좋은 스태프·말을 스카우트 가능
    stable_name: 마사 이름 (브리딩 혈통 기록에 남는다)
    """
    owner_id:    str
    name:        str
    stable_name: str
    budget:      int   = 5_000    # 초기 자금 5,000만엔
    fame:        int   = 0

    # 보유 자산 ID 목록 (실제 객체는 GameState가 관리)
    horse_ids:   list[str] = field(default_factory=list)
    staff_ids:   list[str] = field(default_factory=list)

    # 역대 기록 (브리딩 서사의 기초 데이터)
    g1_wins:         int = 0
    total_earnings:  int = 0
    seasons_played:  int = 0

    def pay(self, amount: int, reason: str = "") -> bool:
        """지출. 잔액 부족이면 False 반환."""
        if self.budget < amount:
            return False
        self.budget -= amount
        return True

    def receive(self, amount: int, reason: str = "") -> None:
        """수입."""
        self.budget      += amount
        self.total_earnings += amount

    def add_fame(self, points: int) -> None:
        self.fame = max(0, self.fame + points)

    def fame_tier(self) -> str:
        """명성 등급 — 스카우트 가능한 스태프 풀에 영향"""
        if self.fame >= 500:  return "전설"
        if self.fame >= 200:  return "명문"
        if self.fame >= 80:   return "중견"
        if self.fame >= 20:   return "신인"
        return "무명"

    def weekly_expenses(self, horse_count: int, staff_salaries: int) -> int:
        """
        2주(1턴)당 고정 지출 계산.
        마방 유지비 = 말 한 마리당 30만엔/2주
        """
        stable_cost = horse_count * 30
        return stable_cost + staff_salaries
