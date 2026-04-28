"""
horse.py — 말 도메인 모델

설계 철학:
  Layer 1 (정적) : Pedigree + Conformation  → 잠재력 상한선
  Layer 2 (시계열): TrainingRecord           → 현재 발휘 능력
  Layer 3 (확률) : Temperament + 기수 궁합  → 레이스 당일 변수
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from models.enums import (
    DistanceCategory,
    SurfaceType,
    Temperament,
    TrainingType,
)


# ────────────────────────────────────────────
# Layer 1-A : 혈통 (정적 · 불변)
# ────────────────────────────────────────────

@dataclass(frozen=True)
class Pedigree:
    """
    혈통 — 이 말이 '무엇에 맞는지'를 결정하는 유전 정보.
    frozen=True : 태어난 뒤 바뀌지 않는다.

    surface_aptitude  : {"turf": 0.0~1.0, "dirt": 0.0~1.0}
    distance_aptitude : {"sprint": ..., "mile": ..., "intermediate": ..., "long": ...}
    potential_ceiling : 0.0~1.0 — 이 말이 도달 가능한 능력의 최대 비율
    ancestry          : {조상 이름: 세대 거리} — 근친교배 계수 계산용
                        예) {"Deep Impact": 1, "Sunday Silence": 2}
    sire_g1_wins      : 부마의 G1 우승 횟수 (자마 잠재력 보너스 판정)
    dam_g1_wins       : 모마의 G1 우승 횟수
    """
    sire_name: str
    dam_name: str
    surface_aptitude: dict[str, float]    # SurfaceType.value → 적성 점수
    distance_aptitude: dict[str, float]   # DistanceCategory.value → 적성 점수
    potential_ceiling: float              # 0.0~1.0
    ancestry:    tuple = ()               # ((이름, 세대거리), ...) frozen 호환
    sire_g1_wins: int  = 0
    dam_g1_wins:  int  = 0

    def best_surface(self) -> str:
        return max(self.surface_aptitude, key=self.surface_aptitude.get)

    def best_distance(self) -> str:
        return max(self.distance_aptitude, key=self.distance_aptitude.get)


# ────────────────────────────────────────────
# Layer 1-B : 마체 (정적 · 훈련으로 미세 변화)
# ────────────────────────────────────────────

@dataclass
class Conformation:
    """
    마체(馬體) — 골격과 근육 구조.
    potential_ceiling과 함께 초기 능력치 범위를 결정한다.

    stride_length  : 보폭 → 스피드 보정
    muscle_quality : 근육  → 가속력·지구력 보정
    bone_density   : 골밀도 → 내구성·부상 저항
    """
    height: float           # 체고 cm  (평균 158~162)
    weight: float           # 마체중 kg (평균 440~480)
    stride_length: float    # 0.0~1.0
    muscle_quality: float   # 0.0~1.0
    bone_density: float     # 0.0~1.0

    @property
    def speed_modifier(self) -> float:
        """보폭이 길수록 직선에서 유리"""
        return round(self.stride_length * 0.6 + self.muscle_quality * 0.4, 3)

    @property
    def stamina_modifier(self) -> float:
        """근육 품질 + 체중 균형이 지구력에 영향"""
        weight_penalty = max(0.0, (self.weight - 460) / 200)  # 너무 무거우면 감소
        return round(self.muscle_quality * 0.7 - weight_penalty, 3)

    @property
    def injury_resistance(self) -> float:
        """골밀도가 부상 확률을 낮춤"""
        return round(self.bone_density * 0.8 + 0.2, 3)


# ────────────────────────────────────────────
# Layer 2 : 훈련 기록 (시계열)
# ────────────────────────────────────────────

@dataclass
class TrainingRecord:
    """
    1턴(1주일)의 훈련 결과를 기록.
    이 로그가 쌓여서 ML 예측 모델의 입력 특성이 된다.
    """
    week: int
    training_type: TrainingType
    trainer_skill: float        # 담당 조교사 스킬 0.0~1.0
    speed_delta: float          # 스피드 변화량
    stamina_delta: float        # 지구력 변화량
    acceleration_delta: float   # 가속력 변화량
    fatigue_added: float        # 누적 피로도
    note: str = ""              # 메모


# ────────────────────────────────────────────
# 핵심 클래스 : Horse
# ────────────────────────────────────────────

class Horse:
    """
    말 한 마리를 표현하는 핵심 클래스.

    능력치 구조 (0~100 스케일):
      speed        : 최고 속도
      stamina      : 지구력 (후반부 속도 유지)
      acceleration : 가속력 (스퍼트 타이밍)

    이 세 능력치의 상한선은:
      pedigree.potential_ceiling × conformation.modifier × 100
    """

    def __init__(
        self,
        name: str,
        age: int,
        pedigree: Pedigree,
        conformation: Conformation,
        temperament: Temperament,
    ):
        self.name = name
        self.age = age                          # 나이 (보통 2세 데뷔)
        self.pedigree = pedigree
        self.conformation = conformation
        self.temperament = temperament

        # ── 현재 능력치 (훈련으로 성장, 상한선 이하) ──
        ceiling = pedigree.potential_ceiling * 100
        self.speed        = round(random.uniform(ceiling * 0.30, ceiling * 0.50), 1)
        self.stamina      = round(random.uniform(ceiling * 0.28, ceiling * 0.48), 1)
        self.acceleration = round(random.uniform(ceiling * 0.25, ceiling * 0.45), 1)

        # ── 컨디션 (매 턴 변화) ──
        self.fitness      = 75.0   # 컨디션   0~100
        self.fatigue      = 0.0    # 피로도   0~100 (높을수록 나쁨)
        self.mental_state = 80.0   # 심리 상태 0~100

        # ── 기수 궁합 (레이스 경험으로 형성) ──
        self.jockey_affinity: dict[str, float] = {}  # jockey_id → 0.0~1.0

        # ── 근성(Guts) — 핵심 히든 스탯 ──────────────────────
        # 조교사도 AI도 정확히 모른다. 극한 상황에서만 드러난다.
        # 기성과 연관: BRAVE/HOT → 높은 경향, NERVOUS/LAZY → 낮은 경향
        _guts_base = {
            Temperament.BRAVE:   0.75,
            Temperament.HOT:     0.65,
            Temperament.CALM:    0.50,
            Temperament.NERVOUS: 0.35,
            Temperament.LAZY:    0.28,
        }.get(temperament, 0.50)
        self._guts: float = round(
            max(0.1, min(1.0, random.gauss(_guts_base, 0.12))), 3
        )
        self.guts_revealed: float = 0.0   # 유저에게 드러난 근성 (0~1)
        # revealed는 레이스 극한 상황마다 실제 _guts에 수렴해 간다

        # 브리딩 레거시 스킬 후보 (근성이 드러나면 추가됨)
        self.special_skills:     list[str] = []
        self.inbreeding_penalty: float     = 0.0

        # ── 경력 ──
        self.race_count = 0
        self.win_count  = 0
        self.earnings   = 0

        # ── 훈련 로그 (시계열 데이터) ──
        self.training_log: list[TrainingRecord] = []

    # ──────────────────────────────────────────
    # 잠재력 계산
    # ──────────────────────────────────────────

    def speed_ceiling(self) -> float:
        """스피드 도달 가능 최대치"""
        base = self.pedigree.potential_ceiling * 100
        return round(base * (0.6 + self.conformation.speed_modifier * 0.4), 1)

    def stamina_ceiling(self) -> float:
        """지구력 도달 가능 최대치"""
        base = self.pedigree.potential_ceiling * 100
        return round(base * (0.6 + self.conformation.stamina_modifier * 0.4), 1)

    # ──────────────────────────────────────────
    # 훈련 (Layer 2)
    # ──────────────────────────────────────────

    def apply_training(self, record: TrainingRecord) -> dict:
        """
        훈련 결과를 말에게 적용.
        반환값: 실제로 변화된 수치 딕셔너리 (UI 표시용)
        """
        # 기성(성격)이 훈련 효율에 영향
        temperament_modifier = self._get_temperament_training_modifier(record.training_type)

        # 능력치 상승 (상한선을 넘을 수 없음)
        speed_gain        = record.speed_delta * temperament_modifier
        stamina_gain      = record.stamina_delta * temperament_modifier
        acceleration_gain = record.acceleration_delta * temperament_modifier

        old_speed    = self.speed
        old_stamina  = self.stamina
        old_accel    = self.acceleration

        self.speed        = min(self.speed_ceiling(),   self.speed + speed_gain)
        self.stamina      = min(self.stamina_ceiling(), self.stamina + stamina_gain)
        self.acceleration = min(self.speed_ceiling() * 0.9, self.acceleration + acceleration_gain)

        # 피로도 누적 (기성에 따라 회복 속도 다름)
        fatigue_rate = 1.2 if self.temperament == Temperament.HOT else 1.0
        self.fatigue = min(100.0, self.fatigue + record.fatigue_added * fatigue_rate)

        # 컨디션은 피로도와 반비례
        self.fitness = max(0.0, 100.0 - self.fatigue * 0.8)

        # 심리 상태: 나태한 말은 훈련으로 자극 받으면 일시 상승
        if self.temperament == Temperament.LAZY and record.training_type != TrainingType.REST:
            self.mental_state = min(100.0, self.mental_state + 3.0)

        self.training_log.append(record)

        return {
            "speed_gained":        round(self.speed - old_speed, 2),
            "stamina_gained":      round(self.stamina - old_stamina, 2),
            "acceleration_gained": round(self.acceleration - old_accel, 2),
            "fatigue_now":         round(self.fatigue, 1),
            "fitness_now":         round(self.fitness, 1),
        }

    def rest(self) -> None:
        """휴양 처리 — 피로 회복, 심리 안정"""
        recovery = 20.0 if self.temperament == Temperament.CALM else 15.0
        self.fatigue      = max(0.0, self.fatigue - recovery)
        self.fitness      = min(100.0, self.fitness + recovery * 0.8)
        self.mental_state = min(100.0, self.mental_state + 5.0)

    # ──────────────────────────────────────────
    # 레이스 당일 능력치 (Layer 2 + Layer 3 혼합)
    # ──────────────────────────────────────────

    def race_day_speed(self, surface: SurfaceType, jockey_id: Optional[str] = None) -> float:
        """
        실제 레이스에서 발휘하는 스피드.
        컨디션·마장적성·기수궁합이 보정값으로 들어간다.
        """
        base = self.speed

        # 마장 적성 보정
        apt  = self.pedigree.surface_aptitude.get(surface.value, 0.5)
        surface_mod = 0.85 + apt * 0.30   # 0.85~1.15 범위

        # 컨디션 보정 (fitness 100 = 100%, fitness 50 = 90%)
        condition_mod = 0.85 + (self.fitness / 100) * 0.15

        # 기수 궁합 보정
        affinity   = self.jockey_affinity.get(jockey_id, 0.5) if jockey_id else 0.5
        jockey_mod = 0.95 + affinity * 0.10   # 0.95~1.05 범위

        # 기성(성격) 변동성: 예민한 말은 잘하면 크게 잘하고 못하면 크게 못함
        temperament_noise = self._get_temperament_race_noise()

        return round(base * surface_mod * condition_mod * jockey_mod + temperament_noise, 2)

    def race_day_stamina(self, distance_m: int) -> float:
        """
        거리에 따른 실효 지구력.
        거리 적성이 맞을수록 후반부 속도 저하가 줄어든다.
        """
        category = self._distance_to_category(distance_m)
        apt      = self.pedigree.distance_aptitude.get(category.value, 0.5)
        dist_mod = 0.80 + apt * 0.40   # 0.80~1.20 범위

        # 피로 누적이 지구력을 깎음
        fatigue_mod = 1.0 - (self.fatigue / 100) * 0.25

        return round(self.stamina * dist_mod * fatigue_mod, 2)

    def reveal_guts(self, trigger: str) -> dict:
        """
        극한 상황에서 근성이 드러난다.
        한 번에 조금씩 실제 _guts 값으로 수렴한다.

        trigger 종류:
          "runaway_comeback" — 도주 후에도 3착 이내
          "photo_win"        — 박빙 승리
          "pusher_whip"      — Pusher 기수 채찍 성공
          "exhaustion_burst" — 지구력 0 직전 스퍼트

        반환: 근성 변화 정보 (UI 표시용)
        """
        old_revealed = self.guts_revealed
        # 실제 값과의 차이만큼 조금씩 수렴
        gap   = self._guts - self.guts_revealed
        delta = gap * 0.35 + random.uniform(0.0, 0.05)
        self.guts_revealed = round(
            max(0.0, min(self._guts, self.guts_revealed + delta)), 3
        )

        # 근성이 충분히 드러나면 브리딩 레거시 스킬로 등록
        if self.guts_revealed >= 0.70 and "guts_bloodline" not in self.special_skills:
            self.special_skills.append("guts_bloodline")

        narrative = {
            "runaway_comeback": (
                f"{self.name}은(는) 도주 후 제압당하고도 포기하지 않았습니다. "
                f"이 말에게는 뭔가 특별한 것이 있습니다."
            ),
            "photo_win": (
                f"코 차이의 승부에서 {self.name}은(는) 한 발 더 내디뎠습니다."
            ),
            "pusher_whip": (
                f"기수의 추진에 응답하여 {self.name}이(가) 한계를 넘었습니다."
            ),
            "exhaustion_burst": (
                f"지쳐있음에도 {self.name}은(는) 멈추지 않았습니다."
            ),
        }.get(trigger, f"{self.name}의 저력이 드러났습니다.")

        return {
            "trigger":      trigger,
            "guts_before":  round(old_revealed, 2),
            "guts_after":   round(self.guts_revealed, 2),
            "narrative":    narrative,
            "skill_gained": "guts_bloodline" if self.guts_revealed >= 0.70 else None,
        }

    def guts_hint(self) -> str:
        """유저에게 보이는 근성 힌트 (수치는 숨김)"""
        g = self.guts_revealed
        if g == 0.0:
            return "아직 이 말의 진짜 저력은 알 수 없습니다."
        elif g < 0.30:
            return "평범하지 않은 무언가가 느껴지기 시작합니다."
        elif g < 0.55:
            return "극한 상황에서 남다른 면모를 보여주었습니다."
        elif g < 0.80:
            return "이 말의 근성은 확실합니다. 쉽게 포기하지 않습니다."
        else:
            return "타고난 투사입니다. 어떤 역경도 이 말을 멈추지 못합니다."
        """
        레이스 종료 후 처리:
        - 경력 업데이트
        - 피로도 증가
        - 기수 궁합 미세 업데이트 (경험 기반)
        - 심리 상태 변화 (성적에 따라)
        """
        self.race_count += 1
        self.earnings   += prize

        if finished == 1:
            self.win_count += 1
            self.mental_state = min(100.0, self.mental_state + 10.0)
        elif finished > 5:
            self.mental_state = max(0.0, self.mental_state - 5.0)

        # 레이스 후 피로 증가
        self.fatigue = min(100.0, self.fatigue + 25.0)
        self.fitness = max(0.0, self.fitness - 20.0)

        # 기수 궁합 누적 학습 (1위일수록 궁합 상승)
        if jockey_id:
            current    = self.jockey_affinity.get(jockey_id, 0.5)
            gain       = 0.05 if finished == 1 else (0.02 if finished <= 3 else -0.01)
            self.jockey_affinity[jockey_id] = round(max(0.0, min(1.0, current + gain)), 3)

    # ──────────────────────────────────────────
    # 내부 헬퍼
    # ──────────────────────────────────────────

    def _get_temperament_training_modifier(self, training_type: TrainingType) -> float:
        """기성에 따른 훈련 효율 보정"""
        modifiers = {
            Temperament.CALM:    1.00,  # 안정적, 평균 흡수
            Temperament.HOT:     1.15,  # 흡수는 빠르지만 피로도도 높음 (fatigue에서 처리)
            Temperament.LAZY:    0.75,  # 기본 훈련 효율 낮음
            Temperament.BRAVE:   1.05,  # 강한 훈련에 잘 반응
            Temperament.NERVOUS: 0.90,  # 긴장해서 집중 못함
        }
        modifier = modifiers.get(self.temperament, 1.0)

        # 나태한 말은 TRACK_WORK(모의 레이스)에선 자극받아 효율 상승
        if self.temperament == Temperament.LAZY and training_type == TrainingType.TRACK_WORK:
            modifier = 1.10

        return modifier

    def _get_temperament_race_noise(self) -> float:
        """
        기성에 따른 레이스 당일 랜덤 변동.
        '촉'과 '흐름'을 수치로 표현한 부분.
        """
        noise_ranges = {
            Temperament.CALM:    (-2.0,  2.0),   # 기복 작음
            Temperament.HOT:     (-8.0,  8.0),   # 기복 매우 큼
            Temperament.LAZY:    (-5.0,  1.0),   # 안 좋은 방향으로 치우침
            Temperament.BRAVE:   (-2.0,  3.0),   # 약간 긍정적 편향
            Temperament.NERVOUS: (-6.0,  4.0),   # 불안정
        }
        lo, hi = noise_ranges.get(self.temperament, (-3.0, 3.0))
        return round(random.uniform(lo, hi), 2)

    @staticmethod
    def _distance_to_category(distance_m: int) -> DistanceCategory:
        if distance_m < 1400:
            return DistanceCategory.SPRINT
        elif distance_m < 1800:
            return DistanceCategory.MILE
        elif distance_m < 2200:
            return DistanceCategory.INTERMEDIATE
        else:
            return DistanceCategory.LONG

    # ──────────────────────────────────────────
    # 표시용
    # ──────────────────────────────────────────

    def status_summary(self) -> dict:
        return {
            "name":             self.name,
            "age":              self.age,
            "temperament":      self.temperament.value,
            "speed":            round(self.speed, 1),
            "speed_ceiling":    self.speed_ceiling(),
            "stamina":          round(self.stamina, 1),
            "stamina_ceiling":  self.stamina_ceiling(),
            "acceleration":     round(self.acceleration, 1),
            "fitness":          round(self.fitness, 1),
            "fatigue":          round(self.fatigue, 1),
            "mental_state":     round(self.mental_state, 1),
            "best_surface":     self.pedigree.best_surface(),
            "best_distance":    self.pedigree.best_distance(),
            "race_record":      f"{self.race_count}전 {self.win_count}승",
            "earnings_man_yen": self.earnings,
        }

    def __repr__(self) -> str:
        return (
            f"Horse(name={self.name!r}, age={self.age}, "
            f"spd={self.speed:.1f}/{self.speed_ceiling():.1f}, "
            f"temperament={self.temperament.value})"
        )
