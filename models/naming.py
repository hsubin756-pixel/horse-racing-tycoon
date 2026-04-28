"""
naming.py — 일본 경마 명명 시스템

실제 JRA 명명 규칙:
  - 말 이름 = 관명(冠名) + 고유명  또는  독립 명칭
  - 관명: 마주가 정하는 접두어 (예: サクラ系 → サクラバクシンオー)
  - 목장(牧場): 생산지, 등급에 따라 출신마 능력에 영향

이 모듈에서 생성하는 것:
  - 가상의 목장 (ファーム) 데이터
  - 가상 마주의 관명(冠名)
  - 혈통에 따른 말 이름 생성 규칙
  - 가상 기수/조교사/관리사 이름 생성
"""

from __future__ import annotations
import random


# ────────────────────────────────────────────
# 목장 (牧場) 데이터
# 등급 S → 생산마 잠재력 높음, C → 낮음
# ────────────────────────────────────────────

FARMS = [
    # (목장명, 영문, 등급, 잠재력_범위, 설명)
    ("노던ファーム",      "Northern Farm",   "S", (0.80, 0.96),
     "홋카이도 최대 규모. 수많은 G1 마를 배출한 최상위 목장."),
    ("샤다이ファーム",    "Shadai Farm",     "S", (0.78, 0.94),
     "깊은 혈통과 엄격한 육성으로 유명. 클래식 단골 생산지."),
    ("오이와케ファーム",  "Oiwake Farm",     "A", (0.70, 0.88),
     "중거리~장거리 말 육성의 명가."),
    ("히다카ファーム",    "Hidaka Farm",     "A", (0.68, 0.86),
     "히다카 지방의 전통 목장. 실속 있는 경주마를 꾸준히 생산."),
    ("비게이ファーム",    "Bigay Farm",      "B", (0.60, 0.80),
     "신흥 목장. 더트 특화 말 육성에 주력."),
    ("아오바ファーム",    "Aoba Farm",       "B", (0.58, 0.78),
     "가성비 좋은 말을 꾸준히 배출. 지방→중앙 이적마 다수."),
    ("히노데ファーム",    "Hinode Farm",     "C", (0.50, 0.72),
     "소규모 가족 경영 목장. 가끔 깜짝 명마가 나온다."),
    ("사쿠라ファーム",    "Sakura Farm",     "C", (0.48, 0.70),
     "역사 있는 목장이지만 최근 실적 저조. 재건 중."),
]

FARM_GRADE_WEIGHT = {
    "S": 15,  # 낮은 확률로 등장 (귀함)
    "A": 30,
    "B": 35,
    "C": 20,
}


def get_random_farm() -> dict:
    grades  = list(FARM_GRADE_WEIGHT.keys())
    weights = list(FARM_GRADE_WEIGHT.values())
    grade   = random.choices(grades, weights=weights, k=1)[0]
    pool    = [f for f in FARMS if f[2] == grade]
    farm    = random.choice(pool)
    return {
        "name":       farm[0],
        "name_en":    farm[1],
        "grade":      farm[2],
        "ceil_range": farm[3],
        "description": farm[4],
    }


# ────────────────────────────────────────────
# 관명 (冠名) — 마주 접두어
# ────────────────────────────────────────────

KANMEI = [
    # (관명, 한국어 발음, 계통 이미지)
    ("サクラ",   "사쿠라",   "벚꽃"),
    ("テイエム", "테이에무", "강인함"),
    ("シンボリ", "심볼리",   "왕가"),
    ("ゴールド", "골드",     "황금"),
    ("シルバー", "실버",     "은빛"),
    ("アズール", "아주르",   "파란 하늘"),
    ("フレア",   "플레어",   "섬광"),
    ("ブルー",   "블루",     "바다"),
    ("ファイア", "파이어",   "불꽃"),
    ("スター",   "스타",     "별"),
    ("ムーン",   "문",       "달"),
    ("サンダー", "선더",     "천둥"),
    ("ウィンド", "윈드",     "바람"),
    ("ストーム", "스톰",     "폭풍"),
    ("クリスタル","크리스탈","수정"),
    ("ダイヤ",   "다이아",   "다이아몬드"),
    ("エメラルド","에메랄드","에메랄드"),
    ("ホワイト", "화이트",   "순백"),
    ("ブラック", "블랙",     "흑마"),
    ("スカーレット","스칼렛","주홍"),
    ("",         "",         "관명 없음"),  # 관명 없는 말
    ("",         "",         "관명 없음"),
    ("",         "",         "관명 없음"),
]


# ────────────────────────────────────────────
# 말 이름 고유 파트
# ────────────────────────────────────────────

