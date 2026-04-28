"""
analytics.py — 데이터 분석 + ML 파이프라인

포트폴리오 어필 포인트:
  1. 성장 곡선     — 훈련 로그로 말의 스피드/지구력 주간 변화
  2. 상관관계      — 기수 유형 × 날씨 × 승률
  3. 이상치 해석   — 도주 이벤트를 노이즈가 아닌 Feature로
  4. ML 예측 모델  — RandomForest로 레이스 결과 예측
  5. Feature 중요도 — "어떤 요소가 승리에 가장 중요한가"
"""

from __future__ import annotations

import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import LabelEncoder

from models.database import race_results_df, training_logs_df

OUTPUT_DIR = Path("/mnt/user-data/outputs/horse_tycoon/analysis")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 한글 폰트 설정
plt.rcParams["axes.unicode_minus"] = False
try:
    font_path = "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"
    if Path(font_path).exists():
        plt.rcParams["font.family"] = fm.FontProperties(fname=font_path).get_name()
except Exception:
    pass


# ────────────────────────────────────────────
# 1. 데이터 로드 및 전처리
# ────────────────────────────────────────────

def load_and_preprocess() -> pd.DataFrame:
    df = race_results_df()
    if df.empty:
        raise ValueError("race_results 테이블이 비어 있습니다.")

    # 파생 변수 생성
    df["top3_finish"]        = (df["finish_pos"] <= 3).astype(int)
    df["win"]         = (df["finish_pos"] == 1).astype(int)
    df["relative_pos"] = df["finish_pos"] / df["field_size_actual"]  # 0~1

    # 이벤트 복합 변수
    df["any_incident"] = (
        df["runaway_occurred"] | df["crowd_trapped"] |
        df["pusher_backfire"] | df["stumble_occurred"]
    ).astype(int)
    df["positive_incident"] = df["guts_fired"].astype(int)

    # 말 컨디션 지수 (fitness - fatigue 정규화)
    df["condition_index"] = (df["fitness"] - df["fatigue"]) / 100.0

    return df


# ────────────────────────────────────────────
# 2. 성장 곡선 시각화
# ────────────────────────────────────────────

def plot_growth_curves(horse_name: str | None = None) -> Path:
    """
    훈련 로그에서 말의 성장 곡선을 그린다.
    horse_name=None 이면 데이터가 가장 많은 말 자동 선택.
    """
    tlog = training_logs_df()
    if tlog.empty:
        raise ValueError("training_logs 비어 있음")

    if horse_name is None:
        horse_name = tlog.groupby("horse_name").size().idxmax()

    data = tlog[tlog["horse_name"] == horse_name].copy()
    data["turn"] = data["season"] * 26 + data["week"]
    data = data.sort_values("turn")

    # 누적 성장 (delta 합산)
    data["speed_cumulative"]  = data["speed_delta"].cumsum() + data["speed_before"].iloc[0]
    data["stamina_cumulative"] = data["stamina_delta"].cumsum() + data["stamina_before"].iloc[0]

    fig, axes = plt.subplots(2, 1, figsize=(12, 7))

    # 스피드 성장
    ax = axes[0]
    ax.plot(data["turn"], data["speed_cumulative"],
            color="#3B6CC4", linewidth=2, label="Speed")
    rest_turns = data[data["training_type"] == "rest"]["turn"]
    for t in rest_turns:
        ax.axvline(t, color="#AAAAAA", alpha=0.3, linewidth=1)
    ax.set_title(f"{horse_name} — Speed Growth Curve", fontsize=13, pad=10)
    ax.set_ylabel("Speed Score")
    ax.set_xlabel("Turn (Season × 26 + Week)")
    ax.legend(loc="upper left")
    ax.grid(True, alpha=0.3)

    # 지구력 성장
    ax2 = axes[1]
    ax2.plot(data["turn"], data["stamina_cumulative"],
             color="#2E9E6B", linewidth=2, label="Stamina")
    for t in rest_turns:
        ax2.axvline(t, color="#AAAAAA", alpha=0.3, linewidth=1)
    ax2.set_title(f"{horse_name} — Stamina Growth Curve", fontsize=13, pad=10)
    ax2.set_ylabel("Stamina Score")
    ax2.set_xlabel("Turn")
    ax2.legend(loc="upper left")
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    path = OUTPUT_DIR / f"growth_curve_{horse_name}.png"
    plt.savefig(path, dpi=120, bbox_inches="tight")
    plt.close()
    return path


