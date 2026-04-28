"""
ml_predictor.py — Pre-Race Predictor

핵심 원칙:
  레이스 시작 전에 알 수 있는 정보만 Feature로 사용.
  구간 스코어(score_early 등)는 사후 데이터이므로 완전히 제외.

Feature 그룹:
  A. 말 능력치 스냅샷   — speed, stamina, acceleration, guts_revealed
  B. 컨디션             — fitness, fatigue, mental_state, condition_index
  C. 혈통 적성          — speed_ceiling_ratio
  D. 기수 스탯          — jockey_type(enc), control, pace_reading,
                          drive_power, whip_timing, affinity
  E. 레이스 조건        — distance_m, field_size, surface(enc),
                          weather(enc), track_condition(enc)
  F. 말 특성            — temperament(enc)

클래스 불균형 처리:
  class_weight='balanced' → 소수 클래스(win=1)를 과대 표집과 동일 효과
  → F1 score가 accuracy보다 의미 있는 지표임을 명시

포트폴리오 어필:
  "레이스 전 데이터만으로 예측하는 것이 진짜 예측 모델입니다.
   구간 스코어를 넣으면 accuracy는 높지만 실용성이 없습니다.
   이 구분을 이해하고 의도적으로 post-hoc feature를 제거했습니다."
"""

from __future__ import annotations

import warnings
warnings.filterwarnings("ignore")

import joblib
import numpy as np
import pandas as pd
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score, StratifiedKFold, train_test_split
from sklearn.metrics import (
    classification_report, f1_score, roc_auc_score
)
from sklearn.preprocessing import LabelEncoder

from models.database import race_results_df

MODEL_DIR = Path(__file__).parent.parent / "data" / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

# ────────────────────────────────────────────
# Feature 정의 (레이스 전에 알 수 있는 것만)
# ────────────────────────────────────────────

PRE_RACE_FEATURES = [
    # A. 말 능력
    "speed_at_race", "stamina_at_race", "acceleration", "guts",
    "speed_ceiling_ratio",
    # B. 컨디션
    "fitness", "fatigue", "mental_state", "condition_index",
    # C. 기수
    "jockey_gate_skill", "jockey_control", "jockey_pace_reading",
    "jockey_drive_power", "jockey_whip_timing", "jockey_affinity",
    # D. 레이스 조건
    "distance_m", "field_size",
]

CATEGORICAL_FEATURES = [
    "jockey_type", "temperament", "surface",
    "weather", "track_condition", "preferred_pace",
]


