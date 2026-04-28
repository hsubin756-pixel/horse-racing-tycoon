"""
popularity.py — 인기(人気) 시스템

핵심 철학:
  능력치와 인기는 완전히 분리된다.
  느리지만 극적인 레이스를 하는 말이 더 사랑받을 수 있다.
  유저가 애정을 가진 말로 만년 하위인기를 뚫고 G1을 이길 때
  — 그 순간이 이 게임의 가장 강렬한 감정이다.

인기 결정 요소:
  1. Charisma (선천적, 숨겨진 스탯)  — 타고난 아우라
  2. Race Story Score               — 얼마나 극적인 레이스를 했는가
  3. Win Count × Grade              — 성적 기반 인기
  4. Owner Fame                     — 유명 마주의 말은 주목받는다
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ────────────────────────────────────────────
# 레이스 서술 타입
# ────────────────────────────────────────────

class RaceNarrativeType(Enum):
    """레이스가 어떤 이야기를 만들었는가"""
    DOMINANT    = "dominant"     # 압도적 승리
    COMEBACK    = "comeback"     # 역전승 (도주 후 재스퍼트 등)
    PHOTO_FINISH= "photo_finish" # 박빙의 승리
    HEARTBREAK  = "heartbreak"   # 근소 패배
    UPSET       = "upset"        # 파란 (저인기로 우승)
    LEGEND      = "legend"       # 전설적 레이스 (특수 조건)
    ORDINARY    = "ordinary"     # 평범


@dataclass
class RaceMemory:
    """
    말이 기억하는 레이스 한 건.
    브리딩 시 자마에게 '특수 스킬'로 전달될 수 있다.
    """
    week:          int
    season:        int
    race_name:     str
    grade:         str
    finish_pos:    int
    field_size:    int
    narrative_type: RaceNarrativeType
    story_text:    str            # 유저에게 보이는 서술
    fame_gained:   int            # 이 레이스로 얻은 명성
    popularity_delta: float       # 인기 변화량


# ────────────────────────────────────────────
# 인기 관리 클래스
# ────────────────────────────────────────────

class PopularityManager:
    """
    말 한 마리의 인기를 관리한다.

    popularity_score : 0~100 (유저에게는 인기 순위로만 표시)
    charisma         : 0.0~1.0 (숨겨진 스탯 — 타고난 아우라)
    fan_count        : 팬 누적 수 (명성과 별개)
    race_memories    : 레이스 서술 기록 (브리딩 특수 스킬 판정에 사용)
    """

    def __init__(self, horse_name: str, charisma: Optional[float] = None):
        self.horse_name      = horse_name

        # 카리스마: 태어날 때 결정, 유저에게 직접 공개 안 됨
        self.charisma        = charisma if charisma is not None else round(random.betavariate(2, 3), 3)
        # betavariate(2,3) → 0.4 근처에 분포, 가끔 0.8 이상 나오는 구조

        self.popularity_score: float = 10.0   # 초기 인기 낮음
        self.fan_count:        int   = 0
        self.race_memories:    list[RaceMemory] = []

    # ── 레이스 후 인기 업데이트 ─────────────────

    def update_after_race(
        self,
        race_name:    str,
        grade:        str,
        finish_pos:   int,
        field_size:   int,
        had_incident: bool,   # 도주 등 극적 이벤트 여부
        margin:       float,  # 앞 말과의 스코어 차이 (작을수록 박빙)
        week:         int,
        season:       int,
        owner_fame:   int,
    ) -> RaceMemory:
        """
        레이스 결과를 받아 인기를 갱신하고 RaceMemory를 생성한다.
        """
        narrative, story, pop_delta, fame_gain = self._generate_narrative(
            race_name, grade, finish_pos, field_size,
            had_incident, margin
        )

        # 카리스마 보정: 카리스마 높은 말은 같은 레이스도 더 화제가 됨
        pop_delta *= (1.0 + self.charisma * 0.5)

        # 인기 갱신 (0~100 클램핑)
        self.popularity_score = max(0.0, min(100.0, self.popularity_score + pop_delta))

        # 팬 증가
        fan_gain = int(pop_delta * 100 * (1 + self.charisma))
        self.fan_count = max(0, self.fan_count + fan_gain)

        memory = RaceMemory(
            week=week, season=season,
            race_name=race_name, grade=grade,
            finish_pos=finish_pos, field_size=field_size,
            narrative_type=narrative,
            story_text=story,
            fame_gained=fame_gain,
            popularity_delta=round(pop_delta, 2),
        )
        self.race_memories.append(memory)
        return memory

    def _generate_narrative(
        self,
        race_name: str,
        grade: str,
        finish_pos: int,
        field_size: int,
        had_incident: bool,
        margin: float,
    ) -> tuple[RaceNarrativeType, str, float, int]:
        """
        레이스 서술 타입, 스토리 텍스트, 인기 변화량, 명성 획득을 결정.
        """
        pop_tier = self._popularity_tier()   # 출전 전 인기 순위 근사값
        is_upset = (finish_pos == 1 and pop_tier >= 5)  # 저인기 우승 = 파란

        # ── 타입 결정 우선순위 ──
        if grade in ("g1", "g2") and finish_pos == 1 and is_upset:
            narrative  = RaceNarrativeType.LEGEND
            pop_delta  = +30.0
            fame_gain  = 50
        elif is_upset and finish_pos == 1:
            narrative  = RaceNarrativeType.UPSET
            pop_delta  = +20.0
            fame_gain  = 20
        elif had_incident and finish_pos <= 3:
            # 도주 후에도 3착 이내 — 능력이 사고를 덮음
            narrative  = RaceNarrativeType.COMEBACK
            pop_delta  = +18.0
            fame_gain  = 25
        elif finish_pos == 1 and margin < 2.0:
            narrative  = RaceNarrativeType.PHOTO_FINISH
            pop_delta  = +12.0
            fame_gain  = 10
        elif finish_pos == 1:
            narrative  = RaceNarrativeType.DOMINANT
            pop_delta  = +8.0
            fame_gain  = 8
        elif finish_pos == 2 and margin < 1.5:
            narrative  = RaceNarrativeType.HEARTBREAK
            pop_delta  = +5.0   # 지더라도 박빙이면 인기 오름
            fame_gain  = 3
        elif finish_pos > field_size // 2:
            narrative  = RaceNarrativeType.ORDINARY
            pop_delta  = -3.0
            fame_gain  = 0
        else:
            narrative  = RaceNarrativeType.ORDINARY
            pop_delta  = +1.0
            fame_gain  = 1

        story = self._craft_story(race_name, grade, finish_pos,
                                  field_size, narrative, had_incident)
        return narrative, story, pop_delta, fame_gain

    def _craft_story(
        self,
        race_name: str, grade: str,
        pos: int, field: int,
        narrative: RaceNarrativeType,
        had_incident: bool,
    ) -> str:
        """레이스 스토리 텍스트 생성"""
        grade_label = grade.upper()
        stories = {
            RaceNarrativeType.LEGEND: (
                f"【전설】{race_name}({grade_label}) — "
                f"{field}두 중 {pos}착. "
                f"관중은 이 레이스를 오래도록 기억할 것이다."
            ),
            RaceNarrativeType.UPSET: (
                f"【파란】{race_name}({grade_label}) — "
                f"저인기를 딛고 {pos}착. "
                f"실력을 의심했던 모든 이들의 입을 다물게 했다."
            ),
            RaceNarrativeType.COMEBACK: (
                f"【역전】{race_name}({grade_label}) — "
                f"{'도주 후 제압당해 크게 뒤처졌지만 ' if had_incident else ''}"
                f"최종 직선에서 폭발적인 스퍼트로 {pos}착. "
                f"이 말의 저력을 다시 한 번 증명했다."
            ),
            RaceNarrativeType.PHOTO_FINISH: (
                f"【사진판정】{race_name}({grade_label}) — "
                f"코 차이로 {pos}착. "
                f"관중석은 결과 발표까지 숨을 죽였다."
            ),
            RaceNarrativeType.DOMINANT: (
                f"【압승】{race_name}({grade_label}) — "
                f"{pos}착. 여유있는 승리로 진정한 강함을 보여줬다."
            ),
            RaceNarrativeType.HEARTBREAK: (
                f"【석패】{race_name}({grade_label}) — "
                f"{pos}착. 코 차이의 패배. "
                f"팬들의 마음을 더욱 뜨겁게 만든 레이스였다."
            ),
            RaceNarrativeType.ORDINARY: (
                f"{race_name}({grade_label}) — {pos}착 / {field}두."
            ),
        }
        return stories.get(narrative, f"{race_name} {pos}착")

    # ── 레이스 당일 인기 효과 ───────────────────

    def race_day_charisma_bonus(self, is_home_track: bool = False) -> float:
        """
        레이스 당일 카리스마가 주는 미세한 성능 보정.

        카리스마가 높은 말은 관중의 함성에서 에너지를 얻는다.
        (이것이 "쇼맨십" 효과의 수치 표현)
        수치는 작지만, 박빙 레이스에서 결정적이 될 수 있다.
        """
        base_bonus = self.charisma * 2.0         # 최대 +2.0pt
        crowd_bonus = (self.fan_count / 50_000) * 1.5  # 팬 5만 = +1.5pt
        home_bonus  = 0.5 if is_home_track else 0.0
        return round(base_bonus + crowd_bonus + home_bonus, 2)

    def upset_prize_multiplier(self) -> float:
        """
        저인기로 우승 시 파란 보너스 배율.
        1번인기(인기 높음)로 이기면 1.0배,
        10번인기 이하(인기 낮음)로 이기면 최대 3.0배.
        """
        tier = self._popularity_tier()
        if tier <= 1:   return 1.0
        if tier <= 3:   return 1.3
        if tier <= 6:   return 1.8
        return 3.0

    # ── 브리딩용 특수 스킬 판정 ─────────────────

    def derive_legacy_skills(self) -> list[str]:
        """
        이 말의 레이스 이력에서 자마에게 전달 가능한 '특수 스킬'을 도출.

        스킬은 브리딩 시 확률적으로 유전된다.
        이 함수가 반환하는 것은 '후보 스킬 목록'이며,
        실제 유전 여부는 BreedingEngine이 결정한다.
        """
        skills = []
        mem    = self.race_memories

        comeback_count  = sum(1 for m in mem if m.narrative_type == RaceNarrativeType.COMEBACK)
        legend_count    = sum(1 for m in mem if m.narrative_type == RaceNarrativeType.LEGEND)
        upset_count     = sum(1 for m in mem if m.narrative_type == RaceNarrativeType.UPSET)
        heartbreak_count= sum(1 for m in mem if m.narrative_type == RaceNarrativeType.HEARTBREAK)
        g1_wins         = sum(1 for m in mem if m.grade == "g1" and m.finish_pos == 1)

        # comeback: 도주 후 역전 경험 2회 이상
        if comeback_count >= 2:
            skills.append("comeback")     # 도주 후 rage_bonus 2배

        # iron_will: G1 우승 경험
        if g1_wins >= 1:
            skills.append("iron_will")    # 최종직선 가속력 +15%

        # crowd_king: 전설적 레이스
        if legend_count >= 1:
            skills.append("crowd_king")   # 대형 레이스 마군 페널티 무효

        # upset_dna: 파란 우승 경험
        if upset_count >= 2:
            skills.append("upset_dna")    # 저인기 시 스코어 보정 +5

        # glass_heart: 박빙 패배가 많으면 반대로 약점 스킬 (흥미 요소)
        if heartbreak_count >= 3:
            skills.append("glass_heart")  # 박빙 레이스에서 멘탈 저하 확률

        # charisma_bloodline: 카리스마가 높으면 자마에게 전달
        if self.charisma >= 0.75:
            skills.append("charisma_bloodline")  # 자마 팬덤 성장 속도 +50%

        return skills

    # ── 표시용 ─────────────────────────────────

    def popularity_label(self) -> str:
        """유저에게 보이는 인기 설명"""
        tier = self._popularity_tier()
        labels = {
            1: "1번인기 ★★★★★",
            2: "2번인기 ★★★★",
            3: "3번인기 ★★★",
            4: "4번인기 ★★",
            5: "5번인기 ★",
        }
        return labels.get(tier, f"{tier}번인기 (인기없음)")

    def charisma_hint(self) -> str:
        """카리스마 수치는 숨기고, 관찰자 시점 묘사만 제공"""
        if self.charisma >= 0.80:
            return "이 말은 등장만으로 관중의 시선을 사로잡는 무언가가 있습니다."
        elif self.charisma >= 0.60:
            return "레이스 스타일이 독특해서 팬들의 기억에 남는 말입니다."
        elif self.charisma >= 0.40:
            return "성적이 좋아지면서 서서히 팬이 늘고 있습니다."
        else:
            return "지금은 주목받지 못하지만, 언젠가 빛날 수도 있습니다."

    def _popularity_tier(self) -> int:
        """인기 점수를 1~10 순위로 변환 (1이 최고)"""
        if self.popularity_score >= 80: return 1
        if self.popularity_score >= 65: return 2
        if self.popularity_score >= 50: return 3
        if self.popularity_score >= 35: return 4
        if self.popularity_score >= 22: return 5
        if self.popularity_score >= 12: return 6
        if self.popularity_score >= 6:  return 7
        return 8

    def summary(self) -> dict:
        return {
            "popularity":      self.popularity_label(),
            "fan_count":       f"{self.fan_count:,}명",
            "charisma_hint":   self.charisma_hint(),
            "race_highlights": [
                m.story_text for m in self.race_memories
                if m.narrative_type != RaceNarrativeType.ORDINARY
            ][-3:],   # 최근 3개 하이라이트
        }
