"""
api/main.py — FastAPI 메인 애플리케이션

엔드포인트 구조:
  GET  /                    — API 정보
  GET  /game/status         — 현재 게임 상태
  POST /game/new            — 새 게임 시작
  GET  /game/report         — 주간 리포트 (조언자 메시지 포함)
  POST /game/turn           — 턴 진행
  GET  /horse/status        — 말 현재 상태
  GET  /race/predict        — 레이스 출전 전 ML 예측
  GET  /analysis/summary    — 누적 데이터 분석 요약
  POST /breed               — 브리딩 시뮬레이션

실행:
  uvicorn api.main:app --reload --port 8000
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.schemas import (
    APIResponse, GameStatusResponse, WeeklyReportResponse,
    AdvisorMessageSchema, AvailableRaceSchema,
    AdvanceTurnRequest, TurnResultResponse, TrainingDeltaSchema,
    RaceResultSchema, HorseStatusResponse,
    PredictRaceRequest, PredictRaceResponse,
    BreedRequest, BreedResponse,
    AnalyticsSummaryResponse,
)
from api.game_state import get_game_state, reset_game_state
from models.enums import TrainingType
from models.turn_manager import PlayerAction
from models.database import race_results_df, training_logs_df, db_stats
from models.ml_predictor import get_predictor
from models.classic_calendar import get_eligible_races

# ────────────────────────────────────────────
# 앱 설정
# ────────────────────────────────────────────

app = FastAPI(
    title="🏇 경마 타이쿤 API",
    description="""
## 경마 타이쿤 백엔드 API

포트폴리오 프로젝트 — Python OOP + FastAPI + SQLite + ML

### 주요 기능
- **턴제 게임 루프**: 조언자 메시지 기반 의사결정
- **레이스 시뮬레이션**: 6구간 × 기수 3유형 × 돌발 이벤트
- **AI 리스크 분석**: 시그모이드 부상 확률 + 자연어 권고
- **Pre-race ML 예측**: 레이스 전 데이터만으로 승률 예측
- **브리딩 시스템**: Wright 근친교배 계수 + 특수 스킬 유전
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ────────────────────────────────────────────
# 헬스체크
# ────────────────────────────────────────────

@app.get("/", tags=["System"])
async def root():
    return {
        "name":    "Horse Tycoon API",
        "version": "1.0.0",
        "docs":    "/docs",
        "status":  "running",
    }


@app.get("/health", tags=["System"])
async def health():
    stats = db_stats()
    return {"status": "ok", "db_records": stats}


# ────────────────────────────────────────────
# 게임 상태
# ────────────────────────────────────────────

@app.get("/game/status", response_model=GameStatusResponse, tags=["Game"])
async def get_status():
    gs = get_game_state()
    return GameStatusResponse(
        season     = gs.tm.current_season,
        week       = gs.tm.current_week,
        budget     = gs.owner.budget,
        fame       = gs.owner.fame,
        fame_tier  = gs.owner.fame_tier(),
        horse_name = gs.horse.name,
        milestone_stage = gs.milestones.current_stage(),
        milestone_label = gs.milestones.stage_summary(),
    )


@app.post("/game/new", response_model=APIResponse, tags=["Game"])
async def new_game():
    """새 게임을 시작합니다. 기존 진행상황이 초기화됩니다."""
    reset_game_state()
    return APIResponse(message="새 게임이 시작되었습니다. /game/report 로 첫 리포트를 확인하세요.")


# ────────────────────────────────────────────
# 주간 리포트
# ────────────────────────────────────────────

