"""
database.py — SQLite 데이터 레이어

설계 원칙:
  "ML-ready 스키마" — 분석 시 JOIN 없이도 한 행만으로 특성 추출 가능.
  레이스 결과 테이블은 당시 말·기수·레이스 조건을 모두 스냅샷으로 저장.

테이블 구조:
  race_results   — 핵심 ML 데이터셋 (6구간 스코어 + 이벤트 플래그 + 결과)
  training_logs  — 말의 성장 시계열 데이터
  breeding_records — 유전 데이터
  horses         — 말 마스터
  milestones     — 마일스톤 달성 이력

포트폴리오 어필:
  각 컬럼이 독립적인 Feature — feature importance 분석 바로 가능
  incident 플래그 (runaway_occurred 등) — 이상치가 아닌 설명 가능한 Feature
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


DB_PATH = Path(__file__).parent.parent / "data" / "horse_tycoon.db"


# ────────────────────────────────────────────
# 연결 관리
# ────────────────────────────────────────────

@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ────────────────────────────────────────────
# 스키마 초기화
# ────────────────────────────────────────────

SCHEMA_SQL = """
-- 말 마스터
CREATE TABLE IF NOT EXISTS horses (
    horse_id          TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    age               INTEGER,
    temperament       TEXT,
    sire_name         TEXT,
    dam_name          TEXT,
    potential_ceiling REAL,
    best_surface      TEXT,
    best_distance     TEXT,
    guts_revealed     REAL DEFAULT 0.0,
    special_skills    TEXT DEFAULT '[]',
    season_created    INTEGER,
    week_created      INTEGER
);

-- 레이스 결과 (ML 핵심 테이블)
CREATE TABLE IF NOT EXISTS race_results (
    result_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    race_id           TEXT,
    race_name         TEXT,
    grade             TEXT,
    surface           TEXT,
    distance_m        INTEGER,
    weather           TEXT,
    track_condition   TEXT,
    field_size        INTEGER,
    season            INTEGER,
    week              INTEGER,

    -- 말 스냅샷 (레이스 당일 상태)
    horse_id          TEXT,
    horse_name        TEXT,
    temperament       TEXT,
    speed_at_race     REAL,
    stamina_at_race   REAL,
    acceleration      REAL,
    fitness           REAL,
    fatigue           REAL,
    mental_state      REAL,
    guts              REAL,
    speed_ceiling_ratio REAL,   -- 현재스피드 / 잠재력상한, 성장도 지표

    -- 기수 정보
    jockey_id         TEXT,
    jockey_type       TEXT,
    jockey_gate_skill REAL,
    jockey_control    REAL,
    jockey_pace_reading REAL,
    jockey_drive_power REAL,
    jockey_whip_timing REAL,
    jockey_affinity   REAL,
    preferred_pace    TEXT,

    -- 6구간 스코어
    score_gate        REAL,
    score_early       REAL,
    score_mid_front   REAL,
    score_mid_back    REAL,
    score_pre_final   REAL,
    score_final       REAL,
    total_score       REAL,

    -- 이벤트 플래그 (이상치 → 설명 가능한 Feature)
    runaway_occurred  INTEGER DEFAULT 0,
    guts_fired        INTEGER DEFAULT 0,
    crowd_trapped     INTEGER DEFAULT 0,
    pusher_backfire   INTEGER DEFAULT 0,
    stumble_occurred  INTEGER DEFAULT 0,

    -- 결과
    finish_pos        INTEGER,
    field_size_actual INTEGER,
    prize             INTEGER DEFAULT 0,
    is_player_horse   INTEGER DEFAULT 0,

    -- 파생 Feature (분석 편의)
    top3_finish       INTEGER,   -- 1 if finish_pos <= 3
    win               INTEGER    -- 1 if finish_pos == 1
);

-- 훈련 로그 (시계열 성장 데이터)
CREATE TABLE IF NOT EXISTS training_logs (
    log_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    horse_id          TEXT,
    horse_name        TEXT,
    season            INTEGER,
    week              INTEGER,
    training_type     TEXT,
    trainer_skill     REAL,
    speed_before      REAL,
    stamina_before    REAL,
    speed_delta       REAL,
    stamina_delta     REAL,
    fatigue_added     REAL,
    fatigue_after     REAL,
    fitness_after     REAL,
    incident_occurred INTEGER DEFAULT 0
);

