"""
schemas.py — API 요청/응답 Pydantic 모델

설계 원칙:
  - Request 스키마: 유저 입력의 유효성을 보장
  - Response 스키마: 프론트엔드가 필요한 것만 노출
  - 히든 스탯(true_skill 등)은 Response에 절대 포함하지 않음
"""

from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


# ────────────────────────────────────────────
# 공통
# ────────────────────────────────────────────

class APIResponse(BaseModel):
    success: bool = True
    message: str  = "OK"


# ────────────────────────────────────────────
# 게임 상태
# ────────────────────────────────────────────

class GameStatusResponse(BaseModel):
    season:      int
    week:        int
    budget:      int
    fame:        int
    fame_tier:   str
    horse_name:  str
    milestone_stage: int
    milestone_label: str


# ────────────────────────────────────────────
# 주간 리포트
# ────────────────────────────────────────────

class AdvisorMessageSchema(BaseModel):
    sender:           str
    urgency:          str      # "일반" / "주의" / "긴급"
    content:          str
    suggested_action: str


class AvailableRaceSchema(BaseModel):
    race_id:    str
    name:       str
    grade:      str
    distance_m: int
    surface:    str
    prize:      int
    # 사전 예측 확률 (ML 모델 연동)
    win_probability:  Optional[float] = None
    top3_probability: Optional[float] = None
    ai_advice:        Optional[str]   = None


class WeeklyReportResponse(BaseModel):
    season:          int
    week:            int
    horse_name:      str
    messages:        list[AdvisorMessageSchema]
    available_races: list[AvailableRaceSchema]
    budget:          int
    fame_tier:       str
    guts_hint:       str
    popularity:      Optional[str] = None


# ────────────────────────────────────────────
# 턴 진행
# ────────────────────────────────────────────

class AdvanceTurnRequest(BaseModel):
    training_type:  str = Field(
        ..., description="gallop / interval / gate / track_work / rest"
    )
    enter_race_id:  Optional[str] = None
    jockey_id:      Optional[str] = None


class TrainingDeltaSchema(BaseModel):
    speed_gained:        float
    stamina_gained:      float
    acceleration_gained: float
    fatigue_now:         float
    fitness_now:         float


class RaceResultSchema(BaseModel):
    race_name:  str
    finish_pos: int
    field_size: int
    prize:      int
    commentary: str
    incidents:  list[str]
    guts_revealed: bool = False
    guts_narrative: Optional[str] = None


class TurnResultResponse(BaseModel):
    week:           int
    horse_name:     str
    training_delta: TrainingDeltaSchema
    care_result:    dict
    race_result:    Optional[RaceResultSchema] = None
    incidents:      list[str]
    season_ended:   bool
    horse_retired:  bool
    retirement_reason: str = ""
    budget_after:   int
    next_report:    Optional[WeeklyReportResponse] = None


# ────────────────────────────────────────────
# 말 상태
# ────────────────────────────────────────────

class HorseStatusResponse(BaseModel):
    name:             str
    age:              int
    temperament:      str
    speed:            float
    speed_ceiling:    float
    stamina:          float
    stamina_ceiling:  float
    acceleration:     float
    fitness:          float
    fatigue:          float
    mental_state:     float
    best_surface:     str
    best_distance:    str
    race_record:      str
    earnings:         int
    guts_hint:        str
    popularity_label: Optional[str] = None
    special_skills:   list[str]


# ────────────────────────────────────────────
# 레이스 예측
# ────────────────────────────────────────────

class PredictRaceRequest(BaseModel):
    race_id:        str
    jockey_id:      str


class PredictRaceResponse(BaseModel):
    race_name:        str
    win_probability:  float
    top3_probability: float
    advice:           str
    risk_factors:     list[str]
    data_note:        str = (
        "예측은 레이스 전 데이터만 사용합니다 (구간 스코어 제외). "
        "불확실성이 항상 존재합니다."
    )


# ────────────────────────────────────────────
# 브리딩
# ────────────────────────────────────────────

class BreedRequest(BaseModel):
    sire_horse_id: str
    dam_horse_id:  str
    foal_name:     str


class BreedResponse(BaseModel):
    foal_name:       str
    sire:            str
    dam:             str
    inbreeding:      str
    temperament:     str
    aptitude:        str
    ceiling_note:    str
    nick:            str
    skills:          list[str]
    skill_desc:      list[str]
    trainer_hint:    str


# ────────────────────────────────────────────
# 분석
# ────────────────────────────────────────────

class AnalyticsSummaryResponse(BaseModel):
    total_races:       int
    total_training:    int
    win_rate:          float
    top3_rate:         float
    runaway_incidents: int
    guts_activations:  int
    jockey_insights:   list[str]
    model_cv_f1:       Optional[float] = None
    data_quality_note: str
