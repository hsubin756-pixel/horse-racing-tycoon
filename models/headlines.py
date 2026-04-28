"""
headlines.py — 레이스 후 신문 헤드라인 시스템

G1 우승, 삼관 달성, 충격적 패배 등 큰 사건마다
가상 스포츠 신문이 헤드라인을 보도한다.
"""

from __future__ import annotations
import random
from dataclasses import dataclass


# ────────────────────────────────────────────
# 가상 스포츠 신문 풀
# ────────────────────────────────────────────

NEWSPAPERS = [
    "스포츠 일본",
    "경마 헤럴드",
    "마사 신보",
    "조간 매일",
    "스포니치",
    "도쿄 경마타임즈",
]


# ────────────────────────────────────────────
# 헤드라인 생성기
# ────────────────────────────────────────────

@dataclass
class Headline:
    paper:    str
    headline: str
    subline:  str
    body:     str   # 짧은 기사 본문


def make_g1_win_headline(
    horse_name: str, jockey_name: str, race_name: str,
    venue: str, distance_m: int, time_str: str = "",
    margin: float = 0.0, popularity: int = 1,
    is_record: bool = False, age: int = 4,
) -> Headline:
    """G1 우승 시 헤드라인 생성"""
    paper = random.choice(NEWSPAPERS)

    # 압도적 우승
    if margin >= 2.0:
        headlines = [
            f"{horse_name}, {race_name} 압승！ {margin:.1f}마신 차 압도",
            f"차원이 다른다！ {horse_name}이(가) {race_name}을(를) 제패",
            f"{horse_name} 무인의 경지！ {race_name} G1 정상",
        ]
        subs = [
            f"{venue} {distance_m}m. {jockey_name} 기수 완벽한 승부.",
            f"이 강함이 진짜다. 다음 G1도 주목된다.",
        ]
    # 박빙 우승
    elif margin <= 0.3:
        headlines = [
            f"극적！ {horse_name} 사진판정 끝에 G1 정상",
            f"{horse_name}, 마지막 순간에 잡았다！ {race_name}",
            f"피말리는 접전 끝 {horse_name} 우승",
        ]
        subs = [
            f"마신 차 {margin:.2f}. 사진판정에서 결정.",
            f"{jockey_name} 기수 회심의 채찍. 종이 한장 차이.",
        ]
    # 업셋 우승
    elif popularity >= 8:
        headlines = [
            f"대이변！ {popularity}번인기 {horse_name}이(가) G1 정상",
            f"누구도 예상 못 했다. {horse_name} {race_name} 제패",
            f"{horse_name} 기적의 우승！ {popularity}번인기의 반란",
        ]
        subs = [
            f"마구가 술렁였다. {jockey_name} 기수도 믿지 못하는 표정.",
            f"이변의 주인공. 마장가 다음 행보를 주목한다.",
        ]
    # 일반 우승
    else:
        headlines = [
            f"{horse_name}, {race_name} 제패！ 정상에 오르다",
            f"{horse_name} G1 우승！ {jockey_name} 기수와 함께",
            f"{race_name} 새 왕자 등극: {horse_name}",
        ]
        subs = [
            f"{venue} {distance_m}m. {jockey_name} 기수의 완벽한 기승.",
            f"기대에 부응한 우승. 다음 무대가 기다린다.",
        ]

    headline = random.choice(headlines)
    subline  = random.choice(subs)

    # 기사 본문
    body_parts = []
    if is_record:
        body_parts.append(f"또한 이 레이스에서 코스 레코드 {time_str}을(를) 경신했다.")
    if age >= 5:
        body_parts.append(f"{age}세의 노마가 여전히 정상의 자리에 있다.")
    elif age == 3:
        body_parts.append(f"3세의 신성. 앞으로의 행보가 주목된다.")
    body_parts.append(f"{jockey_name} 기수는 \"이 말과의 호흡이 좋았다\"고 소감을 밝혔다.")

    body = " ".join(body_parts)

    return Headline(paper=paper, headline=headline, subline=subline, body=body)