# 부마 계통별 자마 이름 패턴
BLOODLINE_NAME_PARTS = {
    "speed":     ["フラッシュ","アロー","レイ","ブラスト","ジェット",
                  "ラッシュ","スパーク","フラム","ライトニング"],
    "stamina":   ["キング","エンペラー","ロード","ドミナント","コマンダー",
                  "マスター","ルーラー","チャンピオン","ウォリアー"],
    "classic":   ["ドリーム","スター","グローリー","レジェンド","ミラクル",
                  "ファンタジー","ロマン","エトワール","ルミエール"],
    "dirt":      ["ダート","サンド","アース","グラウンド","ブロンズ",
                  "アイアン","スチール","ロック","マウンテン"],
    "turf":      ["グリーン","ガーデン","フィールド","メドウ","フォレスト",
                  "ネイチャー","ブルーム","ブロッサム","ハーモニー"],
}


def generate_horse_name(
    sire_name: str,
    kanmei: str = "",
    distance_aptitude: str = "intermediate",
    surface_aptitude: str  = "turf",
) -> str:
    """
    혈통과 관명을 반영한 말 이름 생성.

    실제 경마처럼:
      관명 + 혈통 이미지 파트 + 고유 파트 조합
    """
    # 거리·마장 적성에 따라 이름 계열 선택
    if distance_aptitude in ("sprint", "mile"):
        pool = BLOODLINE_NAME_PARTS["speed"]
    elif distance_aptitude in ("long",):
        pool = BLOODLINE_NAME_PARTS["stamina"]
    else:
        pool = BLOODLINE_NAME_PARTS["classic"]

    if surface_aptitude == "dirt":
        pool = pool + BLOODLINE_NAME_PARTS["dirt"]
    else:
        pool = pool + BLOODLINE_NAME_PARTS["turf"]

    unique_part = random.choice(pool)

    # 부마 이름에서 일부 계승
    sire_short = sire_name.split()[0][:4] if sire_name else ""

    if kanmei:
        return f"{kanmei}{unique_part}"
    elif sire_short and random.random() < 0.3:
        # 부마 이름 일부를 이어받는 경우 (예: Deep → ディープXXX)
        return f"ディープ{unique_part}" if "Deep" in sire_name else unique_part
    else:
        return unique_part


# ────────────────────────────────────────────
# 가상 기수 이름
# ────────────────────────────────────────────

JOCKEY_SURNAMES = [
    "야마카와", "키타가와", "나카가와", "후카가와", "히가시가와",
    "니시무라", "히가시무라", "키타무라", "미나미무라", "나카무라",
    "사토", "스즈키", "타나카", "이토", "와타나베",
    "야마모토", "나카야마", "코바야시", "사이토", "마츠모토",
    "이노우에", "카토", "요시다", "야마다", "사사키",
    "하야시", "키무라", "시미즈", "아베", "이케다",
    "오가와", "후지타", "오카모토", "마츠다", "나카지마",
    "후쿠다", "하마다", "카와카미", "타케다", "이시이",
]

JOCKEY_GIVEN = [
    "류세이", "소우타", "히로키", "켄타", "유우토",
    "하야토", "쇼", "렌", "카이", "소라",
    "타이가", "하루", "나오", "유키", "리키",
    "신", "쥰", "코우", "레이", "사토시",
    "아키라", "마코토", "토모야", "나오키", "카즈야",
]

TRAINER_GIVEN = [
    "히로시", "테츠오", "카즈히로", "마사루", "요시유키",
    "타케시", "켄지", "마나부", "하지메", "후미야",
    "코이치", "코지", "야스히로", "노부히코", "마사키",
]

GROOM_NAMES = [
    "타카하시 아야", "오오타 미즈키", "하마다 노부", "우메다 린",
    "아사노 켄타", "이시카와 미오", "후지모토 사야",
    "나카니시 하루", "마츠이 료", "키무라 아오이",
    "야마자키 미나", "오카다 카이토", "스즈키 히나",
    "와타나베 유우", "이토 소라", "사이토 렌",
]


def generate_jockey_name() -> tuple[str, str]:
    """(이름, 한자식 표기) 반환"""
    surname = random.choice(JOCKEY_SURNAMES)
    given   = random.choice(JOCKEY_GIVEN)
    return f"{surname} {given}", f"{surname[0]}・{given}"


def generate_trainer_name() -> tuple[str, str]:
    surname = random.choice(JOCKEY_SURNAMES)
    given   = random.choice(TRAINER_GIVEN)
    return f"{surname} {given}", f"{surname} {given}"


def generate_groom_name() -> str:
    return random.choice(GROOM_NAMES)


def get_random_kanmei() -> str:
    """관명 반환 (일부는 관명 없음)"""
    k = random.choice(KANMEI)
    return k[0]
