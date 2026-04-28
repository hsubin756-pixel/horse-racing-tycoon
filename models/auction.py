"""
auction.py — 말 경매 (セリ) 시스템

실제 경마의 세리(競り)를 모티브로 한 말 구매 시스템.
혈통서와 마체만 공개 — 잠재력 수치는 숨겨진 상태.
유저는 정보의 불완전함 속에서 판단해야 한다.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

from models.enums import Temperament
from models.horse import Horse, Pedigree, Conformation


# ────────────────────────────────────────────
# 경매 출품마
# ────────────────────────────────────────────

@dataclass
class AuctionLot:
    """
    경매에 나온 말 한 마리.
    유저에게 공개되는 정보와 숨겨진 정보가 분리돼 있다.
    """
    lot_no:         int
    name:           str

    # ── 공개 정보 (혈통서·마체 검사) ──
    sire_name:      str
    dam_name:       str
    age:            int
    height_cm:      float
    weight_kg:      float
    temperament:    str     # 공개 (기성은 겉으로 드러남)
    best_surface:   str     # "잔디" / "더트"
    best_distance:  str     # "단거리" / "마일" / "중거리" / "장거리"
    sire_g1_wins:   int     # 부마 G1 우승 횟수 (공개)
    dam_record:     str     # 모마 전적 요약 (공개)

    # ── 숨겨진 정보 ──
    _horse: Horse           # 실제 말 객체

    # ── 경매 정보 ──
    starting_bid:   int     # 시작가 (만엔)
    estimated_value: int    # 추정가 (만엔) — 마켓 전문가 평가
    current_bid:    int     = 0
    sold:           bool    = False

    def public_info(self) -> str:
        """유저에게 보여줄 공개 정보 텍스트"""
        dist_kr = {"sprint":"단거리","mile":"마일",
                   "intermediate":"중거리","long":"장거리"}.get(
                       self.best_distance, self.best_distance)
        surf_kr = "잔디" if self.best_surface == "turf" else "더트"

        lines = [
            f"  {'─'*50}",
            f"  LOT {self.lot_no:02d}  {self.name}  ({self.age}세)",
            f"  {'─'*50}",
            f"  【혈통】 부: {self.sire_name} (G1 {self.sire_g1_wins}승)",
            f"          모: {self.dam_name}  전적: {self.dam_record}",
            f"  【마체】 체고 {self.height_cm:.0f}cm  마체중 {self.weight_kg:.0f}kg",
            f"  【기성】 {self.temperament}",
            f"  【적성】 {surf_kr} / {dist_kr} 계통",
            f"",
            f"  시작가: {self.starting_bid:,}만엔",
            f"  전문가 추정가: {self.estimated_value:,}만엔",
            f"",
        ]

        # 조교사 코멘트 힌트 (잠재력의 방향만 암시)
        ceiling = self.horse.pedigree.potential_ceiling
        if ceiling >= 0.85:
            hint = "「이 혈통에서 이 마체라면 클래식 유망주입니다.」"
        elif ceiling >= 0.75:
            hint = "「중상급 레이스를 노릴 수 있는 말입니다.」"
        elif ceiling >= 0.65:
            hint = "「꾸준한 조교로 충분히 활약할 수 있을 것입니다.」"
        else:
            hint = "「경험을 쌓기에 좋은 말입니다.」"

        lines.append(f"  조교사 의견: {hint}")
        return "\n".join(lines)

    @property
    def horse(self) -> Horse:
        return self._horse


# ────────────────────────────────────────────
# 경매 생성기
# ────────────────────────────────────────────

SIRE_POOL_AUCTION = [
    ("Deep Impact",    3, 0.80, 0.92),
    ("Orfevre",        2, 0.75, 0.88),
    ("Frankel",        3, 0.78, 0.90),
    ("Kitasan Black",  2, 0.70, 0.85),
    ("Epiphaneia",     1, 0.65, 0.82),
    ("Gold Ship",      1, 0.60, 0.78),
    ("Stay Gold",      0, 0.55, 0.75),
    ("Special Week",   1, 0.58, 0.76),
]

DAM_RECORDS = [
    "12전 4승 (G3 1승)",
    "8전 3승 (오픈 2승)",
    "15전 6승 (G2 1승)",
    "6전 1승",
    "10전 2승 (G3 출전)",
    "20전 7승 (G1 1착)",
]

FOAL_NAMES = [
    "Sakura Dream", "Thunder Road", "Silver Arrow",
    "Moon Shadow", "Rising Sun", "Crystal Clear",
    "Storm Chaser", "Golden Wings", "Iron Will",
    "Midnight Star", "Cherry Blossom", "Blue Flame",
    "Steel Heart", "Wild Fire", "Ocean Wave",
]


def generate_auction_lot(lot_no: int, budget_hint: int) -> AuctionLot:
    """
    예산 힌트에 맞는 말을 경매에 출품한다.
    고예산 → 강한 말 / 저예산 → 평범한 말
    """
    # 예산에 따라 부마 풀 조정
    if budget_hint >= 2000:
        sire_candidates = SIRE_POOL_AUCTION[:4]   # 명마 혈통
    elif budget_hint >= 1000:
        sire_candidates = SIRE_POOL_AUCTION[2:6]
    else:
        sire_candidates = SIRE_POOL_AUCTION[4:]   # 저렴한 혈통

    sire_name, g1_wins, ceil_lo, ceil_hi = random.choice(sire_candidates)
    potential = round(random.uniform(ceil_lo, ceil_hi), 2)

    dist_best = random.choice(["sprint", "mile", "intermediate", "long"])
    surf_best = random.choice(["turf", "dirt"])

    dist_apt = {
        k: round(random.uniform(0.4, 0.6) + (0.3 if k == dist_best else 0.0), 2)
        for k in ["sprint", "mile", "intermediate", "long"]
    }
    surf_apt = {
        "turf": round(random.uniform(0.5, 0.65) + (0.25 if surf_best == "turf" else 0), 2),
        "dirt": round(random.uniform(0.5, 0.65) + (0.25 if surf_best == "dirt" else 0), 2),
    }

    pedigree = Pedigree(
        sire_name=sire_name,
        dam_name=f"{random.choice(['Air','Moon','Star','Wind'])} Mare",
        surface_aptitude=surf_apt,
        distance_aptitude=dist_apt,
        potential_ceiling=potential,
        sire_g1_wins=g1_wins,
    )
    conf = Conformation(
        height=round(random.uniform(156, 164), 1),
        weight=round(random.uniform(430, 470), 1),
        stride_length=round(random.uniform(0.55, 0.90), 2),
        muscle_quality=round(random.uniform(0.55, 0.88), 2),
        bone_density=round(random.uniform(0.55, 0.85), 2),
    )
    temperament = random.choices(
        list(Temperament),
        weights=[20, 30, 15, 20, 15],
        k=1
    )[0]

    horse = Horse(
        name=random.choice(FOAL_NAMES) + f"_{lot_no}",
        age=1,
        pedigree=pedigree,
        conformation=conf,
        temperament=temperament,
    )
    horse.special_skills = []
    horse.inbreeding_penalty = 0.0

    # 가격 결정 (잠재력 기반 + 노이즈)
    base_price = int(potential * 2000)
    noise      = random.uniform(0.7, 1.4)
    estimated  = int(base_price * noise / 100) * 100
    starting   = int(estimated * 0.6 / 100) * 100

    dist_kr = {"sprint":"단거리","mile":"마일",
               "intermediate":"중거리","long":"장거리"}[dist_best]

    return AuctionLot(
        lot_no=lot_no,
        name=horse.name.split("_")[0],
        sire_name=sire_name,
        dam_name=pedigree.dam_name,
        age=1,
        height_cm=conf.height,
        weight_kg=conf.weight,
        temperament=temperament.value,
        best_surface=surf_best,
        best_distance=dist_best,
        sire_g1_wins=g1_wins,
        dam_record=random.choice(DAM_RECORDS),
        _horse=horse,
        starting_bid=max(100, starting),
        estimated_value=max(200, estimated),
    )


class AuctionSystem:
    """경매 시스템 — 게임 시작 시 or 시즌 사이에 개최"""

    def run_auction(
        self,
        budget: int,
        n_lots: int = 6,
    ) -> Optional[Horse]:
        """
        경매를 진행하고 구매한 말을 반환.
        구매하지 않으면 None.
        """
        lots = [generate_auction_lot(i+1, budget) for i in range(n_lots)]
        return lots, budget