def make_triple_crown_headline(
    horse_name: str, jockey_name: str, age: int,
) -> Headline:
    """삼관 달성 헤드라인"""
    paper = random.choice(NEWSPAPERS)

    headlines = [
        f"역사를 만들었다！ {horse_name} 클래식 삼관 달성！！！",
        f"{horse_name} 삼관왕！ 사츠키·더비·국화 모두 제패",
        f"전설의 시작. {horse_name}이(가) 삼관의 길을 완주했다",
    ]

    return Headline(
        paper=paper,
        headline=random.choice(headlines),
        subline=f"{jockey_name} 기수와 함께. 한 시대를 상징하는 명마 탄생.",
        body=(
            f"3세 클래식 삼관 — 사츠키상, 일본 더비, 국화상. "
            f"이 세 레이스를 모두 제패한 말은 역사 속 손으로 꼽을 만하다. "
            f"{horse_name}의 이름은 영원히 남을 것이다."
        ),
    )


def make_retirement_headline(
    horse_name: str, jockey_name: str, age: int,
    g1_wins: int, total_wins: int, total_races: int,
    triple_crown: bool, last_win: str = "",
) -> Headline:
    """은퇴 헤드라인"""
    paper = random.choice(NEWSPAPERS)

    if g1_wins >= 5:
        headlines = [
            f"전설의 은퇴: {horse_name}, 7년의 여정에 마침표",
            f"안녕히 가십시오, {horse_name}！ {g1_wins}개 G1의 영광",
            f"{horse_name} 은퇴 — 한 시대가 막을 내린다",
        ]
    elif g1_wins >= 1:
        headlines = [
            f"{horse_name}, 영광의 은퇴. G1 {g1_wins}승의 위업",
            f"고마웠다 {horse_name}！ {age}세에 현역 종료",
        ]
    else:
        headlines = [
            f"{horse_name} 은퇴. {total_races}전 {total_wins}승의 발자취",
            f"{horse_name}, {age}세에 현역 종료",
        ]

    body_parts = [
        f"{age}세 시즌을 마지막으로 {horse_name}이(가) 은퇴를 선언했다.",
        f"통산 {total_races}전 {total_wins}승, G1 {g1_wins}승의 성적을 남겼다.",
    ]
    if triple_crown:
        body_parts.append("삼관왕 달성이라는 위업도 가졌다.")
    if last_win:
        body_parts.append(f"마지막 우승은 {last_win}이었다.")
    body_parts.append(f"앞으로 종마로서 다음 세대를 길러낸다.")

    return Headline(
        paper=paper,
        headline=random.choice(headlines),
        subline=f"{jockey_name} 기수와의 파트너십도 막을 내린다.",
        body=" ".join(body_parts),
    )


def make_loss_headline(
    horse_name: str, finish_pos: int, race_name: str,
    favorite_pop: int = 1,
) -> Headline:
    """패배 헤드라인 (기대받던 1번인기가 졌을 때)"""
    paper = random.choice(NEWSPAPERS)

    if favorite_pop == 1 and finish_pos > 5:
        headlines = [
            f"충격의 대패. {horse_name} {race_name}에서 {finish_pos}착",
            f"1번인기 {horse_name}, 굴욕의 {finish_pos}착",
            f"{horse_name} 기대를 저버리다. {race_name}에서 침몰",
        ]
        sub = "원인 분석이 필요하다. 다음 출전이 시험대가 될 것."
    elif finish_pos > 10:
        headlines = [
            f"{horse_name}, {race_name}에서 {finish_pos}착의 부진",
            f"{horse_name} 무거운 한 패. {finish_pos}착 종료",
        ]
        sub = "회복 후 재출발이 기대된다."
    else:
        headlines = [f"{horse_name}, {race_name} {finish_pos}착"]
        sub = "다음 무대를 기약한다."

    return Headline(
        paper=paper,
        headline=random.choice(headlines),
        subline=sub,
        body="",
    )


# ────────────────────────────────────────────
# 헤드라인 표시용 포맷팅
# ────────────────────────────────────────────

def format_headline(h: Headline) -> str:
    """ASCII 신문 스타일로 헤드라인 출력"""
    width = 56
    border = "═" * width

    lines = [
        border,
        f"  📰 《{h.paper}》",
        border,
        "",
    ]

    # 헤드라인 (대문자 강조 효과를 위해 ▮ 사용)
    lines.append(f"  ▮▮▮  {h.headline}")
    lines.append("")
    lines.append(f"        ── {h.subline}")
    lines.append("")

    if h.body:
        # 본문은 줄바꿈
        body_lines = []
        words = h.body.split(" ")
        current = "  "
        for w in words:
            if len(current) + len(w) > width - 4:
                body_lines.append(current)
                current = "  " + w + " "
            else:
                current += w + " "
        if current.strip():
            body_lines.append(current)
        lines.extend(body_lines)

    lines.append("")
    lines.append(border)

    return "\n".join(lines)