# ────────────────────────────────────────────
# 3. 기수 유형 × 날씨 상관관계
# ────────────────────────────────────────────

def plot_jockey_weather_analysis(df: pd.DataFrame) -> Path:
    """
    제미나이가 제안한 분석:
    '비 오는 날에는 강완형(pusher) 기수 승률이 더 높다'
    """
    pivot = (
        df.groupby(["jockey_type", "weather"])["win"]
        .mean()
        .unstack(fill_value=0) * 100
    )

    fig, ax = plt.subplots(figsize=(10, 5))
    x     = np.arange(len(pivot.index))
    width = 0.22
    colors = {"sunny": "#F5A623", "cloudy": "#9B9B9B",
              "rainy": "#4A90D9", "heavy_rain": "#2C3E7A"}

    for i, weather in enumerate(pivot.columns):
        vals = pivot[weather].values
        ax.bar(x + i*width, vals, width,
               label=weather, color=colors.get(weather, "#888"),
               alpha=0.85)

    ax.set_xticks(x + width*1.5)
    ax.set_xticklabels(
        ["Controller", "Pusher", "Tactician"], fontsize=11
    )
    ax.set_ylabel("Win Rate (%)", fontsize=11)
    ax.set_title("Jockey Type × Weather — Win Rate Analysis",
                 fontsize=13, pad=12)
    ax.legend(title="Weather", bbox_to_anchor=(1.02, 1))
    ax.grid(True, axis="y", alpha=0.3)

    # 핵심 인사이트 주석
    try:
        pusher_rainy = pivot.loc["pusher", "rainy"] if "rainy" in pivot.columns else 0
        pusher_sunny = pivot.loc["pusher", "sunny"] if "sunny" in pivot.columns else 0
        if pusher_rainy > pusher_sunny:
            ax.annotate(
                f"Pusher rainy: +{pusher_rainy - pusher_sunny:.1f}%p vs sunny",
                xy=(1, pusher_rainy), xytext=(1.5, pusher_rainy + 5),
                fontsize=9, color="#2C3E7A",
                arrowprops=dict(arrowstyle="->", color="#2C3E7A"),
            )
    except Exception:
        pass

    plt.tight_layout()
    path = OUTPUT_DIR / "jockey_weather_winrate.png"
    plt.savefig(path, dpi=120, bbox_inches="tight")
    plt.close()
    return path


# ────────────────────────────────────────────
# 4. 이상치 해석 — 도주 이벤트와 순위 관계
# ────────────────────────────────────────────

def plot_incident_analysis(df: pd.DataFrame) -> Path:
    """
    핵심 포인트:
    일반 ML이라면 runaway_occurred=1 데이터를 노이즈로 버리겠지만
    우리는 이것이 '기수-말 상호작용의 측정값'임을 안다.
    → 도주 발생 + 그래도 3위 이내 = 능력이 사건을 극복
    """
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # 도주 발생 여부별 평균 순위
    ax = axes[0]
    runaway_stats = df.groupby("runaway_occurred")["finish_pos"].agg(["mean","std","count"])
    labels = ["No Runaway", "Runaway Occurred"]
    means  = runaway_stats["mean"].values
    stds   = runaway_stats["std"].fillna(0).values
    bars   = ax.bar(labels, means, yerr=stds, capsize=5,
                    color=["#3B8BD4", "#D85A30"], alpha=0.85, width=0.5)
    ax.set_ylabel("Average Finish Position (lower = better)")
    ax.set_title("Runaway Event vs Finish Position", fontsize=12)
    for bar, m, n in zip(bars, means, runaway_stats["count"].values):
        ax.text(bar.get_x() + bar.get_width()/2,
                bar.get_height() + 0.2, f"n={n}\n{m:.1f}",
                ha="center", fontsize=9)
    ax.grid(True, axis="y", alpha=0.3)
    ax.invert_yaxis()

    # 근성 발동별 순위 분포
    ax2 = axes[1]
    for guts_val, color, label in [
        (0, "#AAAAAA", "No Guts"), (1, "#E8593C", "Guts Fired")
    ]:
        sub = df[df["guts_fired"] == guts_val]["finish_pos"]
        if not sub.empty:
            ax2.hist(sub, bins=range(1, 12), alpha=0.7,
                     color=color, label=f"{label} (n={len(sub)})", density=True)
    ax2.set_xlabel("Finish Position")
    ax2.set_ylabel("Density")
    ax2.set_title("Guts Activation vs Finish Distribution", fontsize=12)
    ax2.legend()
    ax2.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()
    path = OUTPUT_DIR / "incident_analysis.png"
    plt.savefig(path, dpi=120, bbox_inches="tight")
    plt.close()
    return path


