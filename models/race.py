"""
race.py — 6구간 레이스 시뮬레이터

구간 구조 (3000m 기준):
  1. 게이트    (출발)             — 기수 gate_skill, NERVOUS 체크
  2. 초반      (0~600m)           — RUNAWAY 체크, CONTROLLER 개입
  3. 중반전반  (600~1400m)        — 페이스 결정, TACTICIAN 스태미나 절약
  4. 중반후반  (1400~2200m)       — 마군 위치 선정, TACTICIAN positioning
  5. 직선진입  (2200m~300m 전)    — 지구력 한계 도달 체크
  6. 최종직선  (남은 300m)        — PUSHER 채찍, Guts 발동, 역전 가능

포트폴리오 데이터 포인트:
  - 각 구간 스코어가 독립 컬럼으로 저장 → feature engineering
  - jockey_type × phase → 상관관계 분석 소재
  - incident_type → 이상치 탐지 소재
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional

from models.enums import DistanceCategory, RaceGrade, SurfaceType, Temperament

if TYPE_CHECKING:
    from models.horse import Horse
    from models.staff import Jockey


# ────────────────────────────────────────────
# 이벤트 종류
# ────────────────────────────────────────────

class IncidentType(Enum):
    RUNAWAY         = "runaway"
    SUDDEN_STOP     = "sudden_stop"
    CROWD_TRAPPED   = "crowd_trapped"
    CROWD_ESCAPE    = "crowd_escape"
    STUMBLE         = "stumble"
    GUTS_BURST      = "guts_burst"      # 근성 발동 (긍정)
    PUSHER_BACKFIRE = "pusher_backfire"  # 역효과 (부정)


@dataclass
class RaceIncident:
    incident_type:   IncidentType
    phase:           int           # 1~6
    score_delta:     float         # 양수 = 이득, 음수 = 손해
    narrative:       str
    triggers_guts:   bool = False  # 근성 드러남 계기 여부


# ────────────────────────────────────────────
# 레이스 메타데이터
# ────────────────────────────────────────────

@dataclass
class Race:
    race_id:         str
    name:            str
    grade:           RaceGrade
    surface:         SurfaceType
    distance_m:      int
    field_size:      int
    weather:         str = "sunny"
    track_condition: str = "good"
    age_min:         int = 2
    age_max:         Optional[int] = None
    is_classic:      bool = False

    @property
    def distance_category(self) -> DistanceCategory:
        if self.distance_m < 1400:   return DistanceCategory.SPRINT
        elif self.distance_m < 1800: return DistanceCategory.MILE
        elif self.distance_m < 2200: return DistanceCategory.INTERMEDIATE
        else:                        return DistanceCategory.LONG

    @property
    def is_long(self) -> bool:
        return self.distance_m >= 2400

    @property
    def is_large_field(self) -> bool:
        return self.field_size >= 15


# ────────────────────────────────────────────
# 레이스 참가 엔트리
# ────────────────────────────────────────────

@dataclass
class RaceEntry:
    horse_id:           str
    horse_name:         str
    temperament:        str
    base_speed:         float
    base_stamina:       float
    acceleration:       float
    guts:               float      # 말의 실제 근성 (숨겨진 값 전달)
    fitness:            float
    fatigue:            float
    mental_state:       float
    bone_density:       float
    special_skills:     list[str]
    jockey_id:          str
    jockey_type:        str        # JockeyType.value
    jockey_gate_skill:  float
    jockey_control:     float
    jockey_patience:    float
    jockey_pace_reading: float
    jockey_positioning: float
    jockey_drive_power: float
    jockey_whip_timing: float
    jockey_affinity:    float
    preferred_pace:     str


@dataclass
class RaceEntryResult:
    entry:          RaceEntry
    final_score:    float
    finish_pos:     int
    phase_scores:   dict[str, float]   = field(default_factory=dict)
    incidents:      list[RaceIncident] = field(default_factory=list)
    guts_revealed:  bool               = False
    commentary:     str                = ""


# ────────────────────────────────────────────
# 6구간 레이스 시뮬레이터
# ────────────────────────────────────────────

class RaceSimulator:
    """
    6구간 시뮬레이터.

    각 구간은 독립적이며 이전 구간 결과가 다음 구간에 영향을 준다.
    (stamina_remaining이 구간을 거치며 소모되는 것이 핵심 상태)
    """

    # 구간별 기본 스태미나 소모 비율 (합계 = 1.0)
    STAMINA_DRAIN = {
        1: 0.05,   # 게이트
        2: 0.18,   # 초반
        3: 0.22,   # 중반전반
        4: 0.25,   # 중반후반
        5: 0.15,   # 직선진입
        6: 0.15,   # 최종직선
    }

    # 구간별 최종 스코어 가중치
    PHASE_WEIGHTS = {
        1: 0.08,
        2: 0.15,
        3: 0.18,
        4: 0.20,
        5: 0.17,
        6: 0.22,
    }

    def simulate(
        self, race: Race, entries: list[RaceEntry]
    ) -> list[RaceEntryResult]:
        results = [self._simulate_entry(race, e) for e in entries]
        results.sort(key=lambda r: r.final_score, reverse=True)
        for pos, r in enumerate(results, 1):
            r.finish_pos = pos
        return results

    # ── 말 한 마리 전체 레이스 ──────────────────

    def _simulate_entry(
        self, race: Race, e: RaceEntry
    ) -> RaceEntryResult:
        incidents:      list[RaceIncident] = []
        phase_scores:   dict[str, float]   = {}
        guts_revealed   = False

        # 스태미나 잔량 (0~1 비율로 추적)
        stamina_remaining = 1.0

        # ── Phase 1: 게이트 ─────────────────────
        p1, stamina_remaining, inc1 = self._phase_gate(
            race, e, stamina_remaining)
        incidents += inc1
        phase_scores["gate"] = round(p1, 2)

        # ── Phase 2: 초반 (RUNAWAY 구간) ────────
        p2, stamina_remaining, inc2 = self._phase_early(
            race, e, stamina_remaining)
        incidents += inc2
        phase_scores["early"] = round(p2, 2)

        # ── Phase 3: 중반전반 (TACTICIAN 절약) ──
        p3, stamina_remaining, inc3 = self._phase_mid_front(
            race, e, stamina_remaining)
        incidents += inc3
        phase_scores["mid_front"] = round(p3, 2)

        # ── Phase 4: 중반후반 (위치 선정) ───────
        p4, stamina_remaining, inc4 = self._phase_mid_back(
            race, e, stamina_remaining)
        incidents += inc4
        phase_scores["mid_back"] = round(p4, 2)

        # ── Phase 5: 직선진입 ────────────────────
        p5, stamina_remaining, inc5 = self._phase_pre_final(
            race, e, stamina_remaining)
        incidents += inc5
        phase_scores["pre_final"] = round(p5, 2)

        # ── Phase 6: 최종직선 (PUSHER + Guts) ──
        p6, guts_triggered, inc6 = self._phase_final(
            race, e, stamina_remaining)
        incidents += inc6
        phase_scores["final"] = round(p6, 2)
        if guts_triggered:
            guts_revealed = True

        # 가중 합산
        total = (
            p1 * self.PHASE_WEIGHTS[1] +
            p2 * self.PHASE_WEIGHTS[2] +
            p3 * self.PHASE_WEIGHTS[3] +
            p4 * self.PHASE_WEIGHTS[4] +
            p5 * self.PHASE_WEIGHTS[5] +
            p6 * self.PHASE_WEIGHTS[6]
        )

        # 마장·날씨 보정
        total *= self._condition_modifier(race)

        # 특수 스킬 보정
        total += self._skill_bonus(e, race, incidents)

        commentary = self._build_commentary(e, incidents, phase_scores)

        return RaceEntryResult(
            entry=e,
            final_score=round(total, 3),
            finish_pos=0,
            phase_scores=phase_scores,
            incidents=incidents,
            guts_revealed=guts_revealed,
            commentary=commentary,
        )

    # ── Phase 1: 게이트 출발 ───────────────────

    def _phase_gate(self, race, e, stam) -> tuple[float, float, list]:
        incidents = []
        score = e.base_speed * 0.5

        # 기수 gate_skill 보정
        score += (e.jockey_gate_skill - 0.5) * 6.0

        # NERVOUS 기성 → 출발 지연 위험
        if e.temperament == Temperament.NERVOUS.value:
            if random.random() < 0.22:
                penalty = random.uniform(4.0, 10.0)
                score  -= penalty
                incidents.append(RaceIncident(
                    IncidentType.SUDDEN_STOP, 1, -penalty,
                    f"[게이트 거부] {e.horse_name}이(가) 출발을 주저했습니다. -{penalty:.1f}pt",
                ))

        stam -= self.STAMINA_DRAIN[1]
        return max(0.0, score), stam, incidents

    # ── Phase 2: 초반 — RUNAWAY 구간 ──────────

    def _phase_early(self, race, e, stam) -> tuple[float, float, list]:
        incidents = []
        score = e.base_speed

        # 도주 발동 확률
        runaway_prob = self._runaway_probability(e)
        if random.random() < runaway_prob:
            # CONTROLLER 기수의 제어 개입
            recovery = self._controller_recovery(e)
            base_pen = 20.0
            net_pen  = base_pen * (1.0 - recovery)

            score -= net_pen
            incidents.append(RaceIncident(
                IncidentType.RUNAWAY, 2, -net_pen,
                f"[도주] {e.horse_name} 기본페널티-{base_pen:.0f}pt "
                f"→ {e.jockey_type}기수 회복{recovery*100:.0f}% "
                f"→ 실제-{net_pen:.1f}pt",
                triggers_guts=(net_pen < 10.0),  # 잘 회복하면 근성 확인 계기
            ))

        # 페이스 전략 (선행마는 초반 유리)
        if e.preferred_pace == "front":
            score += 4.0
        elif e.preferred_pace == "back":
            score -= 2.0

        stam -= self.STAMINA_DRAIN[2]
        return max(0.0, score), stam, incidents

    def _runaway_probability(self, e: RaceEntry) -> float:
        if e.temperament not in (Temperament.HOT.value, Temperament.NERVOUS.value):
            return 0.0
        base = 0.06
        base += (1.0 - e.jockey_affinity) * 0.14
        base += max(0.0, (60.0 - e.mental_state) / 100 * 0.10)
        # CONTROLLER 기수는 발동 확률 자체를 낮춤
        if e.jockey_type == "controller":
            base *= (1.0 - e.jockey_control * 0.40)
        return round(min(0.42, base), 4)

    def _controller_recovery(self, e: RaceEntry) -> float:
        """도주 발동 후 기수의 회복률"""
        if e.jockey_type == "controller":
            raw = e.jockey_control * 0.60 + e.jockey_patience * 0.30
        else:
            raw = e.jockey_control * 0.25 + 0.20
        noise = random.uniform(-0.08, 0.08)
        return round(max(0.0, min(0.92, raw + e.jockey_affinity * 0.08 + noise)), 3)

    # ── Phase 3: 중반전반 — TACTICIAN 절약 ────

    def _phase_mid_front(self, race, e, stam) -> tuple[float, float, list]:
        incidents = []

        # 페이스 체감 — 하이 페이스 판정
        is_high_pace = race.distance_m >= 2000 and random.random() < 0.45

        # TACTICIAN 스태미나 절약
        if e.jockey_type == "tactician" and is_high_pace:
            save   = e.jockey_pace_reading * 0.18
            stam   = min(1.0, stam + save)   # 소모 억제

        drain  = self.STAMINA_DRAIN[3] * (1.0 - stam * 0.1)
        stam  -= drain

        score  = e.base_stamina * stam
        score += (e.jockey_pace_reading - 0.5) * 4.0

        return max(0.0, score), max(0.0, stam), incidents

    # ── Phase 4: 중반후반 — 위치 선정 ─────────

    def _phase_mid_back(self, race, e, stam) -> tuple[float, float, list]:
        incidents = []
        score = e.base_stamina * stam

        # 마군 밀집 체크
        is_crowded = race.field_size >= 14
        if is_crowded:
            # TACTICIAN의 positioning — 탈출 판정
            if e.jockey_type == "tactician":
                escaped = e.jockey_positioning > random.random() * 0.85
            else:
                escaped = random.random() < (e.jockey_positioning * 0.55)

            if escaped:
                score += 3.0
                incidents.append(RaceIncident(
                    IncidentType.CROWD_ESCAPE, 4, +3.0,
                    f"[마군 탈출] {e.horse_name} 빈 공간 발견 +3.0pt",
                ))
            else:
                penalty = random.uniform(2.0, 6.0)
                score  -= penalty
                # NERVOUS 말은 패닉 추가 페널티
                if e.temperament == Temperament.NERVOUS.value:
                    score -= 2.0
                incidents.append(RaceIncident(
                    IncidentType.CROWD_TRAPPED, 4, -penalty,
                    f"[마군 갇힘] {e.horse_name} -{penalty:.1f}pt",
                ))

        stam -= self.STAMINA_DRAIN[4]
        return max(0.0, score), max(0.0, stam), incidents

    # ── Phase 5: 직선진입 ───────────────────────

    def _phase_pre_final(self, race, e, stam) -> tuple[float, float, list]:
        incidents = []

        score  = e.base_stamina * stam * 0.9 + e.acceleration * 0.1
        stam  -= self.STAMINA_DRAIN[5]

        # 발 헛딛음 (피로·골밀도)
        if e.fatigue > 65 and random.random() < (1.0 - e.bone_density) * 0.20:
            penalty = random.uniform(2.0, 5.0)
            score  -= penalty
            incidents.append(RaceIncident(
                IncidentType.STUMBLE, 5, -penalty,
                f"[발 헛딛음] {e.horse_name} 피로 누적 -{penalty:.1f}pt",
            ))

        return max(0.0, score), max(0.0, stam), incidents

    # ── Phase 6: 최종직선 — PUSHER + Guts ─────

    def _phase_final(
        self, race, e, stam
    ) -> tuple[float, bool, list]:
        """
        이 구간이 핵심이다.
        스태미나가 바닥나도 Guts가 높으면 버틴다.
        PUSHER의 채찍이 성공하면 Guts를 120% 폭발시킨다.
        """
        incidents  = []
        guts_fired = False

        # 기본 가속력 스코어
        score = e.acceleration * (0.5 + stam * 0.5)

        # PUSHER 최종 스퍼트 판정
        pusher_result = self._pusher_final_push(e)
        score    += pusher_result["score_bonus"]

        if pusher_result["guts_trigger"]:
            guts_fired = True
            # 근성 발동: 스태미나 무시하고 추가 폭발
            guts_extra = e.guts * 15.0
            score     += guts_extra
            incidents.append(RaceIncident(
                IncidentType.GUTS_BURST, 6, +guts_extra,
                f"[근성 발동] {e.horse_name} 한계를 넘었습니다! "
                f"+{guts_extra:.1f}pt",
                triggers_guts=True,
            ))

        if pusher_result["backfire"]:
            score -= pusher_result["score_bonus"] * 1.5
            incidents.append(RaceIncident(
                IncidentType.PUSHER_BACKFIRE, 6,
                -pusher_result["score_bonus"] * 1.5,
                f"[역효과] {e.horse_name} 컨디션 부족으로 과잉 채찍에 위축 ",
            ))

        # 도주 후 재스퍼트 보너스 (오르페브르 효과)
        had_runaway = any(
            i.incident_type == IncidentType.RUNAWAY for i in []
        )

        # special_skills 반영
        if "iron_will" in e.special_skills or "iron_will+" in e.special_skills:
            mult = 1.25 if "iron_will+" in e.special_skills else 1.15
            score *= mult

        # 노이즈 ('촉'과 '흐름'의 불확실성)
        noise = random.uniform(-3.0, 3.0)
        score += noise

        return max(0.0, score), guts_fired, incidents

    def _pusher_final_push(self, e: RaceEntry) -> dict:
        if e.jockey_type == "pusher":
            timing_ok = random.random() < e.jockey_whip_timing
            if timing_ok:
                boost = e.guts * 15.0 * e.jockey_drive_power
                backfire = e.fitness < 45 and e.jockey_drive_power > 0.75
                return {"score_bonus": round(boost, 2),
                        "guts_trigger": True, "backfire": backfire}
            else:
                return {"score_bonus": round(e.jockey_drive_power * 3.0, 2),
                        "guts_trigger": False, "backfire": False}
        else:
            return {"score_bonus": round(e.jockey_drive_power * 2.0, 2),
                    "guts_trigger": False, "backfire": False}

    # ── 보정 ───────────────────────────────────

    def _condition_modifier(self, race: Race) -> float:
        track = {"good": 1.00, "yielding": 0.97, "soft": 0.93, "heavy": 0.88}
        weather = {"sunny": 1.00, "cloudy": 0.99, "rainy": 0.96, "heavy_rain": 0.91}
        return track.get(race.track_condition, 1.0) * weather.get(race.weather, 1.0)

    def _skill_bonus(
        self, e: RaceEntry, race: Race, incidents: list[RaceIncident]
    ) -> float:
        bonus = 0.0
        skills = e.special_skills

        if "upset_dna" in skills and e.fitness < 50:
            bonus += 5.0   # 저인기 보너스 (popularity와 연동 예정)

        if "crowd_king" in skills and race.is_large_field:
            bonus += 3.0
        if "crowd_king+" in skills and race.is_large_field:
            bonus += 5.0

        if "comeback" in skills:
            had_runaway = any(i.incident_type == IncidentType.RUNAWAY
                              for i in incidents)
            if had_runaway:
                bonus += 6.0   # 도주 후 rage_bonus 강화

        if "endurance_gene" in skills and race.is_long:
            bonus += 4.0

        if "sprint_burst" in skills and race.distance_m < 1400:
            bonus += 8.0

        return bonus

    def _build_commentary(
        self,
        e: RaceEntry,
        incidents: list[RaceIncident],
        phase_scores: dict,
    ) -> str:
        lines = [inc.narrative for inc in incidents
                 if inc.incident_type != IncidentType.CROWD_ESCAPE or
                 abs(inc.score_delta) >= 3.0]
        if not lines:
            lines = [f"{e.horse_name}: 이변 없이 레이스를 마쳤습니다."]
        return " | ".join(lines)

    # ── 경쟁마 생성 ────────────────────────────

    def generate_rivals(self, race: Race) -> list[RaceEntry]:
        grade_range = {
            "g1": (78, 92), "g2": (70, 83),
            "g3": (63, 76), "open": (55, 68), "maiden": (40, 58),
        }
        lo, hi = grade_range.get(race.grade.value, (55, 70))

        from models.staff import JockeyType
        jt_list = [jt.value for jt in JockeyType]

        rivals = []
        for i in range(race.field_size - 1):
            spd = random.uniform(lo, hi)
            jt  = random.choice(jt_list)
            rivals.append(RaceEntry(
                horse_id=f"rival_{i}", horse_name=f"경쟁마{i+1:02d}",
                temperament=Temperament.CALM.value,
                base_speed=spd, base_stamina=spd*0.95,
                acceleration=spd*0.90,
                guts=random.uniform(0.3, 0.7),
                fitness=random.uniform(75, 92),
                fatigue=random.uniform(5, 28),
                mental_state=random.uniform(68, 88),
                bone_density=random.uniform(0.62, 0.82),
                special_skills=[],
                jockey_id=f"j_r{i}", jockey_type=jt,
                jockey_gate_skill=random.uniform(0.50, 0.82),
                jockey_control=random.uniform(0.40, 0.75),
                jockey_patience=random.uniform(0.40, 0.75),
                jockey_pace_reading=random.uniform(0.40, 0.78),
                jockey_positioning=random.uniform(0.40, 0.75),
                jockey_drive_power=random.uniform(0.40, 0.78),
                jockey_whip_timing=random.uniform(0.40, 0.75),
                jockey_affinity=random.uniform(0.45, 0.80),
                preferred_pace=random.choice(["front", "mid", "back"]),
            ))
        return rivals
