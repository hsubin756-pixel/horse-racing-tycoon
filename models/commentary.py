"""
commentary.py — 레이스 실황 해설 시스템

구간별 중계:
  게이트 → 초반 → 중반전반 → 중반후반 → 직선진입 → 최종직선

해설 스타일:
  실제 경마 중계를 모티브로 긴장감과 감정을 담은 텍스트 생성.
  같은 상황에서도 여러 버전의 해설 중 랜덤 선택 → 반복감 감소.
"""

from __future__ import annotations
import random
from dataclasses import dataclass
from typing import Optional


@dataclass
class PhaseCommentary:
    phase: str
    text:  str


class RaceCommentator:
    """
    레이스 전 과정의 해설을 생성한다.
    horse_name, jockey_name, rivals 정보를 받아
    상황에 맞는 텍스트를 반환한다.
    """

    def __init__(self, horse_name: str, jockey_name: str,
                 race_name: str, field_size: int):
        self.horse   = horse_name
        self.jockey  = jockey_name
        self.race    = race_name
        self.field   = field_size

    # ── 레이스 전 소개 ────────────────────────

    def pre_race(self, gate_no: int, popularity: int,
                 weight: float, odds: float) -> str:
        pop_str = f"{popularity}번인기"
        lines = [
            f"  {'─'*50}",
            f"  🎙  {self.race} 실황 중계",
            f"  {'─'*50}",
            f"",
            f"  {self.horse} — {gate_no}번 게이트  |  {pop_str}  |  "
            f"부담 {weight:.0f}kg  |  배당 {odds:.1f}배",
            f"",
        ]

        intros = [
            f"  오늘의 주목마 {self.horse}. "
            f"{self.jockey} 기수가 안장에 올랐습니다.",
            f"  {self.horse}, {pop_str}로 출전합니다. "
            f"기수는 {self.jockey}.",
            f"  {self.field}두가 출전하는 이 레이스. "
            f"{self.horse}의 컨디션은 어떨까요.",
        ]
        lines.append(random.choice(intros))
        return "\n".join(lines)

    # ── 구간별 실황 ───────────────────────────

    def gate_comment(self, current_pos: int,
                     incident: Optional[str] = None) -> str:
        if incident and "거부" in incident:
            return random.choice([
                f"  아! {self.horse} 게이트 진입을 주저합니다! "
                f"출발이 늦었습니다!",
                f"  {self.horse} 게이트에서 버팁니다. "
                f"{self.jockey} 기수 당황한 모습.",
            ])
        pos_txt = self._pos_text(current_pos, self.field)
        return random.choice([
            f"  게이트 오픈! {self.horse} {pos_txt} 출발.",
            f"  스타트! {self.horse} {pos_txt} 위치합니다.",
            f"  레이스 시작. {self.horse} {pos_txt}.",
        ])

    def early_comment(self, current_pos: int,
                      incident: Optional[str] = None) -> str:
        if incident and "도주" in incident:
            return random.choice([
                f"  이런! {self.horse}가 갑자기 선두로 돌진합니다! "
                f"{self.jockey} 기수 필사적으로 고삐를 당기고 있습니다!",
                f"  {self.horse} 폭주! 예정에 없던 선행입니다. "
                f"기수와 말의 힘겨루기가 시작됐습니다!",
            ])
        pos_txt = self._pos_text(current_pos, self.field)
        return random.choice([
            f"  1코너. {self.horse} {pos_txt} 위치. "
            f"페이스는 {'하이 페이스' if random.random() < 0.4 else '평균 페이스'}.",
            f"  초반 페이스 형성. {self.horse} {pos_txt} 추진 중.",
            f"  2코너 통과. {self.horse} {pos_txt}에서 호흡을 고릅니다.",
        ])

    def mid_comment(self, current_pos: int, stamina_ok: bool,
                    incident: Optional[str] = None) -> str:
        if incident and "갇힘" in incident:
            return random.choice([
                f"  {self.horse} 마군 속에 갇혔습니다! "
                f"{self.jockey} 기수 돌파구를 찾는 중.",
                f"  포위된 {self.horse}. 빠져나올 수 있을까요.",
            ])
        if not stamina_ok:
            return random.choice([
                f"  {self.horse} 페이스가 다소 떨어집니다. "
                f"지구력이 관건입니다.",
                f"  중반. {self.horse} 약간 힘들어 보입니다.",
            ])
        pos_txt = self._pos_text(current_pos, self.field)
        return random.choice([
            f"  3코너. {self.horse} {pos_txt}. 여전히 여유 있는 움직임.",
            f"  중반 통과. {self.horse} {pos_txt}에서 기회를 노립니다.",
            f"  {self.horse} {pos_txt}. {self.jockey} 기수 침착하게 운전 중.",
        ])

    def pre_final_comment(self, current_pos: int,
                          incident: Optional[str] = None) -> str:
        if incident and "헛딛음" in incident:
            return random.choice([
                f"  {self.horse} 직선 진입 직전 발이 흔들렸습니다! "
                f"피로가 쌓인 모습.",
                f"  아차! {self.horse} 균형을 잃을 뻔했습니다.",
            ])
        pos_txt = self._pos_text(current_pos, self.field)
        urgency = random.choice([
            f"  4코너! {self.horse} {pos_txt}! 이제 최후의 승부처입니다!",
            f"  직선 진입! {self.horse} {pos_txt}에서 스퍼트 준비!",
            f"  최종 코너! {self.horse} {pos_txt}! {self.jockey} 기수 손이 움직입니다!",
        ])
        return urgency

    def final_comment(self, current_pos: int, guts_fired: bool,
                      backfire: bool, incident: Optional[str] = None) -> str:
        if backfire:
            return random.choice([
                f"  {self.horse} 과한 채찍에 위축되는 모습입니다. "
                f"컨디션 저하가 역효과로 나타났습니다.",
                f"  아쉽습니다. {self.horse} 막판에 힘이 빠집니다.",
            ])
        if guts_fired:
            return random.choice([
                f"  {self.horse} 한계를 넘었습니다!!! "
                f"지쳐있음에도 포기하지 않습니다! "
                f"{self.jockey} 기수와 말이 하나가 됐습니다!!!",
                f"  믿을 수 없습니다! {self.horse} 근성으로 돌진합니다! "
                f"이것이 이 말의 진짜 모습입니다!!!",
                f"  {self.horse}!!!!! 채찍 한 번에 폭발합니다! "
                f"관중이 일어섭니다!!!",
            ])
        pos_txt = self._pos_text(current_pos, self.field)
        if current_pos == 1:
            return random.choice([
                f"  선두는 {self.horse}!!! {self.jockey} 기수 선두 질주!!!",
                f"  {self.horse} 앞섰습니다!!! 버텨낼 수 있을까요!!!",
            ])
        elif current_pos <= 3:
            return random.choice([
                f"  {self.horse} {pos_txt}에서 추격! 선두가 보입니다!",
                f"  {self.horse} 외곽으로 빠져나옵니다! {pos_txt}!",
            ])
        else:
            return random.choice([
                f"  {self.horse} {pos_txt}. 역전은 어렵습니다.",
                f"  {self.horse} 힘겹게 달립니다. {pos_txt}.",
            ])

    # ── 최종 결과 해설 ─────────────────────────

    def result_comment(self, finish_pos: int, field_size: int,
                       had_runaway: bool, margin: str = "") -> str:
        if finish_pos == 1:
            if had_runaway:
                return random.choice([
                    f"  {self.horse} 우승!!!!! 도주라는 큰 실수에도 불구하고 "
                    f"능력으로 돌파했습니다! 이 말의 저력을 보여줬습니다!",
                    f"  믿기 어렵습니다. 도주로 크게 뒤처졌던 {self.horse}가 "
                    f"결국 1착! 타고난 능력이 모든 것을 뒤집었습니다!",
                ])
            return random.choice([
                f"  {self.horse} 우승!!!!! "
                f"{self.jockey} 기수 두 손을 들었습니다! 완벽한 레이스!",
                f"  1착 {self.horse}!!!!! 마주님, 축하드립니다!!!",
                f"  {self.horse}!!!!! {field_size}두를 제치고 정상에 섰습니다!",
            ])
        elif finish_pos == 2:
            return random.choice([
                f"  2착 {self.horse}. 아쉽습니다{margin}. "
                f"다음엔 반드시 설욕할 것입니다.",
                f"  {self.horse} 2착. 박빙의 레이스였습니다.",
            ])
        elif finish_pos <= 5:
            return f"  {self.horse} {finish_pos}착. 입상권 레이스였습니다."
        else:
            return f"  {self.horse} {finish_pos}착. 다음을 기약합니다."

    # ── 헬퍼 ─────────────────────────────────

    def _pos_text(self, pos: int, field: int) -> str:
        if pos == 1:
            return "선두"
        elif pos <= field // 4:
            return f"선단 {pos}번째"
        elif pos <= field // 2:
            return f"중단 {pos}번째"
        else:
            return f"후방 {pos}번째"