# ────────────────────────────────────────────
# 5. ML 예측 모델 + Feature 중요도
# ────────────────────────────────────────────

FEATURE_COLS = [
    # 말 능력
    "speed_at_race", "stamina_at_race", "acceleration",
    "condition_index", "guts", "speed_ceiling_ratio",
    # 레이스 조건
    "distance_m", "field_size",
    # 기수
    "jockey_gate_skill", "jockey_control",
    "jockey_pace_reading", "jockey_drive_power", "jockey_whip_timing",
    "jockey_affinity",
    # 이벤트 (이상치 → Feature)
    "runaway_occurred", "guts_fired",
    "crowd_trapped", "any_incident",
    # 구간 스코어 (post-hoc Feature — 시뮬 분석용)
    "score_early", "score_final",
]

LABEL_COLS = ["jockey_type", "temperament", "surface", "weather",
              "preferred_pace", "track_condition"]


def train_and_evaluate(df: pd.DataFrame) -> dict:
    """
    RandomForest로 top3 피니시 예측.
    반환: 모델 성능 + feature importance DataFrame
    """
    data = df.copy()

    # 범주형 인코딩
    le_dict: dict = {}
    for col in LABEL_COLS:
        if col in data.columns:
            le = LabelEncoder()
            data[col + "_enc"] = le.fit_transform(data[col].fillna("unknown"))
            le_dict[col] = le

    enc_cols = [c + "_enc" for c in LABEL_COLS if c in data.columns]
    all_features = [f for f in FEATURE_COLS if f in data.columns] + enc_cols

    X = data[all_features].fillna(0)
    y = data["top3_finish"]

    if len(X) < 30:
        return {"error": f"데이터 부족 ({len(X)}건, 최소 30건 필요)"}

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=200, max_depth=8,
        min_samples_leaf=3, random_state=42, n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred   = model.predict(X_test)
    cv_score = cross_val_score(model, X, y, cv=5, scoring="f1").mean()

    # Feature 중요도
    fi = pd.DataFrame({
        "feature":   all_features,
        "importance": model.feature_importances_,
    }).sort_values("importance", ascending=False).head(15)

    return {
        "model":          model,
        "cv_f1":          round(cv_score, 4),
        "test_accuracy":  round((y_pred == y_test).mean(), 4),
        "feature_importance": fi,
        "n_train":        len(X_train),
        "n_test":         len(X_test),
        "class_dist":     y.value_counts().to_dict(),
    }


