"""
staff.py — 스태프 도메인 모델

설계 원칙:
  - Staff (추상 기반) → Trainer / Groom / Jockey / Vet (구체 클래스)
  - 각 클래스는 Horse 객체를 직접 받지 않고 '수치'만 주고받는다
    → 결합도를 낮추고 테스트를 쉽게 만들기 위함
  - 유저에게 보이는 스탯 vs 히든 스탯을 명확히 구분한다
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from models.enums import (
    DistanceCategory,
    StaffRole,
    SurfaceType,
    Temperament,
    TrainingType,
)


class JockeyType(Enum):
    TACTICIAN  = "tactician"
    CONTROLLER = "controller"
    PUSHER     = "pusher"


# ────────────────────────────────────────────
# 기반 클래스
# ────────────────────────────────────────────

class Staff:
    """
    모든 스태프의 공통 속성.
    주급(weekly_salary)과 경력(experience)은 공통으로 갖는다.
    """

    def __init__(
        self,
        staff_id: str,
        name: str,
        role: StaffRole,
        weekly_salary: int,     # 주급 (만엔)
        reputation: float,      # 평판 0.0~1.0 — 고용 화면에서 보이는 '이력서' 수치
    ):
        self.staff_id      = staff_id
        self.name          = name
        self.role          = role
        self.weekly_salary = weekly_salary
        self.reputation    = reputation        # 유저에게 공개

        self.experience    = 0                 # 누적 경험 (턴 수)
        self.is_hired      = False

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r}, rep={self.reputation:.2f})"


# ────────────────────────────────────────────
# 조교사 (Trainer)
# ────────────────────────────────────────────

class Trainer(Staff):
    """
    말의 '잠재력'에 관여.

    공개 스탯:
      reputation       — 고용 시 보이는 이력서
      specialty_surface  — 마장 특기 (turf / dirt / None)
      specialty_distance — 거리 특기 (sprint / mile / … / None)

    히든 스탯 (유저에게 직접 안 보임):
      true_skill       — 실제 훈련 효율 계수 0.0~1.0
      eye_for_talent   — 잠재력 감정 정확도 0.0~1.0
    """

    def __init__(
        self,
        staff_id: str,
        name: str,
        weekly_salary: int,
        reputation: float,
        specialty_surface: Optional[str]  = None,   # SurfaceType.value or None
        specialty_distance: Optional[str] = None,   # DistanceCategory.value or None
    ):
        super().__init__(staff_id, name, StaffRole.TRAINER, weekly_salary, reputation)

        self.specialty_surface  = specialty_surface
        self.specialty_distance = specialty_distance

        # 히든 스탯 — reputation 기반으로 생성하되 노이즈를 섞음
        # → 고평판 조교사가 반드시 뛰어난 건 아니다 (게임의 재미 요소)
        base               = reputation
        noise              = random.uniform(-0.12, 0.12)
        self.true_skill    = round(max(0.1, min(1.0, base + noise)), 3)   # 히든
        self.eye_for_talent = round(max(0.1, min(1.0, base + random.uniform(-0.15, 0.10))), 3)  # 히든

    # ── 훈련 효율 계산 ──────────────────────────

    def training_multiplier(
        self,
        training_type: TrainingType,
        horse_best_surface: str,
        horse_best_distance: str,
    ) -> float:
        """
        실제 훈련에 적용되는 효율 배수.

        계산 구조:
          기본값(true_skill)
          + 특기-적성 일치 보너스 (+0.20)
          + 경험치 성장 보너스 (최대 +0.10)
        """
        multiplier = self.true_skill

        # 특기와 말의 적성이 일치하면 보너스
        if self.specialty_surface and self.specialty_surface == horse_best_surface:
            multiplier += 0.20
        if self.specialty_distance and self.specialty_distance == horse_best_distance:
            multiplier += 0.20

        # 경험에 따른 소폭 성장 (최대 +0.10)
        exp_bonus = min(0.10, self.experience * 0.001)
        multiplier += exp_bonus

        return round(max(0.5, min(1.5, multiplier)), 3)

    # ── 잠재력 감정 리포트 (AI 어드바이저 연동) ──

    def assess_potential(self, true_ceiling: float) -> dict:
        """
        조교사가 말의 잠재력을 평가해 유저에게 리포트를 제공.

        eye_for_talent가 높을수록 true_ceiling에 가까운 값을 보고한다.
        낮은 조교사는 큰 오차 범위의 추정값을 돌려준다.

        반환:
          estimate  — 조교사의 추정값 (0~100 스케일)
          confidence — 확신도 서술 ("확실히", "아마도", "불분명")
          comment   — 유저에게 표시될 자연어 코멘트
        """
        # 실력에 따라 오차 범위가 달라짐
        max_error = (1.0 - self.eye_for_talent) * 0.25   # 0.0~0.25 범위
        error     = random.uniform(-max_error, max_error)
        estimate  = round((true_ceiling + error) * 100, 1)
        estimate  = max(10.0, min(100.0, estimate))

        # 확신도 결정
        if self.eye_for_talent >= 0.80:
            confidence = "확실히"
        elif self.eye_for_talent >= 0.55:
            confidence = "아마도"
        else:
            confidence = "불분명하지만"

        # 자연어 코멘트 생성
        tier = "상위 5%" if estimate >= 85 else ("상위 20%" if estimate >= 70 else "중상위권")
        comment = (
            f"제 경험상 {confidence} 이 말의 잠재력은 {tier}에 해당합니다. "
            f"(추정치 {estimate:.0f}/100)"
        )

        return {
            "estimate":   estimate,
            "confidence": confidence,
            "comment":    comment,
        }

    def gain_experience(self) -> None:
        self.experience += 1


# ────────────────────────────────────────────
# 마필관리사 (Groom)
# ────────────────────────────────────────────

@dataclass
class GroomHorseAffinity:
    """
    관리사와 특정 말 사이의 유대감 레코드.
    이 데이터는 유저에게 완전히 공개되지 않는다 — '관계가 좋아 보인다' 정도만 표시.
    """
    horse_id: str
    bond: float = 0.30                    # 0.0~1.0, 초기값은 낯선 상태
    weeks_together: int = 0
    incident_count: int = 0              # 돌발 행동 누적 횟수


class Groom(Staff):
    """
    말의 '현재 상태(Status)'와 '리스크(Risk)'에 관여.

    공개 스탯:
      reputation         — 이력서
      temperament_affinity — 잘 맞는 기성 타입 목록 (채용 시 공개)

    히든 스탯:
      true_care_skill    — 실제 회복 처치 효율
      injury_intuition   — 부상 조기 발견 확률
      compatibility_bonus — 특정 말과의 궁합 (숨겨진 보너스)
    """

    def __init__(
        self,
        staff_id: str,
        name: str,
        weekly_salary: int,
        reputation: float,
        temperament_affinity: list[str],   # 잘 맞는 기성 목록 (공개 정보)
    ):
        super().__init__(staff_id, name, StaffRole.GROOM, weekly_salary, reputation)

        self.temperament_affinity = temperament_affinity  # 공개

        # 히든 스탯
        base                  = reputation
        self.true_care_skill  = round(max(0.2, min(1.0, base + random.uniform(-0.10, 0.10))), 3)
        self.injury_intuition = round(max(0.1, min(1.0, base + random.uniform(-0.15, 0.08))), 3)

        # 말별 유대감 테이블
        self._affinities: dict[str, GroomHorseAffinity] = {}

    # ── 턴 종료 시 컨디션 회복 ──────────────────

    def end_of_turn_care(
        self,
        horse_fitness: float,
        horse_fatigue: float,
        horse_mental: float,
        horse_temperament: str,
        horse_id: str,
    ) -> dict:
        """
        1턴 종료 시 관리 결과를 계산해 변화량(델타)으로 반환.
        실제 적용은 Horse 클래스가 담당한다.

        기성과 유대감에 따라 회복량이 달라지는 것이 핵심.
        """
        # 기성 궁합 보정 (공개 정보로만 처리)
        temperament_match = horse_temperament in self.temperament_affinity
        match_bonus       = 1.15 if temperament_match else 1.0

        # 유대감 보정 (히든 보너스)
        bond        = self._get_bond(horse_id)
        bond_bonus  = 1.0 + bond * 0.20   # 최대 +20%

        base_skill  = self.true_care_skill * match_bonus * bond_bonus

        # 회복량 계산
        fatigue_recovery = round(base_skill * 15.0, 2)
        fitness_recovery = round(base_skill * 12.0, 2)
        mental_recovery  = round(base_skill * 8.0, 2)

        # 유대감 소폭 상승
        self._update_bond(horse_id, delta=+0.01)

        return {
            "fatigue_recovery": fatigue_recovery,
            "fitness_recovery": fitness_recovery,
            "mental_recovery":  mental_recovery,
            "temperament_match": temperament_match,
            "bond_level":       round(bond, 2),
        }

    # ── 돌발 행동 판정 ──────────────────────────

    def check_temperament_incident(
        self,
        horse_temperament: str,
        horse_id: str,
    ) -> Optional[str]:
        """
        까다로운 기성의 말이 돌발 행동을 일으킬지 판정.
        유대감이 낮으면 확률이 높아진다.

        반환: 돌발 행동 설명 문자열 or None (아무 일 없음)
        """
        difficult_types = [Temperament.HOT.value, Temperament.NERVOUS.value]
        if horse_temperament not in difficult_types:
            return None

        bond                  = self._get_bond(horse_id)
        incident_probability  = (1.0 - bond) * 0.15   # 유대감 0 → 15% 확률

        if random.random() < incident_probability:
            self._affinities[horse_id].incident_count += 1
            # 돌발 행동 종류
            incidents = [
                "훈련 도중 갑자기 멈추고 거부했습니다. 이번 훈련 효율이 30% 감소합니다.",
                "게이트 진입을 거부하는 징후가 보입니다. 게이트 훈련을 권장합니다.",
                "스트레스 징후가 관찰됩니다. 이번 주 가벼운 훈련을 권장합니다.",
            ]
            return random.choice(incidents)

        return None

    # ── 부상 조기 경보 ──────────────────────────

    def injury_early_warning(
        self,
        horse_fatigue: float,
        horse_injury_risk: float,   # 0.0~1.0, Race/훈련 누적 위험도
        horse_id: str,
    ) -> Optional[str]:
        """
        숙련된 관리사는 부상 1~2주 전에 경고를 발령한다.
        injury_intuition이 높을수록 조기에, 정확하게 발견한다.

        반환: 경고 메시지 or None
        """
        # 탐지 임계값: 숙련도가 낮으면 위험도가 높아야 경고
        detection_threshold = 1.0 - self.injury_intuition * 0.6   # 0.4~1.0
        actual_risk         = horse_fatigue / 100 * 0.5 + horse_injury_risk * 0.5

        if actual_risk >= detection_threshold:
            # 유대감이 높으면 더 구체적인 경고
            bond = self._get_bond(horse_id)
            if bond >= 0.7:
                return (
                    "다리 상태가 평소와 다릅니다. "
                    "특히 좌전지에 열감이 느껴집니다. 이번 주 방목을 강력히 권장합니다."
                )
            else:
                return "컨디션이 좋지 않아 보입니다. 훈련 강도를 낮추는 것이 좋겠습니다."

        return None

    # ── 유대감 내부 관리 ────────────────────────

    def _get_bond(self, horse_id: str) -> float:
        if horse_id not in self._affinities:
            self._affinities[horse_id] = GroomHorseAffinity(horse_id=horse_id)
        return self._affinities[horse_id].bond

    def _update_bond(self, horse_id: str, delta: float) -> None:
        if horse_id not in self._affinities:
            self._affinities[horse_id] = GroomHorseAffinity(horse_id=horse_id)
        rec      = self._affinities[horse_id]
        rec.bond = round(max(0.0, min(1.0, rec.bond + delta)), 3)
        rec.weeks_together += 1

    def bond_status(self, horse_id: str) -> str:
        """유저에게 보여줄 유대감 레벨 (수치는 숨기고 텍스트로만)"""
        bond = self._get_bond(horse_id)
        if bond >= 0.80:
            return "매우 친밀"
        elif bond >= 0.55:
            return "신뢰 형성"
        elif bond >= 0.35:
            return "적응 중"
        else:
            return "낯선 사이"

    def gain_experience(self) -> None:
        self.experience += 1


# ────────────────────────────────────────────
# 기수 유형
# ────────────────────────────────────────────

class JockeyType(Enum):
    TACTICIAN  = "tactician"   # 전술형  — 페이스 읽기, 위치 선정
    CONTROLLER = "controller"  # 제어형  — 기성 억제, 안정화
    PUSHER     = "pusher"      # 강완형  — 최종 스퍼트, 근성 촉발


class Jockey(Staff):
    """
    기수 3유형 — 각 유형이 레이스의 다른 국면에서 빛난다.

    TACTICIAN  : 중반 구간에서 스태미나를 아끼고 위치를 잡는다
                 → 장거리·복잡한 마군에서 강함
    CONTROLLER : 기성 이상(도주·거부)이 발동할 때 페널티를 줄인다
                 → HOT/NERVOUS 기성 말에게 필수
    PUSHER     : 최종 300m에서 말의 근성(guts)을 끌어낸다
                 → 체력이 약한 말에게 태우면 역효과

    공개 정보: jockey_type, preferred_pace, career_wins, win_rate
    히든 스탯: 각 유형별 전문 능력치
    """

    def __init__(
        self,
        staff_id:       str,
        name:           str,
        weekly_salary:  int,
        reputation:     float,
        jockey_type:    JockeyType,
        preferred_pace: str = "mid",
    ):
        super().__init__(staff_id, name, StaffRole.JOCKEY, weekly_salary, reputation)

        self.jockey_type    = jockey_type        # 공개
        self.preferred_pace = preferred_pace     # 공개

        base = reputation

        # ── 공통 히든 스탯 ──
        self.gate_skill = round(max(0.2, min(1.0,
            base + random.uniform(-0.12, 0.10))), 3)

        # ── 유형별 전문 히든 스탯 ──
        if jockey_type == JockeyType.TACTICIAN:
            self.pace_reading  = round(max(0.3, min(1.0,
                base + random.uniform(-0.08, 0.12))), 3)
            self.positioning   = round(max(0.3, min(1.0,
                base + random.uniform(-0.10, 0.10))), 3)
            # 비전문 스탯은 낮음
            self.control_skill = round(random.uniform(0.2, 0.5), 3)
            self.patience      = round(random.uniform(0.2, 0.5), 3)
            self.drive_power   = round(random.uniform(0.2, 0.55), 3)
            self.whip_timing   = round(random.uniform(0.2, 0.50), 3)

        elif jockey_type == JockeyType.CONTROLLER:
            self.control_skill = round(max(0.4, min(1.0,
                base + random.uniform(-0.05, 0.12))), 3)
            self.patience      = round(max(0.4, min(1.0,
                base + random.uniform(-0.08, 0.10))), 3)
            self.pace_reading  = round(random.uniform(0.3, 0.60), 3)
            self.positioning   = round(random.uniform(0.3, 0.55), 3)
            self.drive_power   = round(random.uniform(0.2, 0.50), 3)
            self.whip_timing   = round(random.uniform(0.2, 0.45), 3)

        else:  # PUSHER
            self.drive_power   = round(max(0.4, min(1.0,
                base + random.uniform(-0.06, 0.12))), 3)
            self.whip_timing   = round(max(0.4, min(1.0,
                base + random.uniform(-0.08, 0.10))), 3)
            self.pace_reading  = round(random.uniform(0.2, 0.55), 3)
            self.positioning   = round(random.uniform(0.2, 0.50), 3)
            self.control_skill = round(random.uniform(0.2, 0.50), 3)
            self.patience      = round(random.uniform(0.2, 0.48), 3)

        # 공개 이력
        self.career_rides = 0
        self.career_wins  = 0

    @property
    def win_rate(self) -> float:
        if self.career_rides == 0: return 0.0
        return round(self.career_wins / self.career_rides, 3)

    def control_runaway(self, horse_temperament: str, affinity: float) -> float:
        """
        도주 발동 시 기수의 제어 결과.
        CONTROLLER는 control_skill × patience 조합으로 회복률이 높다.
        다른 유형은 기본 race_iq 수준.
        """
        if self.jockey_type == JockeyType.CONTROLLER:
            base = (self.control_skill * 0.6 + self.patience * 0.4)
            # 까다로운 기성 말에서 진가 발휘
            if horse_temperament in ("hot", "nervous"):
                base = min(1.0, base * 1.20)
        else:
            base = (self.control_skill * 0.3 +
                    getattr(self, "pace_reading", 0.4) * 0.3 + 0.2)

        noise = random.uniform(-0.08, 0.08)
        return round(max(0.0, min(0.95, base + affinity * 0.10 + noise)), 3)

    def tactical_stamina_save(self, is_high_pace: bool) -> float:
        """
        TACTICIAN의 페이스 읽기 — 하이 페이스일 때 스태미나 절약.
        반환값: 스태미나 보존 비율 (0.0~0.20)
        """
        if not is_high_pace or self.jockey_type != JockeyType.TACTICIAN:
            return 0.0
        save = self.pace_reading * 0.18 + random.uniform(0.0, 0.04)
        return round(min(0.20, save), 3)

    def positioning_escape(self) -> bool:
        """
        TACTICIAN — 마군에 갇혔을 때 빠져나오는 판정.
        True = 탈출 성공 (페널티 없음)
        """
        if self.jockey_type != JockeyType.TACTICIAN:
            prob = self.positioning * 0.4
        else:
            prob = self.positioning * 0.80 + random.uniform(-0.05, 0.10)
        return random.random() < prob

    def final_push(self, horse_fitness: float, horse_guts: float) -> dict:
        """
        PUSHER의 최종 스퍼트 판정 (최종 300m).

        horse_fitness : 현재 컨디션 (낮으면 역효과 위험)
        horse_guts    : 말의 숨겨진 근성

        반환:
          score_bonus  : 최종 스코어 보정값
          guts_trigger : 근성 발동 여부
          backfire     : 역효과 발생 여부 (조용한 말에게 과잉 추진)
        """
        if self.jockey_type != JockeyType.PUSHER:
            # 비 PUSHER: 기본 스퍼트
            return {
                "score_bonus":  self.drive_power * 2.0,
                "guts_trigger": False,
                "backfire":     False,
            }

        # whip_timing 판정
        timing_success = random.random() < self.whip_timing

        if timing_success:
            # 근성 발동 — horse_guts가 높을수록 큰 폭발
            guts_boost = horse_guts * 15.0 * self.drive_power
            guts_trigger = True
            backfire = False
        else:
            guts_boost = self.drive_power * 3.0
            guts_trigger = False
            backfire = False

        # 역효과: 컨디션이 너무 낮은 말에게 강하게 밀어붙이면
        if horse_fitness < 45 and self.drive_power > 0.75:
            backfire = True
            guts_boost *= -0.5   # 오히려 감소

        return {
            "score_bonus":  round(guts_boost, 2),
            "guts_trigger": guts_trigger,
            "backfire":     backfire,
        }

    def record_ride(self, won: bool) -> None:
        self.career_rides += 1
        if won: self.career_wins += 1

    def type_label(self) -> str:
        labels = {
            JockeyType.TACTICIAN:  "전술형 — 페이스 읽기의 달인",
            JockeyType.CONTROLLER: "제어형 — 기성 난의 억제자",
            JockeyType.PUSHER:     "강완형 — 한계 돌파 스퍼트",
        }
        return labels.get(self.jockey_type, "")

    def stat_summary(self) -> dict:
        """채용 화면에서 유저가 보는 정보 (히든 수치는 숨김)"""
        return {
            "name":         self.name,
            "type":         self.type_label(),
            "preferred_pace": self.preferred_pace,
            "reputation":   self.reputation,
            "win_rate":     f"{self.win_rate*100:.1f}%",
            "rides":        self.career_rides,
        }


# ────────────────────────────────────────────
# 수의사 (Vet)
# ────────────────────────────────────────────

class Vet(Staff):
    """
    부상 치료와 예방을 담당.
    Groom의 경보 → Vet의 처치로 이어지는 협업 구조.
    """

    def __init__(
        self,
        staff_id: str,
        name: str,
        weekly_salary: int,
        reputation: float,
    ):
        super().__init__(staff_id, name, StaffRole.VET, weekly_salary, reputation)

        self.treatment_skill  = round(max(0.2, min(1.0, reputation + random.uniform(-0.10, 0.08))), 3)
        self.prevention_skill = round(max(0.2, min(1.0, reputation + random.uniform(-0.12, 0.10))), 3)

    def treat(self, injury_severity: float) -> dict:
        """
        부상 치료. 심각도에 따라 회복 주 수가 달라진다.
        반환: 예상 회복 기간(weeks)과 성공 확률
        """
        base_weeks      = int(injury_severity * 8) + 1          # 1~9주
        reduced_weeks   = max(1, int(base_weeks * (1.0 - self.treatment_skill * 0.4)))
        success_chance  = round(0.5 + self.treatment_skill * 0.4, 2)

        return {
            "expected_recovery_weeks": reduced_weeks,
            "success_probability":     success_chance,
        }

    def prevention_check(self, horse_fatigue: float) -> float:
        """
        정기 검진으로 부상 발생 확률을 낮춤.
        반환: 부상 위험도 감소량 (0.0~0.3)
        """
        return round(self.prevention_skill * 0.30 * (horse_fatigue / 100), 3)