-- 브리딩 기록
CREATE TABLE IF NOT EXISTS breeding_records (
    breed_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    foal_name         TEXT,
    sire_name         TEXT,
    dam_name          TEXT,
    inbreeding_f      REAL,
    inbreeding_level  TEXT,
    nick_fired        INTEGER DEFAULT 0,
    inherited_skills  TEXT DEFAULT '[]',
    potential_ceiling REAL,
    temperament       TEXT,
    season            INTEGER
);

-- 마일스톤 달성 이력
CREATE TABLE IF NOT EXISTS milestones (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    milestone_id      TEXT,
    name              TEXT,
    stage             INTEGER,
    season            INTEGER,
    week              INTEGER
);

-- 분석용 인덱스
CREATE INDEX IF NOT EXISTS idx_race_results_grade
    ON race_results(grade);
CREATE INDEX IF NOT EXISTS idx_race_results_jockey_type
    ON race_results(jockey_type);
CREATE INDEX IF NOT EXISTS idx_race_results_temperament
    ON race_results(temperament);
CREATE INDEX IF NOT EXISTS idx_training_logs_horse
    ON training_logs(horse_id, season, week);
"""


def init_db() -> None:
    """DB 초기화 — 앱 시작 시 1회 호출"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
    print(f"[DB] 초기화 완료: {DB_PATH}")


# ────────────────────────────────────────────
# 저장 함수들
# ────────────────────────────────────────────

def save_race_result(
    race_result_row: dict,
    is_player_horse: bool = False,
) -> None:
    """레이스 결과 한 행 저장"""
    row = {**race_result_row,
           "is_player_horse": int(is_player_horse),
           "top3_finish": int(race_result_row.get("finish_pos", 99) <= 3),
           "win":         int(race_result_row.get("finish_pos", 99) == 1)}

    cols   = ", ".join(row.keys())
    placeh = ", ".join(["?"] * len(row))
    with get_connection() as conn:
        conn.execute(
            f"INSERT INTO race_results ({cols}) VALUES ({placeh})",
            list(row.values()),
        )


def save_training_log(row: dict) -> None:
    cols   = ", ".join(row.keys())
    placeh = ", ".join(["?"] * len(row))
    with get_connection() as conn:
        conn.execute(
            f"INSERT INTO training_logs ({cols}) VALUES ({placeh})",
            list(row.values()),
        )


def save_breeding_record(row: dict) -> None:
    row_copy = {**row}
    if isinstance(row_copy.get("inherited_skills"), list):
        row_copy["inherited_skills"] = json.dumps(row_copy["inherited_skills"])
    cols   = ", ".join(row_copy.keys())
    placeh = ", ".join(["?"] * len(row_copy))
    with get_connection() as conn:
        conn.execute(
            f"INSERT INTO breeding_records ({cols}) VALUES ({placeh})",
            list(row_copy.values()),
        )


def save_milestone(milestone_id: str, name: str,
                   stage: int, season: int, week: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO milestones (milestone_id,name,stage,season,week) "
            "VALUES (?,?,?,?,?)",
            (milestone_id, name, stage, season, week),
        )


# ────────────────────────────────────────────
# 조회 함수들
# ────────────────────────────────────────────

def query(sql: str, params: tuple = ()) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def race_results_df():
    """race_results 전체를 Pandas DataFrame으로 반환"""
    import pandas as pd
    with get_connection() as conn:
        return pd.read_sql_query("SELECT * FROM race_results", conn)


def training_logs_df(horse_id: str | None = None):
    import pandas as pd
    sql = "SELECT * FROM training_logs"
    params: tuple = ()
    if horse_id:
        sql   += " WHERE horse_id = ?"
        params = (horse_id,)
    with get_connection() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def db_stats() -> dict:
    """테이블별 행 수 요약"""
    tables = ["race_results", "training_logs",
              "breeding_records", "milestones"]
    stats  = {}
    with get_connection() as conn:
        for t in tables:
            row = conn.execute(f"SELECT COUNT(*) as n FROM {t}").fetchone()
            stats[t] = row["n"]
    return stats
