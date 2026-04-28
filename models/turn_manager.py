"""
turn_manager.py — 게임 핵심 루프

1턴 = 2주일. 매 턴 구조:
  1. 주간 리포트 생성  → 유저에게 정보 전달 (불완전한 정보!)
  2. 유저 판단        → PlayerAction 입력
  3. 턴 처리          → 훈련·케어·레이스 적용
  4. 결과 생성        → 다음 턴으로

핵심 설계 원칙:
  "조언자들이 서로 다른 말을 한다."
  조교사, 관리사, AI 어드바이저의 메시지가 일치하지 않을 때
  유저의 판단력이 시험받는다.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from models.ai_advisor import AIAdvisor
from models.enums import TrainingType
from models.horse import Horse, TrainingRecord
from models.owner import Owner
from models.race import Race, RaceEntry, RaceSimulator
from models.staff import Groom, Jockey, Trainer


# ────────────────────────────────────────────
# 조언자 메시지
# ────────────────────────────────────────────

@dataclass
class AdvisorMessage:
    """
    각 조언자가 유저에게 보내는 메시지.
    urgency가 높을수록 UI에서 강조 표시.
    """
    sender:           str    # "조교사 Yamamoto", "관리사 Tanaka", "AI 어드바이저"
    urgency:          str    # "일반" / "주의" / "긴급"
    content:          str    # 자연어 메시지
    suggested_action: str    # "훈련 강화" / "휴양" / "레이스 출전" 등


# ────────────────────────────────────────────
# 주간 리포트 (유저가 보는 것)
# ────────────────────────────────────────────

@dataclass
class WeeklyReport:
    """
    턴 시작 시 유저에게 전달되는 정보 패키지.

    설계 의도:
      - 각 조언자의 메시지가 서로 다를 수 있다
      - 수치(피로도, 잠재력)는 직접 보이지 않는다
      - 유저는 텍스트 신호를 해석해 판단해야 한다
    """
    week:             int
    season:           int
    horse_name:       str
    messages:         list[AdvisorMessage]
    available_races:  list[dict]       # 이번 턴 출전 가능한 레이스 목록
    budget:           int
    fame_tier:        str

    def display(self) -> str:
        """터미널 출력용 요약"""
        lines = [
            f"\n{'─'*55}",
            f"  시즌 {self.season} / {self.week}주차  |  "
            f"자금: {self.budget:,}만엔  |  명성: {self.fame_tier}",
            f"  ▶ {self.horse_name}",
            f"{'─'*55}",
        ]
        for msg in self.messages:
            icon = {"일반": "  ", "주의": "⚠ ", "긴급": "🚨"}[msg.urgency]
            lines.append(f"{icon}[{msg.sender}]")
            lines.append(f"   {msg.content}")
            lines.append(f"   → 추천: {msg.suggested_action}")
            lines.append("")

        if self.available_races:
            lines.append("  출전 가능 레이스:")
            for r in self.available_races:
                lines.append(
                    f"    • {r['name']} ({r['grade']}) "
                    f"{r['distance_m']}m  상금:{r['prize']:,}만엔"
                )
        return "\n".join(lines)


# ────────────────────────────────────────────
# 플레이어 행동
# ────────────────────────────────────────────

@dataclass
class PlayerAction:
    """
    유저가 이번 턴에 내리는 결정.
    단순해 보이지만 이 안에 모든 판단이 담겨 있다.
    """
    training_type:  TrainingType          # REST 선택 시 휴양
    enter_race_id:  Optional[str] = None  # 출전할 레이스 ID (없으면 None)
    jockey_id:      Optional[str] = None  # 배정할 기수 ID


# ────────────────────────────────────────────
# 턴 결과
# ────────────────────────────────────────────

@dataclass
class TurnResult:
    week:           int
    horse_name:     str
    training_delta: dict          # 능력치 변화량
    care_result:    dict          # 관리 결과
    race_result:    Optional[dict] = None
    incidents:      list[str]     = field(default_factory=list)
    season_ended:   bool          = False
    horse_retired:  bool          = False
    retirement_reason: str        = ""


# ────────────────────────────────────────────
# 핵심: 턴 매니저
# ────────────────────────────────────────────

class TurnManager:
    """
    한 턴(2주)을 처리하는 게임 엔진.

    horse, trainer, groom, jockey, owner 를 받아
    PlayerAction 하나로 턴을 진행하고 결과를 반환한다.
    """

    def __init__(
        self,
        horse:   Horse,
        trainer: Trainer,
        groom:   Groom,
        owner:   Owner,
        jockeys: dict[str, Jockey],   # jockey_id → Jockey
        race_calendar: list[Race],     # 이번 시즌 레이스 일정
    ):
        self.horse    = horse
        self.trainer  = trainer
        self.groom    = groom
        self.owner    = owner
        self.jockeys  = jockeys
        self.calendar = race_calendar

        self.current_week   = 1
        self.current_season = 1
        self.advisor        = AIAdvisor()
        self.simulator      = RaceSimulator()

    # ── 주간 리포트 생성 ────────────────────────

    def generate_report(self) -> WeeklyReport:
        """
        이번 턴 시작 시 유저에게 전달할 리포트를 생성.
        핵심: 조언자들이 서로 다른 시각으로 말한다.
        """
        messages: list[AdvisorMessage] = []

        # 1. 조교사 메시지
        messages.append(self._trainer_message())

        # 2. 관리사 메시지
        messages.append(self._groom_message())

        # 3. AI 어드바이저 메시지
        messages.append(self._advisor_message())

        # 이번 턴 출전 가능 레이스
        available = []
        for r in self._races_this_turn():
            venue = getattr(r, 'venue', None)
            available.append({
                "race_id":      r.race_id,
                "name":         r.name,
                "grade":        r.grade.value,
                "distance_m":   r.distance_m,
                "surface":      r.surface.value,
                "prize":        self._race_prize(r),
                "prize_base":   getattr(r, 'prize_base', 50),
                "field_size":   getattr(r, 'field_size', 14),
                "venue_key":    getattr(r, 'venue_key', 'tokyo'),
                "venue_name":   venue.name if venue else "도쿄 경마장",
                "venue_short":  venue.short if venue else "도쿄",
                "venue_intro":  venue.special_note if venue else "",
                "description":  getattr(r, 'description', ''),
                "is_classic":   getattr(r, 'is_classic', False),
            })

        return WeeklyReport(
            week=self.current_week,
            season=self.current_season,
            horse_name=self.horse.name,
            messages=messages,
            available_races=available,
            budget=self.owner.budget,
            fame_tier=self.owner.fame_tier(),
        )

    def _trainer_message(self) -> AdvisorMessage:
        """
        조교사 관점: 훈련 효율과 성장 가능성에 집중.
        컨디션이 나빠도 '조금 더 밀어붙이자'는 성향.
        """
        h = self.horse

        # 조교사는 잠재력 대비 현재 수준을 본다
        speed_ratio = h.speed / h.speed_ceiling()

        if speed_ratio < 0.55:
            content  = (
                f"{h.name}은(는) 아직 잠재력의 {speed_ratio*100:.0f}%밖에 "
                f"발휘하지 못하고 있습니다. 지금이 훈련 성과가 가장 크게 나오는 시기입니다."
            )
            suggested = "갤럽 훈련 강화"
            urgency   = "일반"
        elif h.fatigue > 60:
            content  = (
                f"피로 징후가 보이긴 하지만 {h.name}의 성장세가 좋습니다. "
                f"강도를 약간 낮춰 인터벌 훈련으로 전환하는 게 어떨까요."
            )
            suggested = "인터벌 훈련 (중강도)"
            urgency   = "주의"
        else:
            content  = (
                f"{h.name}의 컨디션이 양호합니다. "
                f"이번 주 트랙 워크로 실전 감각을 올릴 좋은 타이밍입니다."
            )
            suggested = "트랙 워크"
            urgency   = "일반"

        return AdvisorMessage(
            sender=f"조교사 {self.trainer.name}",
            urgency=urgency,
            content=content,
            suggested_action=suggested,
        )

    def _groom_message(self) -> AdvisorMessage:
        """
        관리사 관점: 말의 현재 몸 상태와 심리에 집중.
        성장보다 '지금 이 순간의 안전'을 우선시하는 성향.
        """
        h      = self.horse
        bond   = self.groom.bond_status(h.name)

        # 부상 경보 체크
        warning = self.groom.injury_early_warning(
            horse_fatigue=h.fatigue,
            horse_injury_risk=h.fatigue / 100 * 0.6,
            horse_id=h.name,
        )

        if warning:
            return AdvisorMessage(
                sender=f"관리사 {self.groom.name}",
                urgency="긴급",
                content=warning + f" (현재 유대감: {bond})",
                suggested_action="즉시 방목",
            )

        if h.mental_state < 55:
            content  = (
                f"{h.name}이(가) 요즘 예민해 보입니다. "
                f"아침 손질 시 평소보다 긴장하는 모습이 보입니다. "
                f"유대감 상태: '{bond}'"
            )
            suggested = "가벼운 운동 + 방목 혼용"
            urgency   = "주의"
        elif h.fatigue > 50:
            content  = (
                f"{h.name}의 몸 상태는 괜찮지만 누적 피로가 느껴집니다. "
                f"훈련 강도를 높이기 전에 한 턴 쉬는 것을 권장합니다. "
                f"유대감 상태: '{bond}'"
            )
            suggested = "경량 훈련 또는 휴양"
            urgency   = "주의"
        else:
            content  = (
                f"{h.name}의 컨디션이 좋습니다. 식욕도 왕성하고 "
                f"조교 후 회복도 빠릅니다. 유대감 상태: '{bond}'"
            )
            suggested = "현재 계획 유지"
            urgency   = "일반"

        return AdvisorMessage(
            sender=f"관리사 {self.groom.name}",
            urgency=urgency,
            content=content,
            suggested_action=suggested,
        )

    def _advisor_message(self) -> AdvisorMessage:
        """AI 어드바이저: 수치 기반 리스크 분석. 가장 객관적이지만 가장 냉정하다."""
        result = self.advisor.analyze(self.horse)

        urgency_map = {
            "낮음": "일반",
            "주의": "주의",
            "위험": "주의",
            "위기": "긴급",
        }

        return AdvisorMessage(
            sender="AI 어드바이저",
            urgency=urgency_map[result["risk_level"]],
            content=result["advice_text"],
            suggested_action={
                "train": "정상 훈련",
                "light": "경량 훈련",
                "rest":  "방목",
            }.get(result["recommendation"], "현상 유지"),
        )

    # ── 턴 처리 ─────────────────────────────────

    def advance_turn(self, action: PlayerAction) -> TurnResult:
        """
        유저의 PlayerAction을 받아 한 턴을 처리한다.

        처리 순서:
          1. 지출 처리 (주급 등)
          2. 훈련 or 휴양 적용
          3. 관리사 케어 적용
          4. 레이스 실행 (출전 선택 시)
          5. 말 상태 점검 (은퇴 조건)
          6. 경험치 누적
          7. 다음 턴으로
        """
        incidents: list[str] = []

        # 1. 지출 처리
        salary_total = (
            self.trainer.weekly_salary +
            self.groom.weekly_salary +
            sum(j.weekly_salary for j in self.jockeys.values())
        ) * 2   # 2주치

        stable_cost = 30 * 2   # 말 1마리 × 2주
        total_expense = salary_total + stable_cost
        self.owner.pay(total_expense, "주급·마방비")

        # 2. 훈련 or 휴양
        if action.training_type == TrainingType.REST:
            self.horse.rest()
            training_delta = {
                "speed_gained": 0, "stamina_gained": 0,
                "acceleration_gained": 0,
                "fatigue_now": round(self.horse.fatigue, 1),
                "fitness_now": round(self.horse.fitness, 1),
            }
        else:
            mult = self.trainer.training_multiplier(
                action.training_type,
                self.horse.pedigree.best_surface(),
                self.horse.pedigree.best_distance(),
            )
            # 나이별 훈련 효율 적용
            age_mult = getattr(self, 'age_training_mult', 1.0)
            # 기성별 훈련 배율 적용
            temp_mult = getattr(self.horse, '_temp_train_mult', 1.0)
            # 조교사 전문 분야 시너지 (+25%)
            spec_mult = 1.0
            t_surf = getattr(self.trainer, 'specialty_surface', None)
            t_dist = getattr(self.trainer, 'specialty_distance', None)
            horse_surf = self.horse.pedigree.best_surface()
            horse_dist = self.horse.pedigree.best_distance()
            if t_surf and t_surf != "any" and t_surf == horse_surf:
                spec_mult += 0.25
            if t_dist and t_dist != "any" and t_dist == horse_dist:
                spec_mult += 0.25

            mult = round(mult * age_mult * temp_mult * spec_mult, 3)
            # 기본 훈련 수치 × 조교사 효율
            base_gains = self._base_training_gains(action.training_type)
            record = TrainingRecord(
                week=self.current_week,
                training_type=action.training_type,
                trainer_skill=self.trainer.true_skill,
                speed_delta=       base_gains["speed"]   * mult,
                stamina_delta=     base_gains["stamina"] * mult,
                acceleration_delta=base_gains["accel"]   * mult,
                fatigue_added=     base_gains["fatigue"],
            )

            # 돌발 행동 체크
            incident_msg = self.groom.check_temperament_incident(
                self.horse.temperament.value, self.horse.name
            )
            if incident_msg:
                incidents.append(incident_msg)
                # 훈련 효율 30% 감소
                record.speed_delta        *= 0.70
                record.stamina_delta      *= 0.70
                record.acceleration_delta *= 0.70

            training_delta = self.horse.apply_training(record)

            # ── 신규 훈련 특수 효과 적용 ──────────────────
            # 적성 상승 (단거리 대시 / 장거리 캔터 / 더트 훈련)
            apt_key  = base_gains.get("aptitude_key")
            apt_gain = base_gains.get("aptitude_gain", 0.0)
            if apt_key and apt_gain > 0:
                if apt_key == "dirt_surface":
                    cur = self.horse.pedigree.surface_aptitude.get("dirt", 0.55)
                    self.horse.pedigree.surface_aptitude["dirt"] = round(
                        min(0.99, cur + apt_gain * mult), 3)
                elif apt_key in ("sprint", "mile", "intermediate", "long"):
                    cur = self.horse.pedigree.distance_aptitude.get(apt_key, 0.60)
                    self.horse.pedigree.distance_aptitude[apt_key] = round(
                        min(0.99, cur + apt_gain * mult), 3)

            # 멘탈 케어 — 정신력 직접 회복
            mental_gain = base_gains.get("mental", 0)
            if mental_gain > 0:
                self.horse.mental_state = min(100.0,
                    self.horse.mental_state + mental_gain * mult)

            # 합동 훈련 — 현재 레이스에 배정된 기수와의 궁합 상승
            affinity_bonus = base_gains.get("affinity_bonus", 0.0)
            if affinity_bonus > 0:
                # 보유 기수 전체 궁합 소폭 상승
                for jid in self.jockeys:
                    cur = self.horse.jockey_affinity.get(jid, 0.50)
                    self.horse.jockey_affinity[jid] = round(
                        min(1.0, cur + affinity_bonus), 3)

        # 3. 관리사 케어
        care_result = self.groom.end_of_turn_care(
            horse_fitness=   self.horse.fitness,
            horse_fatigue=   self.horse.fatigue,
            horse_mental=    self.horse.mental_state,
            horse_temperament=self.horse.temperament.value,
            horse_id=        self.horse.name,
        )
        # 조교사 컨디션 관리 보너스
        cond_bonus = getattr(self.trainer, "conditioning_bonus", 0.0)
        care_result["fatigue_recovery"] = round(
            care_result["fatigue_recovery"] * (1.0 + cond_bonus * 0.5), 2)
        care_result["fitness_gain"] = round(
            care_result.get("fitness_gain", 0) * (1.0 + cond_bonus * 0.3), 2)

        # 관리사-기성 궁합 시너지
        horse_temp = self.horse.temperament.value
        groom_affinity = getattr(self.groom, 'temperament_affinity', [])
        if horse_temp in groom_affinity:
            # 궁합 맞음: 회복 +20%, 정신력 추가 회복
            care_result["fatigue_recovery"] = round(
                care_result["fatigue_recovery"] * 1.20, 2)
            care_result["fitness_gain"] = round(
                care_result.get("fitness_gain", 0) * 1.20, 2)
            self.horse.mental_state = min(100.0, self.horse.mental_state + 2.0)
        else:
            # 궁합 안 맞음: 돌발 확률 증가 (incident_rate에 반영)
            horse_incident_rate = getattr(self.horse, '_incident_rate', 1.0)
            self.horse._incident_rate = min(2.0, horse_incident_rate * 1.05)

        # 케어 효과를 말에게 반영
        self.horse.fatigue      = max(0.0, self.horse.fatigue    - care_result["fatigue_recovery"])
        self.horse.fitness      = min(100.0, self.horse.fitness  + care_result["fitness_recovery"])
        self.horse.mental_state = min(100.0, self.horse.mental_state + care_result["mental_recovery"])

        # 4. 레이스 실행
        race_result = None
        if action.enter_race_id and action.jockey_id:
            race_result = self._run_race(action.enter_race_id, action.jockey_id)

        # 5. 은퇴 조건 점검
        retired, reason = self._check_retirement()

        # 6. 경험치 누적
        self.trainer.gain_experience()
        self.groom.gain_experience()

        # 7. 주차 진행
        self.current_week += 1
        season_ended = self.current_week > 26   # 26턴 = 1시즌

        if season_ended:
            self.current_week    = 1
            self.current_season += 1
            self.owner.seasons_played += 1

        return TurnResult(
            week=self.current_week - 1,
            horse_name=self.horse.name,
            training_delta=training_delta,
            care_result=care_result,
            race_result=race_result,
            incidents=incidents,
            season_ended=season_ended,
            horse_retired=retired,
            retirement_reason=reason,
        )

    # ── 레이스 실행 ────────────────────────────

    def _run_race(self, race_id: str, jockey_id: str) -> dict:
        race   = next((r for r in self.calendar if r.race_id == race_id), None)
        jockey = self.jockeys.get(jockey_id)
        if not race or not jockey:
            return {"error": "레이스 또는 기수를 찾을 수 없습니다."}

        h = self.horse
        my_entry = RaceEntry(
            horse_id=        h.name,
            horse_name=      h.name,
            temperament=     h.temperament.value,
            base_speed=      h.race_day_speed(race.surface, jockey_id),
            base_stamina=    h.race_day_stamina(race.distance_m),
            acceleration=    h.acceleration,
            fitness=         h.fitness,
            fatigue=         h.fatigue,
            mental_state=    h.mental_state,
            bone_density=    h.conformation.bone_density,
            jockey_id=       jockey_id,
            jockey_race_iq=  jockey.race_iq,
            jockey_gate_skill=jockey.gate_skill,
            jockey_clutch=   jockey.clutch_factor,
            jockey_affinity= h.jockey_affinity.get(jockey_id, 0.5),
            preferred_pace=  jockey.preferred_pace,
        )

        # 경쟁마 자동 생성
        rivals = self._generate_rivals(race)
        results = self.simulator.simulate(race, [my_entry] + rivals)

        my_result = next(r for r in results if r.entry.horse_id == h.name)
        finish    = my_result.finish_pos
        prize     = self._calc_prize(race, finish)

        # 결과 반영
        h.after_race(finish, prize, jockey_id)
        self.owner.receive(prize, f"{race.name} {finish}착 상금")
        if race.grade.value in ("g1", "g2"):
            fame_gain = {"g1": 30, "g2": 15}.get(race.grade.value, 5) if finish == 1 else 3
            self.owner.add_fame(fame_gain)
        if race.grade.value == "g1" and finish == 1:
            self.owner.g1_wins += 1

        jockey.record_ride(won=(finish == 1))

        return {
            "race_name":  race.name,
            "finish_pos": finish,
            "field_size": race.field_size,
            "prize":      prize,
            "commentary": my_result.commentary,
            "incidents":  [inc.narrative for inc in my_result.incidents],
        }

    # ── 헬퍼들 ────────────────────────────────

    def _base_training_gains(self, t: TrainingType) -> dict:
        """훈련 종류별 기본 수치 변화 (조교사 효율 곱하기 전)"""
        table = {
            TrainingType.GALLOP:      {"speed": 3.0, "stamina": 1.0, "accel": 0.8, "fatigue": 18, "mental": 0},
            TrainingType.INTERVAL:    {"speed": 1.0, "stamina": 3.5, "accel": 0.5, "fatigue": 15, "mental": 0},
            TrainingType.GATE:        {"speed": 0.5, "stamina": 0.5, "accel": 2.0, "fatigue": 10, "mental": 2},
            TrainingType.TRACK_WORK:  {"speed": 2.0, "stamina": 2.0, "accel": 2.5, "fatigue": 22, "mental": 3},
            TrainingType.REST:        {"speed": 0,   "stamina": 0,   "accel": 0,   "fatigue": 0,  "mental": 0},
            # ── 신규 훈련 ────────────────────────────────────
            TrainingType.SPRINT_DASH:    {"speed": 4.5, "stamina": 0.5, "accel": 1.5, "fatigue": 20, "mental": 0,
                                          "aptitude_key": "sprint", "aptitude_gain": 0.015},
            TrainingType.LONG_CANTER:    {"speed": 0.8, "stamina": 4.5, "accel": 0.3, "fatigue": 14, "mental": 1,
                                          "aptitude_key": "long",   "aptitude_gain": 0.015},
            TrainingType.MENTAL_CARE:    {"speed": 0.3, "stamina": 0.3, "accel": 0.2, "fatigue": -5, "mental": 15},
            TrainingType.DIRT_TRAINING:  {"speed": 1.5, "stamina": 1.5, "accel": 2.0, "fatigue": 16, "mental": 0,
                                          "aptitude_key": "dirt_surface", "aptitude_gain": 0.02},
            TrainingType.JOINT_TRAINING: {"speed": 1.5, "stamina": 1.5, "accel": 1.5, "fatigue": 18, "mental": 5,
                                          "affinity_bonus": 0.03},
        }
        return table.get(t, {"speed": 1, "stamina": 1, "accel": 1, "fatigue": 15, "mental": 0})


    def _is_eligible(self, race) -> tuple[bool, str]:
        """
        출전 자격 판정.
        JRA 클래스 제도 기반 단순화 버전.

        DEBUT/MAIDEN → 미승리 말만
        PRE_OP       → 1승 이상
        OPEN         → 2승 이상 OR PRE_OP 1승 이상
        G3           → OPEN 이상 1승 이상 OR G3 출전 경험
        G2           → G3 이상 1승 이상
        G1           → G2 이상 1승 이상 OR G1 직접 출전 자격 (클래식)
        """
        h   = self.horse
        gv  = race.grade.value   # "debut"/"maiden"/"pre_op"/"open"/"g3"/"g2"/"g1"
        gw  = getattr(h, 'grade_wins',   {})
        ge  = getattr(h, 'grade_entries', {})

        total_wins = h.win_count

        if gv in ("debut",):
            # 신마전: 데뷔 전 말만
            if h.race_count > 0:
                return False, "신마전은 데뷔 전 말만 출전 가능합니다."
            return True, ""

        if gv == "maiden":
            # 미승리전: 미승리 말만
            if total_wins >= 1:
                return False, "미승리전은 아직 우승이 없는 말만 출전 가능합니다."
            return True, ""

        if gv == "pre_op":
            if total_wins < 1:
                return False, f"PRE_OP 출전에는 1승 이상 필요합니다. (현재 {total_wins}승)"
            return True, ""

        if gv == "open":
            if total_wins < 2:
                return False, f"오픈 출전에는 2승 이상 필요합니다. (현재 {total_wins}승)"
            return True, ""

        if gv == "g3":
            # G3: 오픈 이상에서 1승 이상
            high_wins = sum(gw.get(g,0) for g in ("open","g3","g2","g1","pre_op"))
            if high_wins < 1 and total_wins < 3:
                return False, f"G3 출전에는 오픈급 이상 1승 또는 3승 이상 필요합니다."
            return True, ""

        if gv == "g2":
            # G2: G3 이상 1승
            high_wins = sum(gw.get(g,0) for g in ("g3","g2","g1"))
            if high_wins < 1:
                open_wins = sum(gw.get(g,0) for g in ("open","pre_op","g3","g2","g1"))
                if open_wins < 2:
                    return False, "G2 출전에는 G3 이상 우승 또는 오픈급 2승 이상 필요합니다."
            return True, ""

        if gv == "g1":
            # G1: 클래식은 나이/조건으로 자동 허용
            is_classic = getattr(race, 'is_classic', False)
            if is_classic and h.age == 3:
                return True, ""   # 3세 클래식은 자격 불문
            # 일반 G1: G2 이상 1승
            top_wins = sum(gw.get(g,0) for g in ("g2","g1"))
            if top_wins < 1:
                g3_wins = gw.get("g3", 0)
                if g3_wins < 2:
                    return False, "G1 출전에는 G2 이상 우승 또는 G3 2승 이상 필요합니다."
            return True, ""

        return True, ""

    def _races_this_turn(self) -> list[Race]:
        """이번 턴에 출전 가능한 레이스 필터링 (나이·등급·자격 조건 포함)"""
        horse_age = self.horse.age
        entered   = getattr(self, '_entered_race_ids', set())
        eligible  = []
        for r in self.calendar:
            if not r.race_id.endswith(f"_w{self.current_week}"):
                continue
            if r.race_id in entered:
                continue
            if getattr(r, 'age_min', 2) > horse_age:
                continue
            age_max = getattr(r, 'age_max', 99)
            if age_max is not None and horse_age > age_max:
                continue
            ok, _ = self._is_eligible(r)
            if ok:
                eligible.append(r)
        return eligible

    def get_locked_races(self) -> list[tuple]:
        """자격 미달로 잠긴 레이스 → (race, reason) 리스트 (미리보기용)"""
        horse_age = self.horse.age
        locked    = []
        for r in self.calendar:
            if not r.race_id.endswith(f"_w{self.current_week}"):
                continue
            age_ok = (getattr(r,'age_min',2) <= horse_age and
                      (getattr(r,'age_max',99) is None or horse_age <= getattr(r,'age_max',99)))
            if not age_ok:
                continue
            ok, reason = self._is_eligible(r)
            if not ok:
                locked.append((r, reason))
        return locked

    def _race_prize(self, race: Race) -> int:
        prizes = {"g1": 1000, "g2": 400, "g3": 150, "open": 50, "maiden": 20}
        return prizes.get(race.grade.value, 30)

    def _calc_prize(self, race: Race, finish: int) -> int:
        base = self._race_prize(race)
        multipliers = {1: 1.0, 2: 0.40, 3: 0.25, 4: 0.15, 5: 0.10}
        return int(base * multipliers.get(finish, 0.0))

    def _check_retirement(self) -> tuple[bool, str]:
        h = self.horse
        if h.age >= 7:
            return True, "나이로 인한 자연 은퇴 (7세)"
        if h.fitness < 10 and h.fatigue > 90:
            return True, "극심한 피로로 인한 강제 은퇴"
        if h.race_count >= 30:
            return True, "30전 출전으로 은퇴 권고"
        return False, ""

    def _generate_rivals(self, race: Race) -> list[RaceEntry]:
        """경쟁마 자동 생성 (등급에 따라 강도 조정)"""
        grade_strength = {
            "g1": (78, 90), "g2": (70, 82),
            "g3": (62, 75), "open": (55, 68), "maiden": (40, 58),
        }
        lo, hi = grade_strength.get(race.grade.value, (55, 70))

        rivals = []
        for i in range(race.field_size - 1):
            spd = random.uniform(lo, hi)
            from models.enums import Temperament
            rivals.append(RaceEntry(
                horse_id=f"rival_{i}",
                horse_name=f"경쟁마{i+1:02d}",
                temperament=Temperament.CALM.value,
                base_speed=spd, base_stamina=spd * 0.95,
                acceleration=spd * 0.90,
                fitness=random.uniform(75, 92),
                fatigue=random.uniform(5, 25),
                mental_state=random.uniform(70, 88),
                bone_density=random.uniform(0.65, 0.82),
                jockey_id=f"j_rival_{i}",
                jockey_race_iq=random.uniform(0.55, 0.80),
                jockey_gate_skill=random.uniform(0.55, 0.80),
                jockey_clutch=random.uniform(0.50, 0.75),
                jockey_affinity=random.uniform(0.50, 0.80),
                preferred_pace=random.choice(["front", "mid", "back"]),
            ))
        return rivals