@app.get("/game/report", response_model=WeeklyReportResponse, tags=["Game"])
async def get_report():
    """
    이번 턴의 주간 리포트를 반환합니다.
    조교사·관리사·AI 어드바이저의 메시지와 출전 가능 레이스 목록을 포함합니다.
    출전 가능 레이스에는 ML 예측 승률이 함께 제공됩니다.
    """
    gs     = get_game_state()
    report = gs.get_report()

    # 메시지 변환
    messages = [
        AdvisorMessageSchema(
            sender=m.sender, urgency=m.urgency,
            content=m.content, suggested_action=m.suggested_action,
        )
        for m in report.messages
    ]

    # 출전 가능 레이스 + ML 예측
    predictor    = get_predictor()
    available    = []
    horse        = gs.horse
    prizes = {"g1": 1000, "g2": 400, "g3": 150, "open": 50, "maiden": 20}

    for r in report.available_races:
        win_p, top3_p, advice = None, None, None
        if predictor.is_trained:
            # 기수 첫 번째 선택으로 예측
            first_jockey = list(gs.jockeys.values())[0]
            entry = {
                "speed_at_race":      horse.race_day_speed(
                    __import__("models.enums", fromlist=["SurfaceType"])
                    .SurfaceType.TURF, first_jockey.staff_id
                ),
                "stamina_at_race":    horse.race_day_stamina(r["distance_m"]),
                "acceleration":       horse.acceleration,
                "guts":               horse._guts,
                "speed_ceiling_ratio": horse.speed / horse.speed_ceiling(),
                "fitness":            horse.fitness,
                "fatigue":            horse.fatigue,
                "mental_state":       horse.mental_state,
                "jockey_type":        first_jockey.jockey_type.value,
                "jockey_gate_skill":  first_jockey.gate_skill,
                "jockey_control":     first_jockey.control_skill,
                "jockey_pace_reading": first_jockey.pace_reading,
                "jockey_drive_power": first_jockey.drive_power,
                "jockey_whip_timing": first_jockey.whip_timing,
                "jockey_affinity":    horse.jockey_affinity.get(
                    first_jockey.staff_id, 0.5),
                "preferred_pace":     first_jockey.preferred_pace,
                "temperament":        horse.temperament.value,
                "surface":            r.get("surface", "turf"),
                "distance_m":         r["distance_m"],
                "field_size":         12,
                "weather":            "sunny",
                "track_condition":    "good",
                "condition_index": (horse.fitness - horse.fatigue) / 100,
            }
            try:
                pred  = predictor.predict(entry)
                win_p  = pred["win_probability"]
                top3_p = pred["top3_probability"]
                advice = pred["advice"]
            except Exception:
                pass

        available.append(AvailableRaceSchema(
            race_id=r["race_id"], name=r["name"],
            grade=r["grade"], distance_m=r["distance_m"],
            surface=r.get("surface", "turf"),
            prize=prizes.get(r["grade"].lower(), 30),
            win_probability=win_p,
            top3_probability=top3_p,
            ai_advice=advice,
        ))

    return WeeklyReportResponse(
        season=report.season, week=report.week,
        horse_name=report.horse_name,
        messages=messages,
        available_races=available,
        budget=report.budget,
        fame_tier=report.fame_tier,
        guts_hint=gs.horse.guts_hint(),
        popularity=gs.popularity.popularity_label(),
    )


# ────────────────────────────────────────────
# 턴 진행
# ────────────────────────────────────────────

@app.post("/game/turn", response_model=TurnResultResponse, tags=["Game"])
async def advance_turn(req: AdvanceTurnRequest):
    """
    한 턴(2주)을 진행합니다.

    training_type 선택지:
    - `gallop`     : 스피드 중점
    - `interval`   : 지구력 중점
    - `gate`       : 게이트 훈련
    - `track_work` : 모의 레이스
    - `rest`       : 휴양 (피로 회복)
    """
    gs  = get_game_state()
    try:
        tt = TrainingType(req.training_type)
    except ValueError:
        raise HTTPException(400, f"유효하지 않은 훈련 종류: {req.training_type}")

    action = PlayerAction(
        training_type=tt,
        enter_race_id=req.enter_race_id,
        jockey_id=req.jockey_id,
    )

    result_data = gs.advance(action)
    tr          = result_data["turn_result"]

    # race_result 변환
    race_resp = None
    if tr.race_result:
        rr = tr.race_result
        race_resp = RaceResultSchema(
            race_name=rr.get("race_name", ""),
            finish_pos=rr.get("finish_pos", 0),
            field_size=rr.get("field_size", 0),
            prize=rr.get("prize", 0),
            commentary=rr.get("commentary", ""),
            incidents=rr.get("incidents", []),
            guts_revealed=bool(result_data.get("guts_narrative")),
            guts_narrative=result_data.get("guts_narrative"),
        )

    td = tr.training_delta
    return TurnResultResponse(
        week=tr.week,
        horse_name=tr.horse_name,
        training_delta=TrainingDeltaSchema(
            speed_gained=td.get("speed_gained", 0),
            stamina_gained=td.get("stamina_gained", 0),
            acceleration_gained=td.get("acceleration_gained", 0),
            fatigue_now=td.get("fatigue_now", 0),
            fitness_now=td.get("fitness_now", 0),
        ),
        care_result=tr.care_result,
        race_result=race_resp,
        incidents=tr.incidents,
        season_ended=tr.season_ended,
        horse_retired=tr.horse_retired,
        retirement_reason=tr.retirement_reason,
        budget_after=gs.owner.budget,
    )


