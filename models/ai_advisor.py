"""
ai_advisor.py — AI 리스크 어드바이저

핵심 수식:
  P_injury = 1 / (1 + e^{-k * (risk_index - threshold)})

  risk_index = 피로도 기반 + 기성 보정 + 최근 3주 훈련 강도 가중합

포트폴리오 어필 포인트:
  1. 시그모이드 함수를 직접 구현 (numpy 없이도 동작)
  2. 시계열 데이터(훈련 로그)에서 특성(feature)을 추출
  3. 자연어 추천 멘트를 로직 기반으로 생성
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models.horse import Horse


# ────────────────────────────────────────────
# 상수
# ────────────────────────────────────────────

# 시그모이드 기울기: k가 클수록 위험 구간에서 확률이 급격히 상승
SIGMOID_K         = 0.12
# 위험 지수 임계값: 이 값 근처에서 P = 0.5
RISK_THRESHOLD    = 55.0
# 기성별 피로 누적 속도 배율
TEMPERAMENT_FATIGUE_RATE = {
    "calm":    1.00,
    "hot":     1.20,   # 다혈질 → 1.2배 빠르게 누적
    "lazy":    0.90,
    "brave":   1.05,
    "nervous": 1.15,
}
# 훈련 강도 가중치 (최근 훈련일수록 가중치 높음)
RECENCY_WEIGHTS = [0.5, 0.3, 0.2]   # [1주 전, 2주 전, 3주 전]


# ────────────────────────────────────────────
# 핵심 함수들
# ────────────────────────────────────────────

def sigmoid(x: float) -> float:
    """표준 시그모이드. 수치 안정성을 위해 overflow 처리."""
    try:
        return 1.0 / (1.0 + math.exp(-x))
    except OverflowError:
        return 0.0 if x < 0 else 1.0


def compute_risk_index(horse: "Horse") -> float:
    """
    부상 위험 지수 (0~100 스케일)를 계산한다.

    구성 요소:
      A. 현재 피로도 (40%)
      B. 기성 보정  (20%)
      C. 최근 3주 훈련 강도 가중합 (40%)

    각 요소를 0~100으로 정규화한 뒤 가중 합산.
    """
    # A. 피로도 성분
    fatigue_component = horse.fatigue   # 이미 0~100

    # B. 기성 보정 — 예민할수록 같은 피로도에서 위험이 높음
    temp_rate    = TEMPERAMENT_FATIGUE_RATE.get(horse.temperament.value, 1.0)
    temp_penalty = (temp_rate - 1.0) * 50   # 1.2배 → +10점, 0.9배 → -5점

    # C. 최근 3주 훈련 강도 (TrainingRecord.fatigue_added 를 강도 지표로 사용)
    recent_logs = horse.training_log[-3:]   # 최신 3개
    if recent_logs:
        # 로그가 3개 미만이면 있는 것만 사용 (weights를 뒤에서부터 맞춤)
        weights  = RECENCY_WEIGHTS[-len(recent_logs):]
        weighted = sum(
            log.fatigue_added * w
            for log, w in zip(reversed(recent_logs), weights)
        )
        # fatigue_added 평균이 20 → 중간 강도로 가정, 100으로 정규화
        training_component = min(100.0, weighted / 20.0 * 50)
    else:
        training_component = 0.0

    # 가중 합산
    risk_index = (
        fatigue_component    * 0.40 +
        temp_penalty         * 0.20 +
        training_component   * 0.40
    )

    return round(risk_index, 2)


def compute_injury_probability(risk_index: float) -> float:
    """
    시그모이드 함수로 부상 확률(0~1)을 계산.

    P = 1 / (1 + e^{-k * (risk_index - threshold)})
    """
    x = SIGMOID_K * (risk_index - RISK_THRESHOLD)
    return round(sigmoid(x), 4)


# ────────────────────────────────────────────
# AI 어드바이저 클래스
# ────────────────────────────────────────────

class AIAdvisor:
    """
    말의 현재 상태를 분석해 유저에게 자연어 권고문을 생성한다.

    포트폴리오 관점:
      - 규칙 기반 추론(Rule-Based Reasoning)을 명시적으로 구현
      - 추후 LLM API 연동으로 교체 가능한 인터페이스 설계
    """

    def analyze(self, horse: "Horse") -> dict:
        """
        말의 부상 위험을 분석하고 추천 행동을 반환한다.

        반환값:
          risk_index        — 위험 지수 (0~100)
          injury_probability — 부상 확률 (0~1)
          risk_level        — "낮음" / "주의" / "위험" / "위기"
          recommendation    — 추천 행동 코드 ("train" / "light" / "rest" / "retire_watch")
          advice_text       — 유저에게 보여줄 자연어 멘트
          breakdown         — 세부 요인 분해 (디버그·UI용)
        """
        risk_index = compute_risk_index(horse)
        prob       = compute_injury_probability(risk_index)

        # 위험 단계 분류
        if prob < 0.25:
            risk_level = "낮음"
        elif prob < 0.50:
            risk_level = "주의"
        elif prob < 0.75:
            risk_level = "위험"
        else:
            risk_level = "위기"

        # 추천 행동 결정
        recommendation = self._decide_recommendation(prob, horse)

        # 자연어 멘트 생성
        advice_text = self._generate_advice(horse, risk_index, prob, risk_level, recommendation)

        # 세부 분해 (UI 그래프용)
        breakdown = {
            "fatigue_weight":    round(horse.fatigue * 0.40, 2),
            "temperament_weight": round(
                (TEMPERAMENT_FATIGUE_RATE.get(horse.temperament.value, 1.0) - 1.0) * 50 * 0.20, 2
            ),
            "training_weight": round(risk_index - horse.fatigue * 0.40, 2),
        }

        return {
            "risk_index":          risk_index,
            "injury_probability":  prob,
            "risk_level":          risk_level,
            "recommendation":      recommendation,
            "advice_text":         advice_text,
            "breakdown":           breakdown,
        }

    # ── 내부 헬퍼 ──────────────────────────────

    def _decide_recommendation(self, prob: float, horse: "Horse") -> str:
        """
        확률과 말의 상태를 종합해 행동 코드를 결정.
        단순 확률이 아니라 '현재 피로 + 정신 상태'를 함께 본다.
        """
        if prob >= 0.75:
            return "rest"          # 방목 필수
        elif prob >= 0.50:
            if horse.mental_state < 50:
                return "rest"      # 정신까지 무너지면 방목
            return "light"         # 가벼운 훈련만
        elif prob >= 0.25:
            if horse.fitness < 60:
                return "light"
            return "train"         # 보통 훈련 가능, 주의 필요
        else:
            return "train"         # 정상 훈련

    def _generate_advice(
        self,
        horse: "Horse",
        risk_index: float,
        prob: float,
        risk_level: str,
        recommendation: str,
    ) -> str:
        """
        로직 기반으로 자연어 추천 멘트를 조립한다.
        각 문장은 독립적인 조건에서 선택되므로 확장이 쉽다.
        """
        temp_rate  = TEMPERAMENT_FATIGUE_RATE.get(horse.temperament.value, 1.0)
        temp_name  = {
            "hot": "다혈질", "nervous": "예민", "lazy": "나태",
            "brave": "담력형", "calm": "냉정",
        }.get(horse.temperament.value, "")

        parts: list[str] = []

        # 1. 기성 설명
        if temp_rate > 1.0:
            parts.append(
                f"이 말은 '{temp_name}' 기성으로 인해 훈련 시 피로 누적 속도가 "
                f"일반 마필 대비 {temp_rate:.1f}배 빠릅니다."
            )

        # 2. 현재 수치 요약
        parts.append(
            f"현재 컨디션 {horse.fitness:.0f}/100, 피로도 {horse.fatigue:.0f}/100이며 "
            f"부상 위험 지수가 {prob * 100:.0f}%에 도달했습니다."
        )

        # 3. 최근 훈련 강도 언급
        recent = horse.training_log[-3:]
        if recent:
            avg_fatigue = sum(r.fatigue_added for r in recent) / len(recent)
            if avg_fatigue > 20:
                parts.append(
                    f"최근 {len(recent)}주간 평균 훈련 피로 부하가 {avg_fatigue:.1f}로 높은 편입니다."
                )

        # 4. 추천 행동
        action_text = {
            "rest":  "치료보다는 방목을 통해 기성을 안정시키는 것을 추천합니다.",
            "light": "이번 주는 갤럽 대신 워킹 위주의 가벼운 조교를 권장합니다.",
            "train": "현재 상태로 정상 훈련이 가능하나 피로도 추이를 지속 관찰하세요.",
        }.get(recommendation, "")
        parts.append(action_text)

        return " ".join(parts)
