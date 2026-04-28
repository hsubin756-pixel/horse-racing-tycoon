"""
race_narrative.py — 코너별 레이스 상황 생성기

역할:
  RaceSimulator의 결과(스코어)를 받아
  "1코너에서 내 말은 몇 위, 옆에는 누가, 마신 차는 얼마"
  같은 구체적인 서사 데이터를 생성한다.

생성하는 데이터:
  CornerSituation × 4   — 각 코너의 상황
  FinalSituation        — 최종직선 상황 (200m 지점, 골 지점)
  PostRaceEvent         — 결착 후 이벤트 (심의, 사진, 기록 등)
  RaceNarrative         — 전체 묶음
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional


# ── 페이스 시간 테이블 (등급 × 거리 기준) ──────────────

PACE_TIMES = {
    # (distance_m, grade) → (fast_sec, avg_sec, slow_sec) at 1000m
    (1200, "g1"):     (57.0, 58.5, 60.0),
    (1200, "g2"):     (57.5, 59.0, 60.5),
    (1600, "g1"):     (58.0, 59.5, 61.0),
    (1600, "g2"):     (58.5, 60.0, 61.5),
    (2000, "g1"):     (59.0, 60.5, 62.0),
    (2000, "g2"):     (59.5, 61.0, 63.0),
    (2400, "g1"):     (60.0, 61.5, 63.5),
    (2400, "g2"):     (60.5, 62.0, 64.0),
    (3000, "g1"):     (61.0, 62.5, 65.0),
    (3200, "g1"):     (61.5, 63.0, 65.5),
}

def get_pace_time(distance_m: int, grade: str, pace_type: str) -> str:
    key = (distance_m, grade)
    # 가장 가까운 거리 찾기
    if key not in PACE_TIMES:
        candidates = [(abs(k[0] - distance_m), k) for k in PACE_TIMES if k[1] == grade]
        if not candidates:
            candidates = [(abs(k[0] - distance_m), k) for k in PACE_TIMES]
        key = min(candidates)[1]

    fast, avg, slow = PACE_TIMES[key]
    base = {"하이 페이스": fast, "평균 페이스": avg, "슬로우 페이스": slow}.get(pace_type, avg)
    noise = random.uniform(-0.3, 0.3)
    secs = base + noise
    m = int(secs // 60)
    s = secs % 60
    return f"{m}:{s:04.1f}"


# ── 마신 차 텍스트 ────────────────────────────────────────

def lengths_text(lengths: float) -> str:
    if lengths < 0.05:   return "코 차이"
    if lengths < 0.15:   return "머리 차이"
    if lengths < 0.30:   return "목 차이"
    if lengths < 0.50:   return "반 마신"
    if lengths < 1.00:   return f"{lengths:.1f}마신"
    if lengths < 3.00:   return f"{lengths:.0f}마신"
    if lengths < 6.00:   return f"{int(lengths)}마신"
    return "대차"

def score_to_lengths(score_diff: float) -> float:
    """스코어 차이를 마신 차로 변환 (대략적 비례)"""
    return max(0.0, score_diff / 4.5)


# ── 데이터 클래스들 ───────────────────────────────────────

@dataclass
class CornerSituation:
    corner:        int            # 1~4
    label:         str            # "1코너", "2코너" 등
    my_pos:        int            # 내 말의 순위
    field_size:    int
    leader_name:   str            # 선두마 이름
    second_name:   Optional[str]  # 2위 말 이름
    beside_horse:  Optional[str]  # 바로 옆 말 이름
    gap_to_leader: float          # 선두까지 마신 차
    gap_ahead:     float          # 바로 앞 말까지
    gap_behind:    float          # 바로 뒤 말까지
    pace_time:     Optional[str]  # 1000m 통과 시간 (2코너에서만)
    pace_type:     str            # 하이/평균/슬로우 페이스
    movement:      str            # "유지" / "상승 N위" / "하락 N위"
    incidents:     list[str]      = field(default_factory=list)
    # ── 전체 필드 스냅샷 (순위순 말 이름 목록) ──
    field_snapshot: list[str]     = field(default_factory=list)


@dataclass
class FinalSituation:
    my_pos_200m:      int            # 200m 지점 순위
    leader_200m:      str
    rival_200m:       Optional[str]  # 나와 싸우는 말
    gap_200m:         float          # 200m 지점 마신 차 (선두에서)
    final_pos:        int            # 골 순위
    final_gap:        float          # 골 마신 차 (2위와의 차이)
    result_type:      str
    # "dominant"  — 2마신 이상 압승
    # "clear"     — 1마신 안팎
    # "close"     — 반마신 이내
    # "photo"     — 코~목 차이 사진 판정 가능성
    # "dead_heat" — 사실상 동착
    # "comeback"  — 도주 후 우승
    # "upset"     — 저인기 우승
    # "record"    — 레코드 타임
    photo_finish:     bool
    guts_fired:       bool
    had_runaway:      bool
    field_snapshot_200m: list[str] = field(default_factory=list)  # 200m 지점 전체 순위


@dataclass
class PostRaceEvent:
    photo_finish:     bool
    inquiry:          bool           # 심의 여부
    inquiry_horses:   list[str]
    inquiry_result:   str
    # "result_stands" — 결과 그대로
    # "places_changed" — 순위 변동
    new_record:       bool
    record_time:      str
    time_str:         str            # 레이스 타임
    no_incident:      bool           # 평온한 결착


@dataclass
class RaceNarrative:
    race_name:    str
    grade:        str
    distance_m:   int
    surface:      str
    weather:      str
    field_size:   int
    horse_name:   str
    jockey_name:  str
    corners:      list[CornerSituation]
    final:        FinalSituation
    post:         PostRaceEvent
    pre_drama:    list[str]    # 사전 소개용 드라마 텍스트


# ── 내러티브 생성 ─────────────────────────────────────────

class NarrativeGenerator:

    PHASE_WEIGHTS = {
        "gate":       0.08,
        "early":      0.23,   # 1코너까지
        "mid_front":  0.18,   # 2코너
        "mid_back":   0.20,   # 3코너
        "pre_final":  0.17,   # 4코너
        "final":      0.22,   # 최종직선 (별도 처리)
    }

    # phase_key, corner_no, label, show_pace_time
    PHASE_MAP = [
        ("early",     1, "1코너",        False),
        ("mid_front", 2, "2코너 반환점", True),
        ("mid_back",  3, "3코너",        False),
        ("pre_final", 4, "4코너",        False),
    ]

    def generate(
        self,
        race_name:     str,
        grade:         str,
        distance_m:    int,
        surface:       str,
        weather:       str,
        horse_name:    str,
        jockey_name:   str,
        player_result,       # RaceEntryResult
        all_results:  list,  # list[RaceEntryResult]
    ) -> RaceNarrative:

        field_size   = len(all_results)
        phase_keys   = ["gate","early","mid_front","mid_back","pre_final","final"]
        phase_weights = [self.PHASE_WEIGHTS[k] for k in phase_keys]

        # 각 말의 구간별 누적 스코어 계산
        cum_scores: dict[str, dict[str, float]] = {}
        for r in all_results:
            name   = r.entry.horse_name
            cumul  = 0.0
            cum_scores[name] = {}
            for k, w in zip(phase_keys, phase_weights):
                cumul += r.phase_scores.get(k, 0) * w
                cum_scores[name][k] = cumul

        # 페이스 타입 결정
        pace_type = random.choices(
            ["하이 페이스", "평균 페이스", "슬로우 페이스"],
            weights=[35, 45, 20],
        )[0]
        pace_time = get_pace_time(distance_m, grade, pace_type)

        # ── 코너별 상황 생성 ──
        prev_pos = None
        corners  = []
        for phase_key, corner_no, corner_label, show_pace in self.PHASE_MAP:
            # 이 시점의 순위 결정
            phase_scores_at_corner = {
                name: cum_scores[name][phase_key]
                for name in cum_scores
            }
            sorted_names = sorted(
                phase_scores_at_corner, key=phase_scores_at_corner.get, reverse=True
            )
            my_pos = sorted_names.index(horse_name) + 1

            leader_name  = sorted_names[0]
            second_name  = sorted_names[1] if len(sorted_names) > 1 else None
            beside_name  = self._get_beside(sorted_names, my_pos)

            # 마신 차 계산
            my_score     = phase_scores_at_corner[horse_name]
            leader_score = phase_scores_at_corner[leader_name]
            gap_to_leader = score_to_lengths(leader_score - my_score)

            if my_pos > 1:
                ahead_score = phase_scores_at_corner[sorted_names[my_pos - 2]]
                gap_ahead = score_to_lengths(ahead_score - my_score)
            else:
                gap_ahead = 0.0

            if my_pos < field_size:
                behind_score = phase_scores_at_corner[sorted_names[my_pos]]
                gap_behind = score_to_lengths(my_score - behind_score)
            else:
                gap_behind = 0.0

            # 이동 방향
            if prev_pos is None:
                movement = "유지"
            elif my_pos < prev_pos:
                movement = f"상승 {prev_pos - my_pos}위"
            elif my_pos > prev_pos:
                movement = f"하락 {my_pos - prev_pos}위"
            else:
                movement = "유지"
            prev_pos = my_pos

            # 이벤트
            incidents = []
            for inc in player_result.incidents:
                if inc.phase == corner_no:
                    incidents.append(inc.narrative)

            corner_sit = CornerSituation(
                corner=corner_no, label=corner_label,
                my_pos=my_pos, field_size=field_size,
                leader_name=leader_name, second_name=second_name,
                beside_horse=beside_name,
                gap_to_leader=round(gap_to_leader, 2),
                gap_ahead=round(gap_ahead, 2),
                gap_behind=round(gap_behind, 2),
                pace_time=pace_time if show_pace else None,
                pace_type=pace_type,
                movement=movement,
                incidents=incidents,
                field_snapshot=sorted_names,   # 전체 순위순 말 이름
            )
            corners.append(corner_sit)

        # ── 최종직선 상황 ──
        finish_pos  = player_result.finish_pos
        final_score = player_result.final_score

        # 200m 지점 순위 (pre_final 기준)
        pre_final_scores = {
            name: cum_scores[name]["pre_final"]
            for name in cum_scores
        }
        sorted_at_200 = sorted(pre_final_scores, key=pre_final_scores.get, reverse=True)
        pos_200m = sorted_at_200.index(horse_name) + 1
        leader_200m = sorted_at_200[0]

        # 직접 다투는 말 (바로 옆 순위)
        if pos_200m > 1:
            rival_200m = sorted_at_200[pos_200m - 2]
        elif len(sorted_at_200) > 1:
            rival_200m = sorted_at_200[1]
        else:
            rival_200m = None

        gap_200m = score_to_lengths(
            pre_final_scores.get(leader_200m, 0) - pre_final_scores.get(horse_name, 0)
        )

        # 골 시점 마신 차
        sorted_final = sorted(all_results, key=lambda r: r.final_score, reverse=True)
        if finish_pos == 1 and len(sorted_final) > 1:
            final_gap = score_to_lengths(
                final_score - sorted_final[1].final_score
            )
        elif finish_pos > 1:
            winner_score = sorted_final[0].final_score
            final_gap    = score_to_lengths(winner_score - final_score)
        else:
            final_gap = 0.0

        # 결과 타입
        had_runaway = any(
            i.incident_type.value == "runaway"
            for i in player_result.incidents
        )
        guts_fired = player_result.guts_revealed

        if finish_pos == 1:
            if final_gap >= 2.0:       result_type = "dominant"
            elif final_gap >= 1.0:     result_type = "clear"
            elif final_gap >= 0.30:    result_type = "close"
            elif final_gap >= 0.05:    result_type = "photo"
            else:                      result_type = "dead_heat"
            if had_runaway:            result_type = "comeback"
        else:
            result_type = "loss"

        photo = finish_pos == 1 and final_gap < 0.20
        if finish_pos > 1:
            # 2위 이하라도 박빙이면 사진
            second_gap = score_to_lengths(
                sorted_final[0].final_score - final_score
            ) if len(sorted_final) > 1 else 5.0
            photo = second_gap < 0.15 and finish_pos <= 2

        final_sit = FinalSituation(
            my_pos_200m=pos_200m,
            leader_200m=leader_200m,
            rival_200m=rival_200m,
            gap_200m=round(gap_200m, 2),
            final_pos=finish_pos,
            final_gap=round(final_gap, 2),
            result_type=result_type,
            photo_finish=photo,
            guts_fired=guts_fired,
            had_runaway=had_runaway,
            field_snapshot_200m=sorted_at_200,   # 200m 지점 전체 순위
        )

        # ── 결착 후 이벤트 ──
        post = self._generate_post_race(
            finish_pos, final_sit, all_results, horse_name, distance_m, grade
        )

        # ── 사전 드라마 텍스트 ──
        pre_drama = self._generate_pre_drama(
            all_results, horse_name, jockey_name, grade
        )

        return RaceNarrative(
            race_name=race_name, grade=grade,
            distance_m=distance_m, surface=surface,
            weather=weather, field_size=field_size,
            horse_name=horse_name, jockey_name=jockey_name,
            corners=corners, final=final_sit,
            post=post, pre_drama=pre_drama,
        )

    def _get_beside(self, sorted_names: list, my_pos: int) -> Optional[str]:
        """내 말 바로 옆 말 이름"""
        candidates = []
        if my_pos > 1:
            candidates.append(sorted_names[my_pos - 2])
        if my_pos < len(sorted_names):
            candidates.append(sorted_names[my_pos])
        return random.choice(candidates) if candidates else None

    def _generate_post_race(
        self, finish_pos: int, final: FinalSituation,
        all_results: list, horse_name: str,
        distance_m: int, grade: str,
    ) -> PostRaceEvent:

        # 심의 발생 여부
        inquiry = (
            final.photo_finish and
            finish_pos <= 2 and
            random.random() < 0.25
        )
        inquiry_horses = []
        inquiry_result = "result_stands"
        if inquiry:
            sorted_r = sorted(all_results, key=lambda r: r.final_score, reverse=True)
            if len(sorted_r) >= 2:
                inquiry_horses = [sorted_r[0].entry.horse_name,
                                  sorted_r[1].entry.horse_name]
            inquiry_result = random.choice(
                ["result_stands", "result_stands", "result_stands", "places_changed"]
            )

        # 레코드 여부
        new_record = (
            grade in ("g1", "g2") and
            random.random() < 0.12
        )
        record_time = ""
        if new_record:
            # 대략적인 레코드 타임 생성
            base_times = {
                1200: "1:07.", 1400: "1:19.", 1600: "1:31.",
                1800: "1:44.", 2000: "1:57.", 2200: "2:09.",
                2400: "2:21.", 2500: "2:29.", 3000: "2:59.", 3200: "3:14.",
            }
            base = base_times.get(distance_m, "2:00.")
            record_time = f"{base}{random.randint(0, 9)}"

        # 레이스 타임
        time_bases = {
            1200: 70, 1400: 81, 1600: 94, 1800: 107,
            2000: 120, 2200: 133, 2400: 144, 2500: 151,
            3000: 183, 3200: 197,
        }
        base_sec = time_bases.get(distance_m, 120)
        total_sec = base_sec + random.uniform(-1.5, 1.5)
        m, s = divmod(total_sec, 60)
        time_str = f"{int(m)}분 {s:.1f}초"

        return PostRaceEvent(
            photo_finish=final.photo_finish,
            inquiry=inquiry,
            inquiry_horses=inquiry_horses,
            inquiry_result=inquiry_result,
            new_record=new_record,
            record_time=record_time,
            time_str=time_str,
            no_incident=not inquiry and not final.photo_finish,
        )

    def _generate_pre_drama(
        self, all_results: list, horse_name: str,
        jockey_name: str, grade: str,
    ) -> list[str]:
        """레이스 전 각 말의 소개 드라마 텍스트"""
        dramas = []
        templates = [
            "{name} — {story}",
        ]
        stories = [
            "부상에서 복귀한 첫 레이스. 모두가 이 말의 건강을 걱정했습니다.",
            "데뷔 이후 단 한 번도 패배가 없습니다. 오늘도 완주가 목표.",
            "지난 대회에서 도주 사건이 있었습니다. 오늘은 다를 수 있을까요.",
            "이번이 마지막 클래식 도전입니다. 이 기회를 놓치면 두 번 다시 없습니다.",
            "이 말의 아버지도 같은 레이스를 달렸습니다. 부자 제패를 노립니다.",
            "무명 목장 출신. 아무도 기대하지 않았지만 여기까지 왔습니다.",
            "왕좌는 넘겨주지 않겠다. 이 말과 기수가 만들어온 3년의 이야기.",
            "몇 번을 도전해도 포기하지 않았습니다. 오늘이 그 답을 내는 날입니다.",
            "천천히 꽃을 피웠습니다. 전성기는 지금부터입니다.",
            "이 말의 강함은 숫자로 표현되지 않습니다. 직접 확인하십시오.",
            "3년 반을 함께 싸워온 기수와 오늘도 한 몸이 됩니다.",
            "작년의 실수를 오늘 갚겠습니다. 이 말은 포기를 모릅니다.",
            "실력으로 이 무대에 올라왔습니다. 오늘도 실력으로 증명합니다.",
            "고령에도 불구하고 눈빛이 청명합니다. 나이는 숫자일 뿐입니다.",
            "몇 번의 위기를 넘어 여기까지 왔습니다. 이 말의 이야기는 아직 끝나지 않았습니다.",
        ]

        for r in all_results[:5]:
            name = r.entry.horse_name
            story = random.choice(stories)
            dramas.append(f"{name} — {story}")

        return dramas