# ────────────────────────────────────────────
# 말 상태
# ────────────────────────────────────────────

@app.get("/horse/status", response_model=HorseStatusResponse, tags=["Horse"])
async def horse_status():
    gs = get_game_state()
    h  = gs.horse
    s  = h.status_summary()
    return HorseStatusResponse(
        name=s["name"], age=s["age"],
        temperament=s["temperament"],
        speed=s["speed"], speed_ceiling=s["speed_ceiling"],
        stamina=s["stamina"], stamina_ceiling=s["stamina_ceiling"],
        acceleration=s["acceleration"],
        fitness=s["fitness"], fatigue=s["fatigue"],
        mental_state=s["mental_state"],
        best_surface=s["best_surface"],
        best_distance=s["best_distance"],
        race_record=s["race_record"],
        earnings=s["earnings_man_yen"],
        guts_hint=h.guts_hint(),
        popularity_label=gs.popularity.popularity_label(),
        special_skills=h.special_skills,
    )


@app.get("/horse/jockeys", tags=["Horse"])
async def list_jockeys():
    """현재 고용된 기수 목록과 유형을 반환합니다."""
    return {"jockeys": get_game_state().jockey_list()}


# ────────────────────────────────────────────
# ML 레이스 예측
# ────────────────────────────────────────────

@app.get("/race/predict", response_model=PredictRaceResponse, tags=["ML"])
async def predict_race(
    race_id:   str = Query(..., description="레이스 ID"),
    jockey_id: str = Query(..., description="기수 ID"),
):
    """
    레이스 출전 전 ML 모델로 예측 승률을 반환합니다.

    **중요**: 레이스 시작 전에 알 수 있는 데이터만 사용합니다.
    구간 스코어 같은 사후 데이터는 의도적으로 제외했습니다.
    """
    gs        = get_game_state()
    horse     = gs.horse
    jockey    = gs.jockeys.get(jockey_id)
    predictor = get_predictor()

    if not jockey:
        raise HTTPException(404, f"기수 '{jockey_id}'를 찾을 수 없습니다.")
    if not predictor.is_trained:
        raise HTTPException(503, "ML 모델이 아직 학습되지 않았습니다. /analysis/train 을 먼저 호출하세요.")

    # 레이스 정보 조회
    from models.classic_calendar import RACE_CALENDAR
    race_info = next((r for r in RACE_CALENDAR if r.race_id == race_id), None)
    if not race_info:
        raise HTTPException(404, f"레이스 '{race_id}'를 찾을 수 없습니다.")

    from models.enums import SurfaceType
    entry = {
        "speed_at_race":      horse.race_day_speed(race_info.surface, jockey.staff_id),
        "stamina_at_race":    horse.race_day_stamina(race_info.distance_m),
        "acceleration":       horse.acceleration,
        "guts":               horse._guts,
        "speed_ceiling_ratio": horse.speed / horse.speed_ceiling(),
        "fitness":            horse.fitness,
        "fatigue":            horse.fatigue,
        "mental_state":       horse.mental_state,
        "condition_index":    (horse.fitness - horse.fatigue) / 100,
        "jockey_type":        jockey.jockey_type.value,
        "jockey_gate_skill":  jockey.gate_skill,
        "jockey_control":     jockey.control_skill,
        "jockey_pace_reading": jockey.pace_reading,
        "jockey_drive_power": jockey.drive_power,
        "jockey_whip_timing": jockey.whip_timing,
        "jockey_affinity":    horse.jockey_affinity.get(jockey.staff_id, 0.5),
        "preferred_pace":     jockey.preferred_pace,
        "temperament":        horse.temperament.value,
        "surface":            race_info.surface.value,
        "distance_m":         race_info.distance_m,
        "field_size":         race_info.field_size,
        "weather":            "sunny",
        "track_condition":    "good",
    }
    pred = predictor.predict(entry)

    return PredictRaceResponse(
        race_name=race_info.name,
        win_probability=pred["win_probability"],
        top3_probability=pred["top3_probability"],
        advice=pred["advice"],
        risk_factors=pred["risk_factors"],
    )