class PreRacePredictor:
    """
    레이스 출전 전 기대 순위를 예측하는 모델.

    예측 대상:
      win   (1위 확률)  — 출전 여부 결정 핵심 지표
      top3  (3착 이내)  — 상금 획득 가능성

    모델 비교:
      RandomForest vs GradientBoosting vs LogisticRegression
      → 면접에서 "왜 이 모델을 선택했는가" 답변 근거
    """

    def __init__(self):
        self.models: dict     = {}
        self.encoders: dict   = {}
        self.feature_cols: list[str] = []
        self.is_trained       = False

    # ── 학습 ──────────────────────────────────

    def train(self, df: pd.DataFrame | None = None) -> dict:
        """
        모델 학습 + 평가 결과 반환.
        df=None 이면 SQLite에서 로드.
        """
        if df is None:
            df = race_results_df()

        if len(df) < 40:
            return {"error": f"데이터 부족 ({len(df)}건, 최소 40건 필요)"}

        X, feature_cols = self._prepare_features(df, fit=True)
        self.feature_cols = feature_cols

        results = {}

        for target in ["win", "top3_finish"]:
            y = df[target] if target in df.columns else (
                (df["finish_pos"] == 1).astype(int)
                if target == "win"
                else (df["finish_pos"] <= 3).astype(int)
            )

            # 클래스 분포 확인
            pos_ratio = y.mean()
            results[f"{target}_positive_ratio"] = round(pos_ratio, 3)

            # 모델 후보
            candidates = {
                "RandomForest": RandomForestClassifier(
                    n_estimators=300, max_depth=10,
                    min_samples_leaf=3,
                    class_weight="balanced",   # 불균형 보정
                    random_state=42, n_jobs=-1,
                ),
                "GradientBoosting": GradientBoostingClassifier(
                    n_estimators=200, max_depth=5,
                    learning_rate=0.08, random_state=42,
                ),
                "LogisticRegression": LogisticRegression(
                    class_weight="balanced", max_iter=500,
                    random_state=42,
                ),
            }

            cv     = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
            best_f1, best_name, best_model = 0.0, "", None

            for name, model in candidates.items():
                scores = cross_val_score(
                    model, X, y, cv=cv, scoring="f1", n_jobs=-1
                )
                mean_f1 = scores.mean()
                results[f"{target}_{name}_cv_f1"] = round(mean_f1, 4)
                if mean_f1 > best_f1:
                    best_f1, best_name, best_model = mean_f1, name, model

            # 최고 모델로 최종 학습
            best_model.fit(X, y)
            self.models[target] = best_model
            results[f"{target}_best_model"] = best_name
            results[f"{target}_best_cv_f1"] = round(best_f1, 4)

            # Feature Importance (가능한 경우)
            if hasattr(best_model, "feature_importances_"):
                fi = pd.Series(
                    best_model.feature_importances_,
                    index=feature_cols,
                ).sort_values(ascending=False)
                self.models[f"{target}_feature_importance"] = fi
                results[f"{target}_top5_features"] = fi.head(5).index.tolist()

        self.is_trained = True
        self._save()
        return results

    # ── 예측 ──────────────────────────────────

    def predict(self, entry: dict) -> dict:
        """
        레이스 출전 전 단일 엔트리에 대한 예측.

        entry: {
          "speed_at_race": 75.0,
          "jockey_type": "pusher",
          ...
        }
        반환: {
          "win_probability": 0.23,
          "top3_probability": 0.51,
          "advice": "출전 추천",
          "risk_factors": [...]
        }
        """
        if not self.is_trained:
            loaded = self._load()
            if not loaded:
                return {"error": "모델이 학습되지 않았습니다."}

        row = pd.DataFrame([entry])
        X, _ = self._prepare_features(row, fit=False)

        probs = {}
        for target in ["win", "top3_finish"]:
            if target in self.models:
                model = self.models[target]
                if hasattr(model, "predict_proba"):
                    p = model.predict_proba(X)[0]
                    probs[target] = round(float(p[1]) if len(p) > 1 else 0.5, 3)
                else:
                    probs[target] = round(float(model.predict(X)[0]), 3)

        win_p  = probs.get("win",  0.0)
        top3_p = probs.get("top3", 0.0)

        # 조언 생성
        advice, risk = self._generate_advice(entry, win_p, top3_p)

        return {
            "win_probability":  win_p,
            "top3_probability": top3_p,
            "advice":           advice,
            "risk_factors":     risk,
        }

    def predict_batch(self, entries: list[dict]) -> list[dict]:
        """여러 말의 출전 전 예측 (레이스 비교용)"""
        return [self.predict(e) for e in entries]

    # ── 조언 생성 ────────────────────────────

    def _generate_advice(
        self, entry: dict, win_p: float, top3_p: float
    ) -> tuple[str, list[str]]:
        risks = []

        if entry.get("fatigue", 0) > 60:
            risks.append(f"피로도 높음 ({entry['fatigue']:.0f}%) — 컨디션 저하 위험")
        if entry.get("fitness", 100) < 65:
            risks.append(f"컨디션 낮음 ({entry['fitness']:.0f}%) — 본래 실력 발휘 불가")
        if entry.get("jockey_affinity", 1.0) < 0.4:
            risks.append("기수 궁합 낮음 — 도주 위험 상승")

        jtype = entry.get("jockey_type", "")
        temp  = entry.get("temperament", "")
        if jtype == "pusher" and temp in ("nervous", "lazy"):
            risks.append("강완형 기수 + 소심/나태 기성 — 역효과 가능성")
        if jtype != "controller" and temp in ("hot", "nervous"):
            risks.append("예민한 기성에 제어형 기수 부재 — 돌발 위험")

        if win_p >= 0.35:
            advice = "출전 강력 추천 ★★★"
        elif win_p >= 0.20:
            advice = "출전 추천 ★★"
        elif top3_p >= 0.40:
            advice = "입상 가능 — 경험 목적 출전 권장 ★"
        elif risks:
            advice = "출전 비권장 — 리스크 해소 후 재검토"
        else:
            advice = "출전 가능하나 기대치 낮음"

        return advice, risks

    # ── Feature 전처리 ───────────────────────

    def _prepare_features(
        self, df: pd.DataFrame, fit: bool
    ) -> tuple[np.ndarray, list[str]]:
        data = df.copy()

        # condition_index 파생
        if "condition_index" not in data.columns:
            data["condition_index"] = (
                data.get("fitness", 80) - data.get("fatigue", 20)
            ) / 100.0

        # 범주형 인코딩
        encoded_cols = []
        for col in CATEGORICAL_FEATURES:
            if col not in data.columns:
                data[col] = "unknown"
            if fit:
                le = LabelEncoder()
                data[col + "_enc"] = le.fit_transform(
                    data[col].fillna("unknown").astype(str))
                self.encoders[col] = le
            else:
                if col in self.encoders:
                    le = self.encoders[col]
                    vals = data[col].fillna("unknown").astype(str)
                    data[col + "_enc"] = vals.map(
                        lambda v: le.transform([v])[0]
                        if v in le.classes_ else -1
                    )
                else:
                    data[col + "_enc"] = 0
            encoded_cols.append(col + "_enc")

        feature_cols = [
            f for f in PRE_RACE_FEATURES if f in data.columns
        ] + encoded_cols

        X = data[feature_cols].fillna(0).values
        return X, feature_cols

    # ── 저장/로드 ────────────────────────────

    def _save(self) -> None:
        joblib.dump({
            "models":       self.models,
            "encoders":     self.encoders,
            "feature_cols": self.feature_cols,
        }, MODEL_DIR / "pre_race_predictor.joblib")

    def _load(self) -> bool:
        path = MODEL_DIR / "pre_race_predictor.joblib"
        if not path.exists():
            return False
        data = joblib.load(path)
        self.models       = data["models"]
        self.encoders     = data["encoders"]
        self.feature_cols = data["feature_cols"]
        self.is_trained   = True
        return True


# ────────────────────────────────────────────
# 싱글톤 인스턴스 (FastAPI에서 재사용)
# ────────────────────────────────────────────

_predictor: PreRacePredictor | None = None


def get_predictor() -> PreRacePredictor:
    global _predictor
    if _predictor is None:
        _predictor = PreRacePredictor()
        if not _predictor._load():
            # 모델 없으면 자동 학습
            df = race_results_df()
            if not df.empty:
                _predictor.train(df)
    return _predictor
