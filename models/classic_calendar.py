"""
classic_calendar.py — JRA 기반 연간 레이스 캘린더

등급 체계 (실제 JRA 구조):
  G1      → 최상위 32개
  G2      → 중상위
  G3      → 중상
  OP      → 오픈특별 (리스티드 포함)
  PRE_OP  → 오픈하위 (3승클래스 等)
  MAIDEN  → 미승리전
  DEBUT   → 신마전

경마장 (競馬場):
  각 경마장마다 직선 길이·언덕·코너 특성이 다르다.
  이것이 해설에 반영된다.

1시즌 = 1월~12월 = 26주 (2주=1턴)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from models.enums import RaceGrade, SurfaceType


# ────────────────────────────────────────────
# 경마장 데이터
# ────────────────────────────────────────────

@dataclass
class Venue:
    name:           str     # 중산 경마장
    short:          str     # 중산
    straight_m:     int     # 최종 직선 길이 (m)
    has_hill:       bool    # 언덕(急坂) 여부
    hill_desc:      str     # 언덕 묘사
    corner_type:    str     # "tight" / "normal" / "wide"
    special_note:   str     # 경마장 특징 해설 한 마디


VENUES: dict[str, Venue] = {
    "nakayama": Venue(
        "나카야마 경마장", "중산",
        straight_m=310,
        has_hill=True,
        hill_desc="나카야마의 급경사！ 이 언덕이 체력을 시험합니다！",
        corner_type="tight",
        special_note="나카야마의 짧은 직선！ 선두 다툼이 치열합니다！",
    ),
    "tokyo": Venue(
        "도쿄 경마장", "도쿄",
        straight_m=525,
        has_hill=False,
        hill_desc="",
        corner_type="wide",
        special_note="도쿄의 긴 직선！ 525m！ 진짜 실력이 드러납니다！",
    ),
    "hanshin": Venue(
        "한신 경마장", "한신",
        straight_m=474,
        has_hill=True,
        hill_desc="한신의 급경사！ 이 오르막이 강한 말을 가립니다！",
        corner_type="normal",
        special_note="한신 외회り！ 직선 474m！ 급경사를 넘은 자가 왕자입니다！",
    ),
    "kyoto": Venue(
        "교토 경마장", "교토",
        straight_m=403,
        has_hill=False,
        hill_desc="",
        corner_type="normal",
        special_note="교토의 3코너 내리막！ 여기서 타이밍을 잡는 것이 핵심입니다！",
    ),
    "niigata": Venue(
        "니가타 경마장", "니가타",
        straight_m=659,   # 외회り 직선 1000m도 있음
        has_hill=False,
        hill_desc="",
        corner_type="wide",
        special_note="니가타의 긴 직선！ JRA 최장 직선！ 말의 지구력이 전부입니다！",
    ),
    "chukyo": Venue(
        "주쿄 경마장", "주쿄",
        straight_m=412,
        has_hill=True,
        hill_desc="주쿄의 언덕！ 직선에서 급경사！",
        corner_type="normal",
        special_note="주쿠의 412m 직선！ 언덕을 넘은 말이 웃습니다！",
    ),
    "hakodate": Venue(
        "하코다테 경마장", "하코다테",
        straight_m=262,
        has_hill=False,
        hill_desc="",
        corner_type="tight",
        special_note="하코다테의 짧은 직선！ 선행마가 유리합니다！",
    ),
    "sapporo": Venue(
        "삿포로 경마장", "삿포로",
        straight_m=266,
        has_hill=False,
        hill_desc="",
        corner_type="normal",
        special_note="삿포로의 평탄한 코스！ 페이스 조절이 관건입니다！",
    ),
    "fukushima": Venue(
        "후쿠시마 경마장", "후쿠시마",
        straight_m=292,
        has_hill=False,
        hill_desc="",
        corner_type="tight",
        special_note="후쿠시마의 짧은 직선！ 코너 돌파력이 승부를 가릅니다！",
    ),
    "kokura": Venue(
        "고쿠라 경마장", "고쿠라",
        straight_m=293,
        has_hill=False,
        hill_desc="",
        corner_type="tight",
        special_note="고쿠라의 빠른 코너！ 선행마가 버텨냅니다！",
    ),
}


# ────────────────────────────────────────────
# 레이스 데이터클래스
# ────────────────────────────────────────────

@dataclass
class JRARace:
    race_id:        str
    name:           str
    japanese_name:  str
    grade:          RaceGrade
    surface:        SurfaceType
    distance_m:     int
    venue_key:      str         # VENUES의 키
    field_size:     int
    week:           int         # 시즌 내 주차 (1~26)
    month:          int         # 실제 월 (1~12)
    min_age:        int  = 3
    max_age:        Optional[int] = None
    is_classic:     bool = False
    fillies_only:   bool = False   # 암말 전용
    prize_base:     int  = 100     # 기준 상금 (만엔)
    description:    str  = ""      # 레이스 소개

    @property
    def venue(self) -> Venue:
        return VENUES.get(self.venue_key, VENUES["tokyo"])

    @property
    def field_size_label(self) -> str:
        return f"{self.field_size}두"


# ────────────────────────────────────────────
# 완전 레이스 캘린더
# 1턴=2주, 1시즌=26턴(52주→1년 압축)
# week 1~26 매핑: week*2 ≒ 실제 월
# ────────────────────────────────────────────

RACE_CALENDAR: list[JRARace] = [

    # ── 1월 (week 1~2) ─────────────────────
    JRARace("kyoto_kimpai_w1", "교토 긴파이", "京都金杯",
            RaceGrade.G3, SurfaceType.TURF, 1600, "kyoto", 16,
            week=1, month=1, prize_base=60,
            description="신년 첫 G3. 마일 강자들의 개막전."),

    JRARace("nakayama_kimpai_w1", "나카야마 긴파이", "中山金杯",
            RaceGrade.G3, SurfaceType.TURF, 2000, "nakayama", 16,
            week=1, month=1, prize_base=60,
            description="신년 나카야마 중거리 G3."),

    JRARace("debut_w1", "신마전 (잔디)", "新馬戦(芝)",
            RaceGrade.MAIDEN, SurfaceType.TURF, 1600, "tokyo", 10,
            week=1, month=1, min_age=2, max_age=3,
            prize_base=10, description="데뷔전. 첫 레이스."),

    # ── 2월 (week 3~4) ─────────────────────
    JRARace("february_stakes_w3", "페브러리 스테이크스", "フェブラリーS",
            RaceGrade.G1, SurfaceType.DIRT, 1600, "tokyo", 16,
            week=3, month=2, prize_base=900,
            description="더트 마일 G1. 연초 최초의 G1."),

    JRARace("kyoto_kinen_w3", "교토 기념", "京都記念",
            RaceGrade.G2, SurfaceType.TURF, 2200, "hanshin", 18,
            week=3, month=2, prize_base=250,
            description="봄 시즌 준비 G2."),

    JRARace("kyodo_tsushin_w4", "교도통신배", "共同通信杯",
            RaceGrade.G3, SurfaceType.TURF, 1800, "tokyo", 16,
            week=4, month=2, min_age=3, max_age=3, prize_base=60,
            description="3세 클래식 트라이얼."),

    JRARace("preop_w3", "4세상 오픈", "4歳上オープン",
            RaceGrade.OPEN, SurfaceType.TURF, 2000, "kyoto", 14,
            week=3, month=2, prize_base=30,
            description="시즌 초반 오픈전."),

    # ── 3월 (week 5~6) ─────────────────────
    JRARace("takamatsu_miya_w5", "다카마쓰노미야 기념", "高松宮記念",
            RaceGrade.G1, SurfaceType.TURF, 1200, "chukyo", 18,
            week=5, month=3, prize_base=900,
            description="봄 스프린트 G1. 1200m의 전광석화."),

    JRARace("hanshin_daishoten_w5", "한신 대상전", "阪神大賞典",
            RaceGrade.G2, SurfaceType.TURF, 3000, "hanshin", 16,
            week=5, month=3, prize_base=250,
            description="천황상봄 트라이얼. 장거리 G2."),

    JRARace("yayoi_sho_w5", "야요이상", "弥生賞",
            RaceGrade.G2, SurfaceType.TURF, 2000, "nakayama", 16,
            week=5, month=3, min_age=3, max_age=3, prize_base=200,
            description="사츠키상 트라이얼. 3세 핵심 레이스."),

    JRARace("spring_stakes_w6", "스프링 스테이크스", "スプリングS",
            RaceGrade.G2, SurfaceType.TURF, 1800, "nakayama", 16,
            week=6, month=3, min_age=3, max_age=3, prize_base=150,
            description="사츠키상 트라이얼."),

    JRARace("tulip_sho_w6", "튤립상", "チューリップ賞",
            RaceGrade.G3, SurfaceType.TURF, 1600, "hanshin", 16,
            week=6, month=3, min_age=3, max_age=3,
            fillies_only=True, prize_base=60,
            description="오카상 트라이얼. 3세 암말."),

    JRARace("preop_dirt_w6", "더트 오픈", "ダートオープン",
            RaceGrade.OPEN, SurfaceType.DIRT, 1800, "hanshin", 14,
            week=6, month=3, prize_base=30),

    # ── 4월 (week 7~8) ─────────────────────
    JRARace("satsuki_sho_w7", "사츠키상", "皐月賞",
            RaceGrade.G1, SurfaceType.TURF, 2000, "nakayama", 18,
            week=7, month=4, min_age=3, max_age=3,
            is_classic=True, prize_base=1200,
            description="3세 클래식 첫 관문. 스피ードの왕자."),

    JRARace("oka_sho_w7", "오카상", "桜花賞",
            RaceGrade.G1, SurfaceType.TURF, 1600, "hanshin", 18,
            week=7, month=4, min_age=3, max_age=3,
            is_classic=True, fillies_only=True, prize_base=1000,
            description="3세 암말 클래식 첫 관문."),

    JRARace("tenno_sho_spring_w8", "천황상 (봄)", "天皇賞(春)",
            RaceGrade.G1, SurfaceType.TURF, 3200, "kyoto", 18,
            week=8, month=4, min_age=4, prize_base=1200,
            description="3200m 장거리의 왕. 스태미나의 총결산."),

    JRARace("fuji_stakes_w8", "후지 스테이크스", "フジS",
            RaceGrade.OPEN, SurfaceType.TURF, 1600, "tokyo", 14,
            week=8, month=4, prize_base=30),

    # ── 5월 (week 9~10) ────────────────────
    JRARace("nihon_derby_w9", "일본 더비", "日本ダービー",
            RaceGrade.G1, SurfaceType.TURF, 2400, "tokyo", 18,
            week=9, month=5, min_age=3, max_age=3,
            is_classic=True, prize_base=2000,
            description="평생 단 한 번. 더비. 이 레이스를 이긴 자만이 역사에 이름을 남긴다."),

    JRARace("nhk_mile_w9", "NHK 마일컵", "NHKマイルC",
            RaceGrade.G1, SurfaceType.TURF, 1600, "tokyo", 18,
            week=9, month=5, min_age=3, max_age=3, prize_base=900,
            description="마일 클래식. 더비와 같은 날 주목."),

    JRARace("victoria_mile_w10", "빅토리아 마일", "ヴィクトリアMile",
            RaceGrade.G1, SurfaceType.TURF, 1600, "tokyo", 18,
            week=10, month=5, min_age=4,
            fillies_only=True, prize_base=900,
            description="암말 마일 G1."),

    JRARace("preop_3yo_w10", "3세 오픈전", "3歳オープン",
            RaceGrade.PRE_OP, SurfaceType.TURF, 1800, "hanshin", 14,
            week=10, month=5, min_age=3, max_age=3, prize_base=20),

    # ── 6월 (week 11~12) ───────────────────
    JRARace("yasuda_kinen_w11", "야스다 기념", "安田記念",
            RaceGrade.G1, SurfaceType.TURF, 1600, "tokyo", 18,
            week=11, month=6, prize_base=1200,
            description="도쿄 마일 G1. 국내외 마일 최강을 가린다."),

    JRARace("takarazuka_kinen_w12", "다카라즈카 기념", "宝塚記念",
            RaceGrade.G1, SurfaceType.TURF, 2200, "hanshin", 18,
            week=12, month=6, prize_base=1200,
            description="상반기 그랑프리. 한신 2200m."),

    JRARace("open_summer_w11", "여름 오픈", "夏オープン",
            RaceGrade.OPEN, SurfaceType.TURF, 2000, "hanshin", 14,
            week=11, month=6, prize_base=30),

    # ── 7~8월 (week 13~16) ─────────────────
    JRARace("debut_summer_w13", "신마전 (여름)", "新馬戦(夏)",
            RaceGrade.MAIDEN, SurfaceType.TURF, 1800, "hakodate", 10,
            week=13, month=7, min_age=2, max_age=2, prize_base=10,
            description="2세마 데뷔전. 미래의 클래식 주인공이 여기서 시작한다."),

    JRARace("hakodate_sprint_w13", "하코다테 스프린트", "函館スプリントS",
            RaceGrade.G3, SurfaceType.TURF, 1200, "hakodate", 16,
            week=13, month=7, prize_base=60,
            description="여름 스프린트. 하코다테의 짧은 직선."),

    JRARace("sapporo_2yo_w15", "삿포로 2세 스테이크스", "札幌2歳S",
            RaceGrade.G3, SurfaceType.TURF, 1800, "sapporo", 14,
            week=15, month=8, min_age=2, max_age=2, prize_base=60,
            description="2세 중거리 G3. 미래 클래식 후보."),

    JRARace("niigata_2yo_w16", "니가타 2세 스테이크스", "新潟2歳S",
            RaceGrade.G3, SurfaceType.TURF, 1600, "niigata", 16,
            week=16, month=8, min_age=2, max_age=2, prize_base=60,
            description="2세 마일 G3."),

    JRARace("preop_2yo_w14", "2세 오픈전", "2歳オープン",
            RaceGrade.PRE_OP, SurfaceType.TURF, 1600, "sapporo", 12,
            week=14, month=7, min_age=2, max_age=2, prize_base=15),

    # ── 9월 (week 17~18) ───────────────────
    JRARace("sprinters_stakes_w17", "스프린터스 스테이크스", "スプリンターズS",
            RaceGrade.G1, SurfaceType.TURF, 1200, "nakayama", 18,
            week=17, month=9, prize_base=1200,
            description="가을 스프린트 G1. 나카야마 1200m. 전광석화의 6펄롱."),

    JRARace("saint_lite_w17", "세인트라이트 기념", "セントライト記念",
            RaceGrade.G2, SurfaceType.TURF, 2200, "nakayama", 18,
            week=17, month=9, min_age=3, max_age=3, prize_base=180,
            description="국화상 트라이얼."),

    JRARace("kobe_shinbun_w18", "고베 신문배", "神戸新聞杯",
            RaceGrade.G2, SurfaceType.TURF, 2200, "hanshin", 18,
            week=18, month=9, min_age=3, max_age=3, prize_base=180,
            description="국화상 트라이얼. 더비 조교사 포함 출전."),

    JRARace("preop_w17", "오픈 특별 (가을)", "秋オープン特別",
            RaceGrade.OPEN, SurfaceType.TURF, 1800, "nakayama", 14,
            week=17, month=9, prize_base=30),

    # ── 10월 (week 19~20) ──────────────────
    JRARace("kikka_sho_w19", "국화상", "菊花賞",
            RaceGrade.G1, SurfaceType.TURF, 3000, "kyoto", 18,
            week=19, month=10, min_age=3, max_age=3,
            is_classic=True, prize_base=1200,
            description="가을 클래식. 3관의 마지막. 스태미나의 왕자를 가린다."),

    JRARace("shuka_sho_w19", "가을 화상", "秋華賞",
            RaceGrade.G1, SurfaceType.TURF, 2000, "kyoto", 18,
            week=19, month=10, min_age=3, max_age=3,
            is_classic=True, fillies_only=True, prize_base=1000,
            description="3세 암말 3관 마지막."),

    JRARace("tenno_sho_autumn_w20", "천황상 (가을)", "天皇賞(秋)",
            RaceGrade.G1, SurfaceType.TURF, 2000, "tokyo", 18,
            week=20, month=10, min_age=3, prize_base=1200,
            description="도쿄 2000m. 가을 최강 결정전."),

    JRARace("preop_autumn_w20", "가을 오픈 더트", "秋ダートオープン",
            RaceGrade.PRE_OP, SurfaceType.DIRT, 1800, "tokyo", 14,
            week=20, month=10, prize_base=20),

    # ── 11월 (week 21~22) ──────────────────
    JRARace("elizabeth_jooh_w21", "엘리자베스 여왕배", "エリザベス女王杯",
            RaceGrade.G1, SurfaceType.TURF, 2200, "hanshin", 18,
            week=21, month=11, min_age=3,
            fillies_only=True, prize_base=1200,
            description="가을 암말 최강 결정전."),

    JRARace("mile_cs_w21", "마일 챔피언십", "マイルCS",
            RaceGrade.G1, SurfaceType.TURF, 1600, "kyoto", 18,
            week=21, month=11, prize_base=1200,
            description="가을 마일 G1. 국내 최강 마일러를 가린다."),

    JRARace("japan_cup_w22", "저팬컵", "ジャパンカップ",
            RaceGrade.G1, SurfaceType.TURF, 2400, "tokyo", 18,
            week=22, month=11, prize_base=2000,
            description="국제 G1. 세계 최강과 국내 최강의 격돌."),

    JRARace("champions_cup_w22", "챔피언스컵", "チャンピオンズC",
            RaceGrade.G1, SurfaceType.DIRT, 1800, "chukyo", 16,
            week=22, month=11, prize_base=1200,
            description="더트 최강 결정전. 가을의 챔피언을 가린다."),

    # ── 12월 (week 23~26) ──────────────────
    JRARace("hanshin_jf_w23", "한신 주베나일 필리스", "阪神JF",
            RaceGrade.G1, SurfaceType.TURF, 1600, "hanshin", 18,
            week=23, month=12, min_age=2, max_age=2,
            fillies_only=True, prize_base=900,
            description="2세 암말 G1. 미래의 오카상 후보들의 대결."),

    JRARace("asahi_hai_w24", "아사히배 퓨처리티", "朝日杯FS",
            RaceGrade.G1, SurfaceType.TURF, 1600, "hanshin", 18,
            week=24, month=12, min_age=2, max_age=2, prize_base=900,
            description="2세 마일 G1. 내년도 클래식 주인공이 여기서 탄생한다."),

    JRARace("arima_kinen_w26", "유마 기념", "有馬記念",
            RaceGrade.G1, SurfaceType.TURF, 2500, "nakayama", 16,
            week=26, month=12, prize_base=2000,
            description="연말 그랑프리. 팬 투표로 출전마를 결정. 나카야마 2500m."),

    JRARace("preop_year_end_w25", "연말 오픈전", "年末オープン",
            RaceGrade.OPEN, SurfaceType.TURF, 2000, "nakayama", 14,
            week=25, month=12, prize_base=30),
]

# ────────────────────────────────────────────
# 세인트라이트 기념 오타 수정 (위에서 := 문법 사용한 부분)
# ────────────────────────────────────────────
# 위에서 실수로 RadeGrade := 로 써버렸으므로 재정의



# ────────────────────────────────────────────
# 조회 함수
# ────────────────────────────────────────────

def get_races_for_week(week: int, horse_age: int,
                        entered_ids: list[str]) -> list[JRARace]:
    """
    이번 주에 출전 가능한 레이스 목록.
    - 나이 조건 체크
    - 이미 출전한 레이스 제외
    - 암말 전용 제외 (플레이어 말이 암말이 아닌 경우)
    """
    return [
        r for r in RACE_CALENDAR
        if r.week == week
        and r.min_age <= horse_age
        and (r.max_age is None or horse_age <= r.max_age)
        and r.race_id not in entered_ids
        and not r.fillies_only   # 암말 전용 일단 제외 (추후 성별 구현)
    ]


def get_classic_races() -> list[JRARace]:
    return [r for r in RACE_CALENDAR if r.is_classic]


def get_races_by_grade(grade: RaceGrade) -> list[JRARace]:
    return [r for r in RACE_CALENDAR if r.grade == grade]


# ────────────────────────────────────────────
# 마일스톤 시스템
# ────────────────────────────────────────────

@dataclass
class Milestone:
    milestone_id:    str
    name:            str
    description:     str
    condition:       str
    reward:          dict
    achieved:        bool = False
    achieved_week:   int  = 0


class MilestoneTracker:

    def __init__(self):
        self._milestones: dict[str, Milestone] = {
            "first_win": Milestone(
                "first_win", "첫 승리", "첫 번째 우승을 차지했습니다.",
                "win_count >= 1",
                {"budget": 100, "fame": 10},
            ),
            "g3_win": Milestone(
                "g3_win", "중상 제패", "G3 이상 레이스에서 우승했습니다.",
                "g3_win",
                {"budget": 300, "fame": 20},
            ),
            "g1_win": Milestone(
                "g1_win", "G1 제패", "G1 레이스를 제패했습니다！",
                "g1_win",
                {"budget": 1000, "fame": 50, "unlock": "breeding"},
            ),
            "triple_crown": Milestone(
                "triple_crown", "3관왕", "클래식 3관을 달성했습니다！！！",
                "classic_3wins",
                {"budget": 5000, "fame": 200, "unlock": "overseas"},
            ),
        }

    def check_and_achieve(
        self, milestone_id: str, week: int
    ) -> Optional[Milestone]:
        m = self._milestones.get(milestone_id)
        if m and not m.achieved:
            m.achieved      = True
            m.achieved_week = week
            return m
        return None

    def current_stage(self) -> int:
        achieved = sum(1 for m in self._milestones.values() if m.achieved)
        return achieved

    def stage_summary(self) -> str:
        stage = self.current_stage()
        labels = {
            0: "첫 승을 향해",
            1: "중상 제패를 향해",
            2: "G1 제패를 향해",
            3: "3관왕을 향해",
            4: "전설로",
        }
        return labels.get(stage, "전설")

    def unlocked_features(self) -> list[str]:
        unlocked = []
        for m in self._milestones.values():
            if m.achieved and m.reward.get("unlock"):
                unlocked.append(m.reward["unlock"])
        return unlocked