# ────────────────────────────────────────────
# 데이터 분석
# ────────────────────────────────────────────

@app.get("/analysis/summary", response_model=AnalyticsSummaryResponse, tags=["Analytics"])
async def analysis_summary():
    """누적 레이스 데이터 분석 요약을 반환합니다."""
    try:
        df = race_results_df()
    except Exception:
        raise HTTPException(503, "DB에 데이터가 없습니다.")

    if df.empty:
        raise HTTPException(404, "분석할 레이스 기록이 없습니다.")

    df["top3"] = df["top3_finish"]

    # 기수 유형 인사이트
    jock_stats = df.groupby("jockey_type")["win"].mean() * 100
    insights   = [
        f"{jt}형 기수 승률: {wr:.1f}%"
        for jt, wr in jock_stats.items()
    ]
    weather_stats = df.groupby(["jockey_type", "weather"])["win"].mean()
    if not weather_stats.empty:
        try:
            best = weather_stats.xs("rainy", level="weather").idxmax()
            insights.append(
                f"비 오는 날 최고 승률 기수 유형: {best}형"
            )
        except Exception:
            pass

    predictor  = get_predictor()
    model_f1   = None
    if predictor.is_trained:
        fi = predictor.models.get("win_feature_importance")

    return AnalyticsSummaryResponse(
        total_races=len(df),
        total_training=len(training_logs_df()),
        win_rate=round(df["win"].mean(), 4),
        top3_rate=round(df["top3"].mean(), 4),
        runaway_incidents=int(df["runaway_occurred"].sum()),
        guts_activations=int(df["guts_fired"].sum()),
        jockey_insights=insights,
        model_cv_f1=model_f1,
        data_quality_note=(
            f"총 {len(df)}건 중 win 비율 {df['win'].mean():.1%}. "
            f"클래스 불균형은 class_weight='balanced'로 보정. "
            f"post-hoc feature(구간 스코어) 제외한 순수 pre-race 예측 모델."
        ),
    )


@app.post("/analysis/train", tags=["Analytics"])
async def train_model():
    """ML 모델을 현재 DB 데이터로 재학습합니다."""
    df = race_results_df()
    if df.empty:
        raise HTTPException(404, "학습 데이터가 없습니다.")

    df["top3"] = df["top3_finish"]
    predictor  = get_predictor()
    results    = predictor.train(df)

    if "error" in results:
        raise HTTPException(400, results["error"])

    return {
        "success": True,
        "win_best_model":  results.get("win_best_model"),
        "win_cv_f1":       results.get("win_best_cv_f1"),
        "top3_best_model": results.get("top3_finish_best_model"),
        "top3_cv_f1":      results.get("top3_finish_best_cv_f1"),
        "note": "post-hoc feature 없는 순수 pre-race 예측 모델입니다.",
    }


# ────────────────────────────────────────────
# 브리딩
# ────────────────────────────────────────────

@app.post("/breed", response_model=BreedResponse, tags=["Breeding"])
async def breed(req: BreedRequest):
    """
    두 은퇴 말을 교배합니다.
    브리딩 기능은 'triple_crown' 마일스톤 달성 후 잠금 해제됩니다.
    """
    gs = get_game_state()
    if "breeding" not in gs.milestones.unlocked_features():
        raise HTTPException(403,
            "브리딩은 3관왕 마일스톤 달성 후 잠금 해제됩니다.")

    raise HTTPException(501, "브리딩 UI 연동 준비 중입니다.")
