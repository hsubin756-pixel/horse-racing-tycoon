"""
breeding.py — 브리딩 시스템 (전면 개정)

핵심 설계:
  1. 우성/열성 유전 가중치
       스피드      → 부계 60%  / 모계 40%
       기성        → 모계 70%  / 부계 30%  ← 어미의 성격이 지배적
       거리 적성   → 부계 70%  / 모계 30%

  2. 성적 기반 잠재력 보너스
       부마 G1 우승 1회  → potential_ceiling +0.04
       부마 3관왕        → +0.08 추가
       모마 G1 우승 1회  → +0.02

  3. Wright 근친교배 계수 (F)
       F = Σ (0.5)^(L1 + L2 + 1)
       F ≥ 0.125  → 부상 +10%, 기성 불안정 +15%
       F ≥ 0.25   → potential_ceiling -0.10

  4. 특수 스킬 유전
       부마 스킬: 40% / 모마 스킬: 35%
       양쪽 동일 스킬 → 강화(+) 버전으로 승급
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Optional

from models.enums import Temperament
from models.horse import Conformation, Horse, Pedigree

if TYPE_CHECKING:
    from models.popularity import PopularityManager


# ────────────────────────────────────────────
# 특수 스킬 정의
# ────────────────────────────────────────────

SKILL_DESCRIPTIONS: dict[str, str] = {
    "iron_will":          "최종직선 가속력 +15%. G1 우승 혈통의 저력.",
    "iron_will+":         "iron_will 강화판. 가속력 +25%, 포기 확률 0.",
    "comeback":           "도주 이벤트 후 rage_bonus 2배.",
    "crowd_king":         "대형 레이스(15두↑) 마군 페널티 무효.",
    "crowd_king+":        "마군 페널티 완전 면역 + 스코어 +3.",
    "upset_dna":          "5번인기 이하 시 레이스 스코어 +5.",
    "glass_heart":        "박빙 레이스에서 mental_state -10.",
    "charisma_bloodline": "팬덤 성장 속도 +50%.",
    "endurance_gene":     "장거리(2400m↑) 지구력 소모 20% 감소.",
    "sprint_burst":       "단거리(1400m↓) 초반 스코어 +8.",
}


# ────────────────────────────────────────────
# 닉(ニック) 데이터베이스
# ────────────────────────────────────────────

NICK_TABLE: dict[tuple[str, str], float] = {
    ("Deep Impact",   "Storm Cat"):       0.12,
    ("Deep Impact",   "Northern Dancer"): 0.10,
    ("Frankel",       "Galileo"):         0.15,
    ("Orfevre",       "Deep Impact"):     0.08,
}


# ────────────────────────────────────────────
# 은퇴 말 기록
# ────────────────────────────────────────────

class RetiredHorse:
    """
    은퇴 후 번식에 사용되는 말의 기록.
    경주 성적 + 인기 이력 + 특수 스킬이 모두 담긴다.
    """

    def __init__(
        self,
        horse: Horse,
        popularity_manager: Optional["PopularityManager"] = None,
        g1_wins: int = 0,
        triple_crown: bool = False,
    ):
        self.name         = horse.name
        self.pedigree     = horse.pedigree
        self.conformation = horse.conformation
        self.temperament  = horse.temperament
        self.race_count   = horse.race_count
        self.win_count    = horse.win_count
        self.earnings     = horse.earnings
        self.g1_wins      = g1_wins
        self.triple_crown = triple_crown

        self.legacy_skills: list[str] = []
        if popularity_manager:
            self.legacy_skills = popularity_manager.derive_legacy_skills()

        # 닉 테이블에 플레이어 말 추가 (명마가 종마가 되는 경우)
        if g1_wins >= 1:
            NICK_TABLE[(self.name, "Storm Cat")] = 0.07
            NICK_TABLE[(self.name, "Northern Dancer")] = 0.06

        self.stud_value     = self._calc_stud_value()
        self.offspring_ids: list[str] = []

    def _calc_stud_value(self) -> float:
        earn  = min(1.0, self.earnings / 10_000)
        wr    = self.win_count / max(1, self.race_count)
        g1b   = min(0.20, self.g1_wins * 0.05)
        crown = 0.10 if self.triple_crown else 0.0
        return round(min(1.0, earn*0.35 + wr*0.25 + g1b + crown + 0.10), 3)

    def ancestry_dict(self) -> dict[str, int]:
        return dict(self.pedigree.ancestry) if self.pedigree.ancestry else {}

    def __repr__(self) -> str:
        return (
            f"RetiredHorse({self.name}, G1:{self.g1_wins}승, "
            f"stud={self.stud_value:.2f}, skills={self.legacy_skills})"
        )


# ────────────────────────────────────────────
# Wright 근친교배 계수
# ────────────────────────────────────────────

def compute_inbreeding_coefficient(
    sire_ancestry: dict[str, int],
    dam_ancestry:  dict[str, int],
) -> float:
    """
    F = Σ (0.5)^(L_sire + L_dam + 1)
    공통 조상이 부계·모계 양쪽에 있을 때 기여한다.
    """
    F = 0.0
    for ancestor in set(sire_ancestry) & set(dam_ancestry):
        F += 0.5 ** (sire_ancestry[ancestor] + dam_ancestry[ancestor] + 1)
    return round(F, 4)


def inbreeding_risk_report(F: float) -> dict:
    if F < 0.0625:
        return {"level": "정상",  "injury": 0.00, "temp_risk": 0.00,
                "ceiling_pen": 0.00,
                "msg": "혈통 다양성이 충분합니다."}
    elif F < 0.125:
        return {"level": "경미",  "injury": 0.05, "temp_risk": 0.08,
                "ceiling_pen": 0.00,
                "msg": "혈통이 다소 가깝습니다. 큰 문제는 없으나 주의하세요."}
    elif F < 0.25:
        return {"level": "위험",  "injury": 0.10, "temp_risk": 0.15,
                "ceiling_pen": 0.05,
                "msg": "⚠ 근친 교배입니다. 부상 위험도와 기성 불안정 가능성이 높습니다."}
    else:
        return {"level": "심각",  "injury": 0.20, "temp_risk": 0.30,
                "ceiling_pen": 0.10,
                "msg": "🚨 지나친 근친 교배. 잠재력 저하와 심각한 부작용이 예상됩니다."}


# ────────────────────────────────────────────
# 브리딩 엔진
# ────────────────────────────────────────────

class BreedingEngine:

    DOMINANCE = {
        "speed":        (0.60, 0.40),
        "stamina":      (0.50, 0.50),
        "acceleration": (0.45, 0.55),
        "surface":      (0.50, 0.50),
        "distance":     (0.70, 0.30),
        "temperament":  (0.30, 0.70),
    }

    def breed(
        self,
        sire: RetiredHorse,
        dam:  RetiredHorse,
        foal_name: str,
    ) -> tuple[Horse, dict]:

        # 1. 근친교배
        F       = compute_inbreeding_coefficient(sire.ancestry_dict(), dam.ancestry_dict())
        ib_risk = inbreeding_risk_report(F)

        # 2. 잠재력
        ceiling = self._inherit_ceiling(sire, dam, ib_risk["ceiling_pen"])

        # 3. 닉
        nick_bonus = NICK_TABLE.get((sire.name, dam.pedigree.sire_name), 0.0)
        if nick_bonus:
            ceiling = min(1.0, ceiling + nick_bonus)

        # 4. 적성
        surface_apt  = self._inherit_surface(sire, dam)
        distance_apt = self._inherit_distance(sire, dam)

        # 5. 마체
        conformation = self._inherit_conformation(sire, dam)

        # 6. 기성 (모계 우성)
        temperament = self._inherit_temperament(sire, dam, ib_risk["temp_risk"])

        # 7. 특수 스킬
        skills = self._inherit_skills(sire.legacy_skills, dam.legacy_skills)

        # 8. 조상 계보
        foal_anc = self._merge_ancestry(sire, dam)

        # 9. Pedigree
        pedigree = Pedigree(
            sire_name         = sire.name,
            dam_name          = dam.name,
            surface_aptitude  = surface_apt,
            distance_aptitude = distance_apt,
            potential_ceiling = round(ceiling, 3),
            ancestry          = tuple(foal_anc.items()),
            sire_g1_wins      = sire.g1_wins,
            dam_g1_wins       = dam.g1_wins,
        )

        # 10. Horse
        foal = Horse(foal_name, 0, pedigree, conformation, temperament)
        foal.special_skills      = skills
        foal.inbreeding_penalty  = ib_risk["injury"]

        sire.offspring_ids.append(foal_name)
        dam.offspring_ids.append(foal_name)

        return foal, self._report(sire, dam, foal, F, ib_risk, nick_bonus > 0, skills)

    # ── 유전 헬퍼 ─────────────────────────────

    def _inherit_ceiling(self, sire, dam, pen) -> float:
        avg   = (sire.pedigree.potential_ceiling + dam.pedigree.potential_ceiling) / 2
        stud  = (sire.stud_value + dam.stud_value) / 2
        c     = random.gauss(avg, 0.04 + stud * 0.10)
        c    += min(0.08, sire.g1_wins * 0.04)
        c    += min(0.04, dam.g1_wins  * 0.02)
        if sire.triple_crown: c += 0.08
        return max(0.30, min(1.00, c - pen))

    def _inherit_surface(self, sire, dam) -> dict:
        sw, dw = self.DOMINANCE["surface"]
        return {
            s: round(max(0.1, min(1.0,
                sire.pedigree.surface_aptitude.get(s, 0.5) * sw +
                dam.pedigree.surface_aptitude.get(s, 0.5) * dw +
                random.uniform(-0.07, 0.07))), 3)
            for s in ["turf", "dirt"]
        }

    def _inherit_distance(self, sire, dam) -> dict:
        sw, dw = self.DOMINANCE["distance"]
        return {
            c: round(max(0.1, min(1.0,
                sire.pedigree.distance_aptitude.get(c, 0.5) * sw +
                dam.pedigree.distance_aptitude.get(c, 0.5) * dw +
                random.uniform(-0.05, 0.05))), 3)
            for c in ["sprint", "mile", "intermediate", "long"]
        }

    def _inherit_temperament(self, sire, dam, temp_risk) -> Temperament:
        st, dt  = sire.temperament, dam.temperament
        _, dw   = self.DOMINANCE["temperament"]
        roll    = random.random()

        if st == dt:
            result = st if roll < 0.72 else random.choice(
                [t for t in Temperament if t != st])
        else:
            if roll < dw:       result = dt       # 모계 우성
            elif roll < 0.90:   result = st
            else:               result = random.choice(list(Temperament))

        # 근친교배 불안정
        if temp_risk > 0 and random.random() < temp_risk:
            result = random.choice([Temperament.HOT, Temperament.NERVOUS])
        return result

    def _inherit_conformation(self, sire, dam) -> Conformation:
        sc, dc = sire.conformation, dam.conformation
        def b(a, x, n=0.05): return round(max(0.3, min(1.0, (a+x)/2 + random.uniform(-n, n))), 3)
        return Conformation(
            height        = round((sc.height+dc.height)/2 + random.uniform(-2,2), 1),
            weight        = round((sc.weight+dc.weight)/2 + random.uniform(-10,10), 1),
            stride_length = b(sc.stride_length, dc.stride_length),
            muscle_quality= b(sc.muscle_quality, dc.muscle_quality),
            bone_density  = b(sc.bone_density,   dc.bone_density),
        )

    def _inherit_skills(self, sire_sk, dam_sk) -> list[str]:
        tally: dict[str, int] = {}
        for sk in sire_sk:
            if random.random() < 0.40: tally[sk] = tally.get(sk, 0) + 1
        for sk in dam_sk:
            if random.random() < 0.35: tally[sk] = tally.get(sk, 0) + 1

        result = []
        for sk, cnt in tally.items():
            upgraded = sk + "+"
            result.append(upgraded if cnt >= 2 and upgraded in SKILL_DESCRIPTIONS else sk)
        return result

    def _merge_ancestry(self, sire, dam) -> dict[str, int]:
        anc: dict[str, int] = {sire.name: 1, dam.name: 1}
        for name, d in sire.ancestry_dict().items():
            if d + 1 <= 3: anc[name] = min(anc.get(name, 99), d + 1)
        for name, d in dam.ancestry_dict().items():
            if d + 1 <= 3: anc[name] = min(anc.get(name, 99), d + 1)
        return anc

    def _report(self, sire, dam, foal, F, ib, nick, skills) -> dict:
        avg = (sire.pedigree.potential_ceiling + dam.pedigree.potential_ceiling) / 2
        if foal.pedigree.potential_ceiling >= avg + 0.06:
            note = "부모를 뛰어넘는 잠재력이 느껴집니다."
        elif foal.pedigree.potential_ceiling <= avg - 0.06:
            note = "부모보다 소질이 다소 부족해 보입니다."
        else:
            note = "부모의 능력을 고르게 이어받았습니다."

        return {
            "foal_name":       foal.name,
            "sire":            f"{sire.name} (G1 {sire.g1_wins}승, 스터드 {sire.stud_value:.2f})",
            "dam":             f"{dam.name} (스터드 {dam.stud_value:.2f})",
            "inbreeding":      f"F={F:.4f} [{ib['level']}] — {ib['msg']}",
            "temperament":     foal.temperament.value,
            "aptitude":        f"{'잔디' if foal.pedigree.best_surface()=='turf' else '더트'} / {foal.pedigree.best_distance()}",
            "ceiling_note":    note,
            "nick":            "✦ 닉 발동!" if nick else "닉 없음",
            "skills":          skills if skills else ["없음"],
            "skill_desc":      [f"{s}: {SKILL_DESCRIPTIONS.get(s,'?')}" for s in skills],
            "ancestry_count":  len(foal.pedigree.ancestry),
            "trainer_hint":    (
                f"조교사 曰: {note} "
                f"{'혈통이 다소 가깝다는 점이 우려됩니다.' if ib['level'] != '정상' else ''}"
            ),
        }