def plot_feature_importance(fi_df: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(10, 6))

    colors = []
    for feat in fi_df["feature"]:
        if feat in ("runaway_occurred", "guts_fired",
                    "crowd_trapped", "any_incident"):
            colors.append("#E8593C")   # 이벤트 Feature → 빨강
        elif feat.startswith("score_"):
            colors.append("#9B59B6")   # 구간 스코어 → 보라
        elif "jockey" in feat:
            colors.append("#2E9E6B")   # 기수 → 초록
        else:
            colors.append("#3B6CC4")   # 말 능력 → 파랑

    ax.barh(fi_df["feature"][::-1],
            fi_df["importance"][::-1],
            color=colors[::-1], alpha=0.85)
    ax.set_xlabel("Feature Importance (MDI)", fontsize=11)
    ax.set_title("Race Outcome Predictor — Feature Importance\n"
                 "(Red=Incident, Purple=Phase Score, Green=Jockey, Blue=Horse)",
                 fontsize=12, pad=10)
    ax.grid(True, axis="x", alpha=0.3)

    # 이벤트 Feature 강조 주석
    for i, (feat, imp) in enumerate(
        zip(fi_df["feature"][::-1], fi_df["importance"][::-1])
    ):
        if feat in ("runaway_occurred", "guts_fired"):
            ax.text(imp + 0.001, i, f"★ {imp:.3f}",
                    va="center", fontsize=8, color="#C0392B")

    plt.tight_layout()
    path = OUTPUT_DIR / "feature_importance.png"
    plt.savefig(path, dpi=120, bbox_inches="tight")
    plt.close()
    return path


# ────────────────────────────────────────────
# 통합 실행
# ────────────────────────────────────────────

def run_full_analysis() -> dict:
    print("[분석] 데이터 로드 중...")
    df = load_and_preprocess()
    print(f"  레이스 기록: {len(df):,}건")
    print(f"  도주 발생: {df['runaway_occurred'].sum()}건  "
          f"근성 발동: {df['guts_fired'].sum()}건")

    results = {"n_records": len(df)}

    print("\n[분석] 성장 곡선 생성...")
    try:
        p = plot_growth_curves()
        print(f"  저장: {p.name}")
        results["growth_curve"] = str(p)
    except Exception as e:
        print(f"  건너뜀: {e}")

    print("\n[분석] 기수 유형 × 날씨 분석...")
    try:
        p = plot_jockey_weather_analysis(df)
        print(f"  저장: {p.name}")
        results["jockey_weather"] = str(p)

        # 텍스트 인사이트
        pivot = (df.groupby(["jockey_type","weather"])["win"]
                 .mean().unstack(fill_value=0) * 100)
        if "rainy" in pivot.columns and "sunny" in pivot.columns:
            best_rain = pivot["rainy"].idxmax()
            diff = pivot.loc[best_rain,"rainy"] - pivot.loc[best_rain,"sunny"]
            if diff > 0:
                print(f"  인사이트: 비 오는 날 {best_rain}형 기수 승률 "
                      f"+{diff:.1f}%p (맑은 날 대비)")
    except Exception as e:
        print(f"  건너뜀: {e}")

    print("\n[분석] 이상치(이벤트) 분석...")
    try:
        p = plot_incident_analysis(df)
        print(f"  저장: {p.name}")
        results["incident_analysis"] = str(p)
    except Exception as e:
        print(f"  건너뜀: {e}")

    print("\n[ML] 모델 학습 및 평가...")
    ml = train_and_evaluate(df)
    if "error" not in ml:
        print(f"  훈련:{ml['n_train']}건  테스트:{ml['n_test']}건")
        print(f"  CV F1 Score  : {ml['cv_f1']:.4f}")
        print(f"  Test Accuracy: {ml['test_accuracy']:.4f}")
        print(f"\n  Top 5 Feature:")
        for _, row in ml["feature_importance"].head(5).iterrows():
            tag = " ★이벤트Feature" if row["feature"] in (
                "runaway_occurred","guts_fired","crowd_trapped") else ""
            print(f"    {row['feature']:<28} {row['importance']:.4f}{tag}")

        p = plot_feature_importance(ml["feature_importance"])
        print(f"\n  Feature 중요도 그래프: {p.name}")
        results["ml_cv_f1"]          = ml["cv_f1"]
        results["ml_test_accuracy"]  = ml["test_accuracy"]
        results["feature_importance"] = str(p)
    else:
        print(f"  {ml['error']}")

    print(f"\n✅ 분석 완료 — {OUTPUT_DIR}")
    return results


if __name__ == "__main__":
    run_full_analysis()
