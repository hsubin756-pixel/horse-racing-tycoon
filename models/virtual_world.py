"""
virtual_world.py — 가상 JRA 세계 (실제 인물 제거, 완전 가상 데이터)

설계 철학:
  실제 JRA의 구조(목장, 관명, 기수학교, 레이스 체계)를 그대로 따르되
  모든 인물과 말은 가상으로 생성한다.

풀볼 매니저 스타일 스탯:
  기수: 페이스조절/위치선정/제어력/스퍼트타이밍/게이트 (각 1~20)
  조교사: 훈련효율/잠재력발굴/컨디션관리 (각 1~20)
  일부 스탯은 '?'로 가려져 있다가 함께 일하면서 드러남

스탯 1~20 범위 (FM 기준):
  1~5:  매우 낮음
  6~10: 평균 이하
  11~14: 평균~평균 이상
  15~17: 우수
  18~20: 엘리트
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from models.staff import Jockey, JockeyType, Trainer, Groom
from models.naming import (
    generate_jockey_name, generate_trainer_name, generate_groom_name,
    get_random_kanmei, get_random_farm, FARMS,
    generate_horse_name,
)


# ────────────────────────────────────────────
# FM 스타일 스탯 컨테이너
# ────────────────────────────────────────────

@dataclass
class JockeyStats:
    """
    기수 상세 스탯 (1~20).
    일부는 처음에 '?' — 레이스 경험이 쌓이면 드러남.
    """
    # 공개 스탯
    pace_reading:  int   # 페이스 조절  (TACTICIAN 핵심)
    positioning:   int   # 위치 선정
    gate_skill:    int   # 게이트 출발
    # 처음엔 숨겨짐 (5레이스 이상 함께하면 공개)
    control:       int   # 제어력       (CONTROLLER 핵심)
    whip_timing:   int   # 채찍 타이밍  (PUSHER 핵심)
    big_race:      int   # 대형 레이스 강인함
    # 완전 히든 (끝까지 숨김)
    _potential:    int   # 성장 가능성

    revealed_control:     bool = False
    revealed_whip:        bool = False
    revealed_big_race:    bool = False

    def display(self, rides_together: int) -> dict:
        """레이스 경험에 따라 공개할 스탯 결정"""
        # 5레이스 이상 → control 공개
        if rides_together >= 5 and not self.revealed_control:
            self.revealed_control  = True
        if rides_together >= 10 and not self.revealed_whip:
            self.revealed_whip     = True
        if rides_together >= 15 and not self.revealed_big_race:
            self.revealed_big_race = True

        def star_bar(val: int) -> str:
            filled = round(val / 2)
            return "■" * filled + "□" * (10 - filled) + f" {val:2d}"

        result = {
            "페이스 조절":      star_bar(self.pace_reading),
            "위치 선정":        star_bar(self.positioning),
            "게이트 출발":      star_bar(self.gate_skill),
            "제어력":           star_bar(self.control) if self.revealed_control else " ?  (경험 필요)",
            "채찍 타이밍":      star_bar(self.whip_timing) if self.revealed_whip else " ?  (경험 필요)",
            "빅 레이스 강인함": star_bar(self.big_race) if self.revealed_big_race else " ?  (경험 필요)",
        }
        return result


@dataclass
class TrainerStats:
    """조교사 상세 스탯 (1~20)"""
    training_eff:    int   # 훈련 효율
    talent_eye:      int   # 잠재력 발굴 (히든 스탯 정확도)
    conditioning:    int   # 컨디션 관리
    # 숨겨짐
    _adaptability:   int   # 말 기성 적응력

    revealed_talent: bool = False

    def display(self, seasons_together: int) -> dict:
        if seasons_together >= 1:
            self.revealed_talent = True

        def star_bar(val: int) -> str:
            filled = round(val / 2)
            return "■" * filled + "□" * (10 - filled) + f" {val:2d}"

        result = {
            "훈련 효율":   star_bar(self.training_eff),
            "컨디션 관리": star_bar(self.conditioning),
            "잠재력 발굴": star_bar(self.talent_eye) if self.revealed_talent else " ?  (시즌 필요)",
        }
        return result


# ────────────────────────────────────────────
# 가상 기수 생성 (FM 스타일)
# ────────────────────────────────────────────

def create_virtual_jockey(
    tier: str = "A",   # S/A/B/C/rookie
    jockey_type: Optional[JockeyType] = None,
) -> tuple[Jockey, JockeyStats]:
    """
    가상 기수 생성.
    tier에 따라 스탯 범위가 달라진다.
    """
    tier_ranges = {
        "S":      (15, 20),
        "A":      (12, 17),
        "B":      (8,  14),
        "C":      (5,  11),
        "rookie": (3,  9),
    }
    lo, hi = tier_ranges.get(tier, (8, 14))

    if jockey_type is None:
        jockey_type = random.choice(list(JockeyType))

    # 유형별 핵심 스탯은 높게
    def stat(base_lo=None, base_hi=None):
        return random.randint(base_lo or lo, base_hi or hi)

    if jockey_type == JockeyType.TACTICIAN:
        pace   = stat(max(lo, lo+3), hi)   # 핵심 스탯 높게
        pos    = stat(max(lo, lo+2), hi)
        gate   = stat(lo, hi-2)
        ctrl   = stat(lo-2, hi-3)
        whip   = stat(lo-3, hi-4)
        big    = stat(lo, hi)
    elif jockey_type == JockeyType.CONTROLLER:
        pace   = stat(lo, hi-2)
        pos    = stat(lo, hi-2)
        gate   = stat(lo, hi)
        ctrl   = stat(max(lo, lo+3), hi)
        whip   = stat(lo-2, hi-3)
        big    = stat(lo, hi-1)
    else:  # PUSHER
        pace   = stat(lo-2, hi-3)
        pos    = stat(lo, hi-2)
        gate   = stat(lo, hi-1)
        ctrl   = stat(lo-3, hi-4)
        whip   = stat(max(lo, lo+3), hi)
        big    = stat(max(lo, lo+2), hi)

    # 클램핑
    def clamp(v): return max(1, min(20, v))
    stats = JockeyStats(
        pace_reading=clamp(pace), positioning=clamp(pos),
        gate_skill=clamp(gate), control=clamp(ctrl),
        whip_timing=clamp(whip), big_race=clamp(big),
        _potential=clamp(random.randint(lo, 20)),
    )

    # reputation = 스탯 평균 / 20
    avg_stat   = (pace + pos + gate + ctrl + whip + big) / 6
    reputation = round(avg_stat / 20, 2)

    salary_map = {"S": 100, "A": 70, "B": 50, "C": 38, "rookie": 28}
    salary     = salary_map.get(tier, 50) + random.randint(-10, 10)

    name, kanji = generate_jockey_name()
    pace_pref   = random.choice(["front", "mid", "back"])
    is_rookie   = (tier == "rookie")

    jid  = f"j_{name[:4]}_{random.randint(100,999)}"
    j    = Jockey(jid, name, salary, reputation, jockey_type, pace_pref)
    j.kanji      = kanji
    j.tier       = tier
    j.is_rookie  = is_rookie
    j.fm_stats   = stats
    j.rides_with_player = 0

    # ── FM 스탯 → 실제 레이스 스탯으로 변환 (핵심 연결) ──
    # 1~20 범위를 0.0~1.0으로 변환하여 Jockey 속성에 덮어씀
    def fm_to_skill(v: int) -> float:
        return round(max(0.10, min(1.0, v / 20.0)), 3)

    j.gate_skill    = fm_to_skill(stats.gate_skill)
    j.pace_reading  = fm_to_skill(stats.pace_reading)
    j.control_skill = fm_to_skill(stats.control)
    j.whip_timing   = fm_to_skill(stats.whip_timing)
    # positioning → drive_power + patience에 영향
    j.drive_power   = fm_to_skill(stats.positioning)
    j.patience      = fm_to_skill(stats.pace_reading)  # 페이스 읽기 = 인내
    j.positioning   = fm_to_skill(stats.positioning)

    # big_race 스탯 저장 (G1에서 보너스로 활용)
    j.big_race_skill = fm_to_skill(stats.big_race)

    # 설명 자동 생성
    type_desc = {
        JockeyType.TACTICIAN:  "전술형 — 페이스 읽기의 달인",
        JockeyType.CONTROLLER: "제어형 — 기성 난의 억제자",
        JockeyType.PUSHER:     "강완형 — 한계 돌파 스퍼트",
    }[jockey_type]

    region = random.choice(["관동(関東)", "관서(関西)", "삿포로(札幌)"])
    j.description = (
        f"【{tier}급】{type_desc} | {region} 소속 | "
        f"{'신인 ' if is_rookie else ''}"
        f"핵심 스탯: {_get_core_stat_name(jockey_type)} "
        f"{_get_core_stat_value(stats, jockey_type)}/20"
    )
    return j, stats


def _get_core_stat_name(jtype: JockeyType) -> str:
    return {
        JockeyType.TACTICIAN:  "페이스 조절",
        JockeyType.CONTROLLER: "제어력",
        JockeyType.PUSHER:     "채찍 타이밍",
    }[jtype]


def _get_core_stat_value(stats: JockeyStats, jtype: JockeyType) -> int:
    return {
        JockeyType.TACTICIAN:  stats.pace_reading,
        JockeyType.CONTROLLER: stats.control,
        JockeyType.PUSHER:     stats.whip_timing,
    }[jtype]


# ────────────────────────────────────────────
# 가상 조교사 생성
# ────────────────────────────────────────────

def create_virtual_trainer(tier: str = "A") -> tuple[Trainer, TrainerStats]:
    tier_ranges = {
        "S": (15, 20), "A": (12, 17),
        "B": (8, 14),  "C": (5, 11), "rookie": (3, 9),
    }
    lo, hi = tier_ranges.get(tier, (8, 14))

    def stat(): return random.randint(lo, hi)
    def clamp(v): return max(1, min(20, v))

    tr_eff  = clamp(stat())
    talent  = clamp(stat())
    cond    = clamp(stat())
    adapt   = clamp(stat())

    fm_stats = TrainerStats(
        training_eff=tr_eff, talent_eye=talent,
        conditioning=cond, _adaptability=adapt,
    )

    avg        = (tr_eff + talent + cond) / 3
    reputation = round(avg / 20, 2)
    salary_map = {"S": 120, "A": 85, "B": 60, "C": 45, "rookie": 35}
    salary     = salary_map.get(tier, 65) + random.randint(-10, 10)

    surf = random.choice(["turf", "dirt", None])
    dist = random.choice(["sprint", "mile", "intermediate", "long", None])

    name, kanji = generate_trainer_name()
    tid  = f"tr_{name[:4]}_{random.randint(100,999)}"
    t    = Trainer(tid, name, salary, reputation, surf, dist)
    t.kanji    = kanji
    t.tier     = tier
    t.fm_stats = fm_stats
    t.is_rookie = (tier == "rookie")
    t.seasons_with_player = 0

    # ── FM 스탯 → 실제 훈련 효율 연결 ──
    # training_eff (1~20) → true_skill (0.0~1.0)
    t.true_skill     = round(fm_stats.training_eff / 20.0, 3)
    t.eye_for_talent = round(fm_stats.talent_eye   / 20.0, 3)
    # conditioning → 관리사 케어 회복 보너스 (extra_recovery)
    t.conditioning_bonus = round(fm_stats.conditioning / 20.0, 3)

    surf_kr = {"turf":"잔디","dirt":"더트"}.get(surf,"범용")
    dist_kr = {"sprint":"단거리","mile":"마일","intermediate":"중거리","long":"장거리"}.get(dist,"범용")

    t.description = (
        f"【{tier}급】훈련효율 {tr_eff}/20 | "
        f"컨디션관리 {cond}/20 | "
        f"특기: {surf_kr}/{dist_kr}"
    )
    return t, fm_stats


# ────────────────────────────────────────────
# 세계 전체 초기화
# ────────────────────────────────────────────

class VirtualWorld:
    """
    게임 시작 시 생성되는 가상 JRA 세계.
    모든 기수·조교사·관리사가 FM 스타일 스탯을 가진다.
    """

    def __init__(self):
        self.jockeys:     list[tuple[Jockey, JockeyStats]]  = []
        self.trainers:    list[tuple[Trainer, TrainerStats]] = []
        self.grooms:      list[Groom]                        = []
        self.current_season: int = 1

        self._build_initial_world()

    def _build_initial_world(self) -> None:
        """초기 기수·조교사 풀 생성"""
        # 기수: S×2, A×4, B×6, C×4, rookie×3
        tier_plan = [("S",2),("A",4),("B",6),("C",4),("rookie",3)]
        for tier, count in tier_plan:
            for _ in range(count):
                jtype = random.choice(list(JockeyType))
                self.jockeys.append(
                    create_virtual_jockey(tier=tier, jockey_type=jtype)
                )

        # 조교사: S×1, A×3, B×4, C×3, rookie×2
        tr_plan = [("S",1),("A",3),("B",4),("C",3),("rookie",2)]
        for tier, count in tr_plan:
            for _ in range(count):
                self.trainers.append(create_virtual_trainer(tier=tier))

        # 관리사 (FM 스탯 없음, 기존 방식 유지)
        groom_names = [generate_groom_name() for _ in range(10)]
        affinities_pool = [
            ["hot","nervous"], ["calm","lazy"], ["brave","hot"],
            ["nervous"], ["calm"], ["hot","brave"],
        ]
        for i, name in enumerate(groom_names):
            aff    = random.choice(affinities_pool)
            rep    = round(random.uniform(0.40, 0.82), 2)
            salary = random.randint(28, 55)
            g = Groom(f"gr_{i}", name, salary, rep, aff)
            self.grooms.append(g)

    def advance_season(self, season: int) -> list[str]:
        """시즌 종료 시 세계 갱신 — 신인 등장 + 은퇴"""
        self.current_season = season
        news = []

        # 신인 기수 1~2명
        for _ in range(random.randint(1, 2)):
            jtype  = random.choice(list(JockeyType))
            j, fs  = create_virtual_jockey(tier="rookie", jockey_type=jtype)
            self.jockeys.append((j, fs))
            news.append(
                f"🆕 신인 기수 {j.name}이(가) 기수학교를 졸업했습니다. "
                f"({j.jockey_type.value}형 / 주급 {j.weekly_salary}만엔)"
            )

        # 신인 조교사 0~1명
        if random.random() < 0.45:
            t, fs = create_virtual_trainer(tier="rookie")
            self.trainers.append((t, fs))
            news.append(f"🆕 신진 조교사 {t.name}이(가) 면허를 취득했습니다.")

        # 성장 — rookie가 C로 승격 (확률)
        for j, fs in self.jockeys:
            if getattr(j, "tier", "") == "rookie" and random.random() < 0.3:
                j.tier       = "C"
                j.reputation = min(0.60, j.reputation + 0.05)
                news.append(f"  📈 {j.name} 기수가 성장했습니다.")

        # 베테랑 은퇴 (S급 기수 중 랜덤)
        s_jockeys = [(j,fs) for j,fs in self.jockeys
                     if getattr(j,"tier","")=="S"
                     and not getattr(j,"is_hired",False)
                     and random.random() < 0.05]
        for j, fs in s_jockeys[:1]:
            self.jockeys.remove((j, fs))
            news.append(f"🎌 {j.name} 기수가 현역 은퇴를 선언했습니다.")

        return news

    def get_jockey_pool(self, owner_fame: int = 0) -> list[tuple[Jockey, JockeyStats]]:
        """
        고용 가능한 기수 (고용되지 않은).
        owner_fame에 따라 접근 가능한 등급이 달라진다.
        
        명성 0~29  : C, rookie만
        명성 30~59 : B, C, rookie
        명성 60~89 : A, B, C, rookie
        명성 90+   : S, A, B, C, rookie (전체)
        """
        fame_tier_access = {
            "S":      90,   # 명성 90+ 필요
            "A":      60,
            "B":      30,
            "C":      0,
            "rookie": 0,
        }
        return [
            (j, fs) for j, fs in self.jockeys
            if not getattr(j, "is_hired", False)
            and owner_fame >= fame_tier_access.get(getattr(j, "tier", "C"), 0)
        ]

    def get_full_jockey_pool(self) -> list[tuple[Jockey, JockeyStats]]:
        """명성 제한 없이 전체 풀 반환 (미리보기용)"""
        return [
            (j, fs) for j, fs in self.jockeys
            if not getattr(j, "is_hired", False)
        ]

    def get_trainer_pool(self) -> list[tuple[Trainer, TrainerStats]]:
        return [
            (t, fs) for t, fs in self.trainers
            if not getattr(t, "is_hired", False)
        ]
