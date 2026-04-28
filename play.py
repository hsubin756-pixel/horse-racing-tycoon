"""
play.py — 경마 타이쿤 터미널 게임

실행: python play.py
"""

import sys
import os
import random
import time
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models.enums import TrainingType, Temperament, RaceGrade, SurfaceType
from models.horse import Horse, Pedigree, Conformation
from models.staff import Trainer, Groom, Jockey, JockeyType
from models.owner import Owner
from models.race import Race, RaceEntry, RaceSimulator
from models.turn_manager import TurnManager, PlayerAction
from models.popularity import PopularityManager
from models.classic_calendar import MilestoneTracker, RACE_CALENDAR
from models.ai_advisor import AIAdvisor
from models.database import init_db, save_race_result, save_training_log
from models.commentary import RaceCommentator
from models.ai_commentary import RaceCommentary
from models.rivals import RivalSystem
from models.events import EventEngine
from models.race_card import RaceCardGenerator
from models.auction import AuctionSystem
from models.save_load import save_game, load_game, restore_game, get_slot_info
from models.life_stage import (
    get_age_params, get_age_event, roll_injury,
    get_stallion_value, STALLION_SPEECHES,
)
from models.headlines import (
    make_g1_win_headline, make_triple_crown_headline,
    make_retirement_headline, format_headline,
)
from models.naming import get_random_kanmei, get_random_farm
from models.virtual_world import VirtualWorld


# ────────────────────────────────────────────
# 화면 출력 헬퍼
# ────────────────────────────────────────────

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def line(char="─", width=54):
    print(char * width)

def title(text):
    line("═")
    print(f"  {text}")
    line("═")

def section(text):
    line()
    print(f"  {text}")
    line()

def pause(msg="  [Enter] 계속..."):
    input(msg)

def color(text, code):
    """ANSI 컬러 (Windows 터미널 지원)"""
    return f"\033[{code}m{text}\033[0m"

def red(t):    return color(t, "91")
def green(t):  return color(t, "92")
def yellow(t): return color(t, "93")
def cyan(t):   return color(t, "96")
def bold(t):   return color(t, "1")


# ────────────────────────────────────────────
# 스태프 후보 풀 생성
# ────────────────────────────────────────────

TRAINER_POOL = [
    # (이름, 평판, 주급, 잔디특기, 거리특기, 한줄소개)
    ("야마모토 켄지",  0.80, 100, "turf",  "intermediate", "중거리 잔디 전문가. 다수의 클래식 마를 배출한 명조교사."),
    ("사토 히로시",   0.70,  80, "turf",  "mile",         "마일 거리에 정평. 스피드 개발에 강점."),
    ("나카무라 료",   0.65,  70, "dirt",  "sprint",        "더트 단거리 특화. 빠른 성장을 이끌어낸다."),
    ("타나카 마코토", 0.58,  55, None,    "long",          "장거리 전문. 스태미너 마 육성의 장인."),
    ("이토 신지",    0.50,  45, None,    None,            "신인 조교사. 이력은 짧지만 열정만큼은 최고."),
    ("하야시 켄타",  0.75,  90, "turf",  "sprint",        "단거리 스프린터 전문. 2세 조기 교육에 강점."),
]

GROOM_POOL = [
    # (이름, 평판, 주급, 기성궁합 목록, 한줄소개)
    ("타나카 유키",   0.75, 55, ["hot", "nervous"], "예민한 말 전문. 오르페브르 같은 말도 잘 달랜다."),
    ("스즈키 아이",   0.68, 45, ["calm", "lazy"],   "온순한 말과 잘 맞음. 규칙적인 케어로 컨디션 유지."),
    ("와타나베 켄",   0.60, 38, ["brave", "hot"],   "담력 있는 말을 좋아함. 레이스 전날 케어가 탁월."),
    ("오카다 미나",   0.55, 32, ["nervous"],        "겁 많은 말 전담. 부상 조기 발견 능력이 뛰어나다."),
    ("후지타 다이키", 0.45, 28, ["calm"],           "경험은 적지만 말과의 유대감 형성 속도가 빠름."),
    ("마츠모토 사야", 0.72, 50, ["hot", "brave"],   "다혈질 말 조련 경력 10년. 돌발 행동 억제 최고."),
]

JOCKEY_POOL = [
    # (이름, 평판, 주급, 타입, 각질, 한줄소개)
    ("이케조에 타케시",  0.80, 80, JockeyType.CONTROLLER, "back",  "제어형의 달인. HOT 기성 말의 천적. 오르페브르를 연상시키는 기승."),
    ("타케우치 유타",   0.72, 65, JockeyType.PUSHER,     "back",  "강완형 스퍼트. 최종 직선에서 말의 근성을 끌어낸다."),
    ("마츠다 노부오",   0.68, 58, JockeyType.TACTICIAN,  "mid",   "전술형의 교과서. 하이 페이스에서 스태미너를 절약."),
    ("고바야시 류",    0.60, 50, JockeyType.CONTROLLER, "mid",   "제어 능력은 평균 이상. 아직 경험이 쌓이는 중."),
    ("아오키 하루카",  0.55, 42, JockeyType.PUSHER,     "front", "선행 강완형. 단거리 레이스에서 특히 강함."),
    ("니시다 케이",    0.50, 38, JockeyType.TACTICIAN,  "back",  "추입 전술형 신인. 승률은 낮지만 잠재력이 있다."),
    ("모리타 슌",     0.75, 72, JockeyType.PUSHER,     "back",  "장거리 강완형. 클래식 3관전에서 두각을 나타냄."),
]

JOCKEY_TYPE_DESC = {
    JockeyType.CONTROLLER: "제어형 🛡  — 기성 난 억제, HOT/NERVOUS 말에 필수",
    JockeyType.PUSHER:     "강완형 💪  — 최종 스퍼트, 말의 근성을 폭발시킴",
    JockeyType.TACTICIAN:  "전술형 🧠  — 페이스 읽기, 마군 위치 선정",
}


def _star(reputation: float) -> str:
    """평판을 별점으로 표시"""
    stars = int(reputation * 5)
    return "★" * stars + "☆" * (5 - stars)


def hire_trainer_vm(owner: Owner, vworld: VirtualWorld) -> Trainer:
    """VirtualWorld에서 FM 스탯 표시 조교사 영입 (강화판)"""
    pool = vworld.get_trainer_pool()

    while True:
        clear()
        title("👔  조교사 영입")
        print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
        print()
        print("  ※ 조교사의 전문 분야가 말의 적성과 일치하면 훈련 효율 +25%")
        print("  ※ 컨디션 관리 수치가 높을수록 피로 회복이 빠릅니다")
        print()

        line()
        print(f"  {'#':<3} {'이름':<14} {'등급':<4} {'주급':<8} "
              f"{'훈련':>5} {'컨디션':>6} {'잠재발굴':>8} 전문")
        line()

        display = pool[:14]
        for i, (t, fs) in enumerate(display, 1):
            tier_color = {
                "S": green, "A": cyan, "B": str, "C": str, "rookie": yellow
            }.get(getattr(t, "tier", "B"), str)

            affordable = (
                green(f"{t.weekly_salary}만엔")
                if owner.budget >= t.weekly_salary * 4
                else red(f"{t.weekly_salary}만엔")
            )
            surf_kr = {"turf":"잔디","dirt":"더트","any":"범용"}.get(
                t.specialty_surface or "any", "범용")
            dist_kr = {"sprint":"단거리","mile":"마일","intermediate":"중거리",
                       "long":"장거리","any":"범용"}.get(
                t.specialty_distance or "any", "범용")
            spec = f"{surf_kr}/{dist_kr}"

            print(f"  {i:<3} {t.name:<14} "
                  f"{tier_color('[' + getattr(t,'tier','?') + ']'):<5} "
                  f"{affordable:<16} "
                  f"{fs.training_eff:>3}/20  "
                  f"{fs.conditioning:>4}/20  "
                  f"{fs.talent_eye:>5}/20  "
                  f"{spec}")

        print()
        choice = input("  번호 선택 (상세 보기 후 결정): ").strip()
        if not choice.isdigit() or not (1 <= int(choice) <= len(display)):
            continue

        idx  = int(choice) - 1
        t, fs = display[idx]

        clear()
        section(f"👔  조교사 상세 — {t.name}")
        tier_label = {"S":"최고급","A":"상급","B":"중급","C":"하급","rookie":"신인"}.get(
            getattr(t,"tier","B"), "중급")
        print(f"  등급    : {bold(tier_label)}  ({getattr(t,'tier','?')}급)")
        print(f"  주급    : {t.weekly_salary}만엔 / 주")
        print()

        surf_kr = {"turf":"잔디","dirt":"더트","any":"범용"}.get(
            t.specialty_surface or "any", "범용")
        dist_kr = {"sprint":"단거리","mile":"마일","intermediate":"중거리",
                   "long":"장거리","any":"범용"}.get(
            t.specialty_distance or "any", "범용")
        print(f"  전문 마장: {yellow(surf_kr)}")
        print(f"  전문 거리: {yellow(dist_kr)}")
        print()
        print(bold("  [ 스탯 (1~20) ]"))
        bar_w = 14

        def stat_bar(v):
            n = int(v / 20 * bar_w)
            return "█"*n + "░"*(bar_w-n)

        stats = [
            ("훈련 효율",   fs.training_eff,   "말의 성장 속도에 직접 영향"),
            ("컨디션 관리", fs.conditioning,   "피로 회복 속도에 영향"),
            ("잠재 발굴",   fs.talent_eye,     "말의 숨겨진 능력 발견"),
        ]
        for name, val, desc in stats:
            color = green if val >= 16 else (yellow if val >= 10 else str)
            print(f"  {name:<10} [{color(stat_bar(val))}] {val:>2}/20  {desc}")
        print()
        print(f"  {cyan(t.description)}")
        print()

        # 전문 분야 시너지 안내
        if t.specialty_distance and t.specialty_distance != "any":
            print(f"  {green(f'✨ {dist_kr} 전문 조교사 — 해당 거리 훈련 시 +25% 효율')}")
        if t.specialty_surface and t.specialty_surface != "any":
            print(f"  {green(f'✨ {surf_kr} 전문 조교사 — 해당 마장 훈련 시 +25% 효율')}")
        if getattr(t, "is_rookie", False):
            print(f"  {yellow('신인 조교사 — 성장 가능성이 있지만 초기 실력은 낮습니다.')}")
        print()

        if owner.budget < t.weekly_salary * 4:
            print(red("  ⚠  자금 부족."))
            pause()
            continue

        confirm = input(f"  {bold(t.name)}을(를) 영입하겠습니까? (y/n): ").strip().lower()
        if confirm == "y":
            t.is_hired = True
            print(green(f"\n  {t.name} 영입 완료!"))
            time.sleep(0.8)
            return t


    while True:
        clear()
        title("👔  조교사 영입")
        print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
        print()
        print("  ※ 실제 JRA 조교사와 신진 조교사 중 선택하세요.")
        print(f"  {yellow('※ 특기가 말의 적성과 일치하면 훈련 효율 +20%')}")
        print()

        line()
        print(f"  {'#':<3} {'이름':<16} {'평판':<10} {'주급':<8} {'특기':<16} 구분")
        line()

        for i, d in enumerate(pool[:12], 1):
            rookie_tag = cyan(" [신인]") if d["is_rookie"] else ""
            surf_kr    = {"turf":"잔디","dirt":"더트"}.get(d["surf_spec"],"범용")
            dist_kr    = {"sprint":"단","mile":"마일","intermediate":"중","long":"장"}.get(
                d["dist_spec"], "범용")
            spec       = f"{surf_kr}/{dist_kr}"
            affordable = green(f"{d['salary']}만엔") if owner.budget >= d['salary']*4 else red(f"{d['salary']}만엔")
            print(f"  {i:<3} {d['name']:<16} {_star(d['reputation']):<10} "
                  f"{affordable:<16} {spec:<10}{rookie_tag}")

        print()
        choice = input("  영입할 번호 (상세 먼저 확인 가능): ").strip()
        if not choice.isdigit() or not (1 <= int(choice) <= min(12, len(pool))):
            continue

        idx = int(choice) - 1
        d   = pool[idx]
        t   = d["trainer"]

        clear()
        section(f"조교사 상세 — {d['name']}")
        print(f"  평판    : {_star(d['reputation'])}  ({d['reputation']:.2f})")
        print(f"  주급    : {d['salary']}만엔 / 주")
        print(f"  마장특기: {d['surf_spec'] or '없음'}")
        print(f"  거리특기: {d['dist_spec'] or '없음'}")
        print()
        print(f"  {d['description']}")
        print()
        if d["is_rookie"]:
            print(f"  {cyan('신인 조교사')} — 평판은 낮지만 성장 가능성이 있습니다.")
        print(f"  {yellow('※ 실제 능력치는 함께 일해봐야 드러납니다')}")
        print()

        if owner.budget < d["salary"] * 4:
            print(red("  ⚠  자금 부족."))
            pause()
            continue

        confirm = input(f"  {bold(d['name'])}을(를) 영입하겠습니까? (y/n): ").strip().lower()
        if confirm == "y":
            t.is_hired = True
            print(green(f"\n  {d['name']} 영입 완료!"))
            time.sleep(0.8)
            return t
    while True:
        clear()
        title("👔  조교사 영입")
        print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
        print()
        print("  ※ 평판은 이력서 수치입니다. 실제 능력은 함께 일해봐야 알 수 있습니다.")
        print()

        line()
        print(f"  {'#':<3} {'이름':<14} {'평판':<10} {'주급':<8} {'특기':<20} 소개")
        line()

        for i, (name, rep, salary, surf, dist, intro) in enumerate(TRAINER_POOL, 1):
            spec = []
            if surf:
                spec.append("잔디" if surf == "turf" else "더트")
            if dist:
                dist_kr = {"sprint":"단거리","mile":"마일",
                           "intermediate":"중거리","long":"장거리"}.get(dist, dist)
                spec.append(dist_kr)
            spec_str = " / ".join(spec) if spec else "범용"
            affordable = green(f"{salary}만엔") if owner.budget >= salary * 4 else red(f"{salary}만엔")
            print(f"  {i:<3} {name:<14} {_star(rep):<10} {affordable:<16} {spec_str:<12} {intro[:28]}")

        print()
        print("  번호를 선택하면 상세 정보를 볼 수 있습니다.")
        choice = input("  영입할 조교사 번호 (1-6): ").strip()

        if not choice.isdigit() or not (1 <= int(choice) <= len(TRAINER_POOL)):
            print(red("  올바른 번호를 입력하세요."))
            time.sleep(0.8)
            continue

        idx  = int(choice) - 1
        name, rep, salary, surf, dist, intro = TRAINER_POOL[idx]

        # 상세 화면
        clear()
        section(f"조교사 상세 — {name}")
        print(f"  평판    : {_star(rep)}  ({rep:.2f})")
        print(f"  주급    : {salary}만엔 / 주  (월 {salary*4}만엔)")
        print(f"  마장특기: {'잔디' if surf=='turf' else '더트' if surf else '없음'}")
        dist_kr = {"sprint":"단거리","mile":"마일",
                   "intermediate":"중거리","long":"장거리"}.get(dist, "없음")
        print(f"  거리특기: {dist_kr}")
        print()
        print(f"  \"{intro}\"")
        print()
        print(f"  {yellow('※ 특기가 말의 적성과 일치하면 훈련 효율 +20%')}")
        print(f"  {yellow('※ 실제 코칭 능력은 함께 일해봐야 드러납니다')}")
        print()

        if owner.budget < salary * 4:
            print(red(f"  ⚠  자금 부족. 초기 4주치 비용 {salary*4:,}만엔이 필요합니다."))
            pause("  [Enter] 돌아가기...")
            continue

        confirm = input(f"  {bold(name)}을(를) 영입하겠습니까? (y/n): ").strip().lower()
        if confirm == "y":
            print(green(f"\n  {name} 영입 완료!"))
            time.sleep(0.8)
            return Trainer(
                f"tr_{idx}", name, salary, rep, surf, dist
            )


def hire_groom(owner: Owner) -> Groom:
    """마필 관리사 영입 — 기성 시너지 강조판"""
    while True:
        clear()
        title("🧹  마필관리사 영입")
        print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
        print()
        print("  관리사는 말의 컨디션·피로·정신력 회복을 담당합니다.")
        print(f"  {yellow('핵심: 말의 기성과 궁합이 맞으면 회복량 +20%, 유대감 빠르게 성장')}")
        print(f"  {yellow('궁합이 맞지 않으면 돌발 행동 확률이 높아집니다')}")
        print()

        line()
        print(f"  {'#':<3} {'이름':<14} {'평판':<8} {'주급':<8} {'기성 궁합':<22} 특기")
        line()

        for i, (name, rep, salary, affinity, intro) in enumerate(GROOM_POOL, 1):
            aff_kr = []
            for a in affinity:
                aff_kr.append({
                    "hot":"다혈질","calm":"냉정","brave":"담력",
                    "nervous":"예민","lazy":"게으름"
                }.get(a, a))
            aff_str  = ", ".join(aff_kr)
            affordable = green(f"{salary}만엔") if owner.budget >= salary*4 else red(f"{salary}만엔")
            rep_star = "★"*int(rep*5) + "☆"*(5-int(rep*5))
            print(f"  {i:<3} {name:<14} {rep_star:<8} {affordable:<16} "
                  f"{aff_str:<22} {intro[:20]}")

        print()
        choice = input("  번호 선택 (상세 보기): ").strip()
        if not choice.isdigit() or not (1 <= int(choice) <= len(GROOM_POOL)):
            print(red("  올바른 번호를 입력하세요."))
            time.sleep(0.6)
            continue

        idx = int(choice) - 1
        name, rep, salary, affinity, intro = GROOM_POOL[idx]

        clear()
        section(f"🧹  마필관리사 상세 — {name}")
        rep_star = "★"*int(rep*5) + "☆"*(5-int(rep*5))
        print(f"  평판      : {rep_star}  ({rep:.2f})")
        print(f"  주급      : {salary}만엔 / 주")
        print()

        aff_details = {
            "hot":     ("다혈질", "흥분한 말을 달래는 데 탁월. 피로 회복 빠름."),
            "calm":    ("냉정",   "안정적인 루틴으로 꾸준한 컨디션 유지."),
            "brave":   ("담력",   "경주장 분위기에 익숙한 강심장 케어."),
            "nervous": ("예민",   "세심한 관찰로 멘탈 관리. 이상 징후 조기 발견."),
            "lazy":    ("게으름", "느긋한 말의 페이스에 맞춘 케어 방식."),
        }
        print(bold("  [ 기성 궁합 ]"))
        for a in affinity:
            kr, desc = aff_details.get(a, (a, ""))
            print(f"  ✅ {bold(kr)} — {desc}")
        print()
        print(f"  \"{cyan(intro)}\"")
        print()
        print(f"  {yellow('궁합 기성: 회복량 +20%, 유대감 상승 +50%')}")
        print(f"  {yellow('비궁합 기성: 돌발 이벤트 확률 +30%')}")

        # 부상 예방 능력
        if rep >= 0.80:
            print(f"  {green('✨ 고평판 관리사 — 부상 1~2주 전 경고 발령 가능')}")
        print()

        if owner.budget < salary * 4:
            print(red(f"  ⚠  자금 부족."))
            pause("  [Enter] 돌아가기...")
            continue

        confirm = input(f"  {bold(name)}을(를) 영입하겠습니까? (y/n): ").strip().lower()
        if confirm == "y":
            print(green(f"\n  {name} 영입 완료!"))
            time.sleep(0.8)
            return Groom(f"gr_{idx}", name, salary, rep, affinity)


def hire_jockeys_vm(owner: Owner, vworld: VirtualWorld) -> dict:
    """VirtualWorld에서 FM 스탯 표시 기수 영입 (명성 기반 잠금)"""
    hired = {}

    for slot in range(1, 4):
        # 명성에 따른 풀 필터
        pool = [(j,fs) for j,fs in vworld.get_jockey_pool(owner.fame)
                if j.staff_id not in hired]
        locked = [(j,fs) for j,fs in vworld.get_full_jockey_pool()
                  if j.staff_id not in hired
                  and (j,fs) not in pool]

        while True:
            clear()
            title(f"🏇  기수 영입  ({slot}번째 / 최대 3명)")
            print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}  "
                  f"|  명성: {bold(str(owner.fame))} ({owner.fame_tier()})")
            print()
            # 명성에 따른 잠금 안내
            fame_map = {"S":90,"A":60,"B":30}
            for tier, req in fame_map.items():
                if owner.fame < req:
                    print(f"  {red(f'🔒 [{tier}]급 기수 — 명성 {req} 필요 (현재 {owner.fame})')}")
            if any(owner.fame < req for req in fame_map.values()):
                print()

            for jtype, desc in JOCKEY_TYPE_DESC.items():
                print(f"  {desc}")
            print()

            line()
            print(f"  {'#':<3} {'이름':<14} {'등급':<4} {'주급':<8} "
                  f"{'페이스':>6} {'위치':>5} {'게이트':>6} 유형")
            line()

            display = pool[:14]
            for i, (j, fs) in enumerate(display, 1):
                tier_color = {
                    "S": green, "A": cyan, "B": str,
                    "C": str, "rookie": yellow
                }.get(getattr(j, "tier", "B"), str)

                affordable = (
                    green(f"{j.weekly_salary}만엔")
                    if owner.budget >= j.weekly_salary * 4
                    else red(f"{j.weekly_salary}만엔")
                )
                type_short = {"controller":"제어","pusher":"강완","tactician":"전술"}.get(
                    j.jockey_type.value, "?")
                rookie_tag = yellow(" 신인") if getattr(j, "is_rookie", False) else ""

                print(f"  {i:<3} {j.name:<14} "
                      f"{tier_color('[' + getattr(j,'tier','?') + ']'):<5} "
                      f"{affordable:<16} "
                      f"{fs.pace_reading:>4}/20  "
                      f"{fs.positioning:>3}/20  "
                      f"{fs.gate_skill:>4}/20  "
                      f"{type_short}{rookie_tag}")

            # 잠긴 기수 미리보기
            if locked:
                print()
                print(f"  {yellow('-- 명성 부족으로 잠긴 기수 (미리보기) --')}")
                for j, fs in locked[:3]:
                    req = {"S":90,"A":60,"B":30}.get(getattr(j,"tier","C"), 0)
                    print(f"  🔒 [{getattr(j,'tier','?')}] {j.name:<14} "
                          f"명성 {req} 필요  "
                          f"페이스:{fs.pace_reading}/20  "
                          f"게이트:{fs.gate_skill}/20")

            print()
            if slot > 1:
                print("  0. 영입 완료")
            choice = input("  번호 선택: ").strip()

            if choice == "0" and slot > 1:
                return hired
            if not choice.isdigit() or not (1 <= int(choice) <= len(display)):
                continue

            idx  = int(choice) - 1
            j, fs = display[idx]

            clear()
            section(f"기수 상세 — {j.name}")
            print(f"  등급    : {getattr(j,'tier','?')}급")
            print(f"  주급    : {j.weekly_salary}만엔 / 주")
            print(f"  유형    : {JOCKEY_TYPE_DESC[j.jockey_type]}")
            print(f"  선호 각질: {j.preferred_pace}")
            print()
            print(bold("  [ FM 스타일 스탯 ]"))
            for stat_name, bar in fs.display(j.rides_with_player if hasattr(j,"rides_with_player") else 0).items():
                print(f"  {stat_name:<14}: {bar}")
            print()
            print(f"  {j.description}")
            print()
            print(f"  {yellow('※ 제어력·채찍타이밍은 함께 레이스를 뛰면서 공개됩니다')}")
            print(f"  {yellow('※ 말과 레이스를 거듭할수록 궁합(친화도)이 쌓입니다')}")
            print()

            if owner.budget < j.weekly_salary * 4:
                print(red("  ⚠  자금 부족."))
                pause()
                continue

            confirm = input(f"  {bold(j.name)}을(를) 영입하겠습니까? (y/n): ").strip().lower()
            if confirm == "y":
                j.is_hired = True
                hired[j.staff_id] = j
                print(green(f"\n  {j.name} 영입 완료!"))
                time.sleep(0.8)
                break

        if len(hired) >= 3:
            break
    return hired
    """WorldEvolution 풀에서 기수 영입 (실제 JRA + 신인 혼합)"""
    hired = {}

    for slot in range(1, 4):

        # 이미 영입된 기수 제외
        pool = [d for d in pool if d["jockey"].staff_id not in hired]

        while True:
            clear()
            title(f"🏇  기수 영입  ({slot}번째 / 최대 3명)")
            print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
            print(f"  영입된 기수: {len(hired)}명")
            print()

            for jtype, desc in JOCKEY_TYPE_DESC.items():
                print(f"  {desc}")
            print()

            line()
            print(f"  {'#':<3} {'이름':<16} {'평판':<10} {'주급':<7} {'유형':<8} 구분")
            line()

            display_pool = pool[:12]
            for i, d in enumerate(display_pool, 1):
                rookie_tag = cyan(" 신인") if d["is_rookie"] else "    "
                type_short = {"controller":"제어","pusher":"강완","tactician":"전술"}.get(
                    d["type"], "?")
                affordable = green(f"{d['salary']}만") if owner.budget >= d['salary']*4 else red(f"{d['salary']}만")
                print(f"  {i:<3} {d['name']:<16} {_star(d['reputation']):<10} "
                      f"{affordable:<11} {type_short:<6}{rookie_tag}")

            print()
            if slot > 1:
                print("  0. 영입 완료")
            choice = input("  번호 선택: ").strip()

            if choice == "0" and slot > 1:
                return hired

            if not choice.isdigit() or not (1 <= int(choice) <= len(display_pool)):
                continue

            idx = int(choice) - 1
            d   = display_pool[idx]
            j   = d["jockey"]

            clear()
            section(f"기수 상세 — {d['name']}")
            print(f"  평판    : {_star(d['reputation'])}  ({d['reputation']:.2f})")
            print(f"  주급    : {d['salary']}만엔 / 주")
            print(f"  유형    : {JOCKEY_TYPE_DESC[j.jockey_type]}")
            print()
            print(f"  {d['description']}")
            print()
            if d["is_rookie"]:
                print(f"  {cyan('신인 기수')} — 레이스를 거듭할수록 성장합니다.")
            print(f"  {yellow('※ 실제 제어력·채찍 타이밍은 레이스를 통해 드러납니다')}")
            print()

            if owner.budget < d["salary"] * 4:
                print(red("  ⚠  자금 부족."))
                pause()
                continue

            confirm = input(f"  {bold(d['name'])}을(를) 영입하겠습니까? (y/n): ").strip().lower()
            if confirm == "y":
                j.is_hired = True
                hired[j.staff_id] = j
                print(green(f"\n  {d['name']} 영입 완료!"))
                time.sleep(0.8)
                break

        if len(hired) >= 3:
            break

    return hired


# ────────────────────────────────────────────
# 시즌 뉴스 출력
# ────────────────────────────────────────────

def show_age_event(event: dict, horse_name: str) -> dict:
    """나이별 특별 이벤트 화면"""
    clear()
    line("═")
    print(f"  ✨  {event['title']}")
    line("═")
    print()
    print(f"  {event['desc']}")
    print()
    print(f"  {yellow(event['flavor'])}")
    print()
    effects = event.get("effect", {})
    if effects:
        print("  [ 효과 ]")
        for k, v in effects.items():
            if k == "mental_state":
                print(f"    정신력  {'+' if v>0 else ''}{v}")
            elif k == "fatigue":
                print(f"    피로도  {'+' if v>0 else ''}{v}")
            elif k == "fitness":
                print(f"    컨디션  {'+' if v>0 else ''}{v}")
            elif k == "popularity":
                print(f"    인기    {'+' if v>0 else ''}{v}")
            elif k == "fame":
                print(f"    명성    {'+' if v>0 else ''}{v}")
            elif k == "base_speed_bonus":
                print(f"    스피드  {'+' if v>0 else ''}{v:.1f}pt (일시)")
    print()
    pause()
    return effects


def show_injury(injury: dict, horse_name: str) -> bool:
    """
    부상 발생 화면.
    반환: True = 강제 은퇴
    """
    clear()
    line("═")
    severity_icon = {"minor": "⚠️", "major": "🚨", "fatal": "💔"}.get(injury["severity"], "⚠️")
    print(f"  {severity_icon}  부상 발생 — {injury['name']}")
    line("═")
    print()
    print(f"  {red(injury['desc'])}")
    print()

    if injury["severity"] == "minor":
        print(f"  피로도   +{injury['effect'].get('fatigue', 0)}")
        print(f"  컨디션   {injury['effect'].get('fitness', 0)}")
        print(f"  회복 예상: {injury['recovery_weeks']}주")
    elif injury["severity"] == "major":
        print(f"  {red('중증 부상입니다. 장기 회복이 필요합니다.')}")
        print(f"  스피드 능력이 영구적으로 일부 감소합니다.")
        print(f"  회복 예상: {injury['recovery_weeks']}주")
    else:
        print(f"  {red('💔 이 말은 더 이상 출전할 수 없습니다.')}")
        print(f"  골절로 인한 강제 은퇴입니다.")

    print()
    pause()
    return injury.get("retire", False)


def show_stallion_decision(horse, owner, g1_wins: int,
                           triple_crown: bool, forced: bool = False) -> bool:
    """
    종마 은퇴 결정 화면.
    forced=True: 부상/고령으로 강제 선택
    반환: True = 종마 선택 (은퇴)
    """
    stall = get_stallion_value(horse, g1_wins, triple_crown)
    params = get_age_params(horse.age)

    clear()
    line("═")
    print(f"  🐴  {horse.name} — {horse.age}세 시즌 종료")
    line("═")
    print()
    print(f"  현재 성적  : {horse.race_count}전 {horse.win_count}승")
    print(f"  G1 우승    : {g1_wins}회")
    print(f"  총 상금    : {horse.earnings:,}만엔")
    print(f"  나이 단계  : {params['stage_label']}")
    print()

    if stall["tier"] in ("S", "A"):
        print(f"  {green('[ 종마 가치 ]')}")
    else:
        print(f"  [ 종마 가치 ]")
    print(f"    등급     : {stall['tier']}급 종마")
    print(f"    교배료   : {stall['stud_fee']:,}만엔")
    print(f"    실적     : {stall['description']}")
    print()

    if horse.age >= 6:
        print(f"  {yellow(params['flavor'])}")
        print()
        next_mult = get_age_params(horse.age + 1).get("training_mult", 0.5)
        print(f"  {yellow(f'훈련 효율이 {int(next_mult*100)}%로 감소합니다.')}")
        injury_next = get_age_params(horse.age + 1).get("injury_risk", 0.2)
        print(f"  {red(f'부상 확률: {injury_next*100:.0f}%')}")
        print()

    if forced:
        print(f"  {red('더 이상 출전이 불가능합니다. 종마 등록으로 처리합니다.')}")
        print()
        pause()
        return True

    print(f"  {bold('선택하세요:')}")
    print(f"  1. 현역 계속 (다음 시즌도 출전)")
    print(f"  2. 종마 등록 (번식 전업, 은퇴)")
    print()

    while True:
        ch = input("  선택 (1/2): ").strip()
        if ch == "1":
            print(green(f"\n  {horse.name} — 다음 시즌도 달립니다！"))
            time.sleep(0.8)
            return False
        elif ch == "2":
            # 종마 확정
            clear()
            line("═")
            print(f"  🏆  {horse.name} — 종마 등록")
            line("═")
            print()
            print(f"  {random.choice(STALLION_SPEECHES)}")
            print()
            print(f"  종마 등급 : {stall['tier']}급")
            print(f"  교배료    : {stall['stud_fee']:,}만엔")
            print()
            print(f"  {green('이 말의 혈통은 다음 세대로 이어집니다.')}")
            if stall["stud_fee"] >= 2000:
                income = stall["stud_fee"] // 2
                owner.budget += income
                print(f"  첫 해 종마 수입: {income:,}만엔 획득！")
            print()
            pause()
            return True



def show_headline(horse_name: str, jockey_name: str, race_name: str,
                  grade: str, finish_pos: int, finish_gap: float,
                  is_record: bool = False) -> None:
    """레이스 후 신문 헤드라인 — G2 이상 우승 시 표시"""
    if finish_pos != 1 or grade not in ("g1","g2","g3"):
        return

    import random
    papers = ["スポーツ日本", "競馬新聞", "ターフ通信", "Sport Tokyo", "레이싱 포스트 KR"]
    paper  = random.choice(papers)

    # 등급별 헤드라인 템플릿
    if grade == "g1":
        if is_record:
            headlines = [
                f"{horse_name}、{race_name} 레코드 제패！ {jockey_name} 기수 감격의 우승",
                f"레코드 경신！ {horse_name}が{race_name}を圧勝！",
                f"{horse_name} 史上最强！ {race_name} 레코드 타임으로 G1 제패",
            ]
        else:
            headlines = [
                f"{horse_name}、{race_name} 제패！ {jockey_name} 기수와 함께 정상에",
                f"강했다！ {horse_name}が{race_name}を制覇！",
                f"{horse_name}、夢のG1タイトル！ {jockey_name} 기수 눈물의 우승",
                f"전설의 시작？ {horse_name}、{race_name}을 완벽하게 제패",
            ]
    elif grade == "g2":
        headlines = [
            f"{horse_name}、{race_name} 우승！ 다음은 G1로",
            f"{horse_name} G2制覇！ G1への足がかり",
        ]
    else:
        headlines = [
            f"{horse_name}、{race_name}을 제패！ 중상 초우승",
        ]

    gap_txt = ""
    if finish_gap >= 2.0:
        gap_txt = f"  ({finish_gap:.1f}마신 압승)"
    elif finish_gap >= 1.0:
        gap_txt = f"  ({finish_gap:.1f}마신)"

    clear()
    line("═")
    print(f"  📰  {paper}")
    line("═")
    print()
    headline = random.choice(headlines)
    print(f"  {bold(headline)}{gap_txt}")
    print()
    print(f"  레이스명 : {race_name}  [{grade.upper()}]")
    print(f"  우승마   : {horse_name}")
    print(f"  기수     : {jockey_name}")
    print()
    if grade == "g1":
        sub_stories = [
            f"  \"{jockey_name} 기수는 이 말이라면 반드시 이길 수 있다고 믿었다고 말했다.",
            f"  레이스 후 {horse_name}은 여유로운 모습을 보였다. 더 강해질 것이다.",
            f"  관중 {random.randint(4,9)}만 명이 {horse_name}의 우승을 목격했다.",
            f"  {horse_name}은 오늘 완벽했다. — 조교사 코멘트",
        ]
        print(f"  {random.choice(sub_stories)}")
        print()
    pause()

def show_newspaper(horse_name: str, jockey_name: str, race_name: str,
                   grade: str, finish_pos: int, field_size: int,
                   prize: int, time_str: str = "") -> None:
    """레이스 후 가상 신문 헤드라인 표시"""
    import random

    PAPERS = ["스포츠 닛폰", "경마 타임스", "레이싱 포스트 JP", "투자 경마 신문"]
    paper  = random.choice(PAPERS)

    # 헤드라인 생성
    if finish_pos == 1:
        if grade == "g1":
            headlines = [
                f"{horse_name}, {race_name} 제패！ {jockey_name} 기수 눈물의 우승",
                f"역사에 이름을 새겼다！ {horse_name}이 {race_name} 정상！",
                f"{race_name} — {horse_name}의 시대가 왔다！",
                f"전율！ {horse_name}이 {race_name} G1 제패！ {jockey_name} 기수 쾌거",
            ]
        elif grade in ("g2","g3"):
            headlines = [
                f"{horse_name}, {race_name} 중상 제패。다음은 G1을 노린다",
                f"{race_name}: {horse_name} 우승。{jockey_name} 기수 '다음 목표는 G1'",
            ]
        else:
            headlines = [
                f"{horse_name} {race_name} 우승。상승세를 이어간다",
                f"{race_name}: {horse_name}이 선두를 지켰다",
            ]
    elif finish_pos <= 3:
        headlines = [
            f"{horse_name}, {race_name} {finish_pos}착。惜敗(석패)로 다음을 기약",
            f"{race_name}: {horse_name} {finish_pos}착 입상。실력은 보여줬다",
        ]
    else:
        headlines = [
            f"{race_name}: {horse_name} {finish_pos}착。「다음에 설욕」— {jockey_name} 기수",
            f"{horse_name} {finish_pos}착。{race_name} 결과 분석",
        ]

    headline = random.choice(headlines)

    clear()
    print()
    line("═")
    print(f"  📰  {paper}")
    line("─")
    print(f"  {bold(headline)}")
    line("─")
    print(f"  레이스   : {race_name}  [{grade.upper()}]  {field_size}두")
    print(f"  결과     : {finish_pos}착")
    print(f"  상금     : {prize:,}만엔")
    if time_str:
        print(f"  기록     : {time_str}")
    print()

    # G1이면 경마계 반응 추가
    if grade == "g1" and finish_pos == 1:
        reactions = [
            f"경마계 반응 — 「이 말은 진짜다」「{jockey_name}와의 조합이 완벽」",
            f"트레이너 코멘트 — 「{horse_name}는 아직 더 강해질 수 있다」",
            f"팬 반응 — SNS에서 '{horse_name}' 트렌드 1위",
        ]
        import random
        print(f"  {yellow(random.choice(reactions))}")
        print()

    pause()


def show_paddock(horse, jockey, race_name: str, odds: float) -> bool:
    """
    패독 점검 화면 — 레이스 직전 말 상태 확인.
    반환: True = 출전 확정, False = 패스
    """
    clear()
    line("═")
    print(f"  🐎  패독 점검 — {race_name}")
    line("═")
    print()

    # 컨디션 종합 판정
    fitness  = horse.fitness
    fatigue  = horse.fatigue
    mental   = horse.mental_state

    # 3가지 지표 → 종합 점수
    score = (fitness * 0.4 + (100 - fatigue) * 0.4 + mental * 0.2)

    if score >= 80:
        cond_label = green("최고의 컨디션！")
        cond_icon  = "🟢"
        advice     = "오늘 레이스에 최적입니다. 자신있게 출전하세요."
    elif score >= 65:
        cond_label = yellow("양호")
        cond_icon  = "🟡"
        advice     = "출전 가능. 무리는 금물. 레이스 중 페이스 조절이 중요합니다."
    elif score >= 50:
        cond_label = yellow("보통")
        cond_icon  = "🟠"
        advice     = "컨디션이 그리 좋지 않습니다. 출전 여부를 신중히 판단하세요."
    else:
        cond_label = red("불량")
        cond_icon  = "🔴"
        advice     = "컨디션이 매우 나쁩니다. 오늘 출전은 추천하지 않습니다."

    # 지표 바
    def bar(v, w=20):
        n = int(v / 100 * w)
        return "█" * n + "░" * (w - n)

    print(f"  {cond_icon}  종합 컨디션: {cond_label}  (점수: {score:.0f}/100)")
    print()
    print(f"  컨디션   {bar(fitness):<22} {fitness:.0f}/100")
    print(f"  피로도   {bar(100-fatigue):<22} 피로 {fatigue:.0f}  (낮을수록 좋음)")
    print(f"  정신력   {bar(mental):<22} {mental:.0f}/100")
    print()
    print(f"  기수     : {jockey.name}  [{jockey.tier}급]")
    print(f"  배당     : {odds:.1f}배")
    print()
    print(f"  📋 조교사 소견: {yellow(advice)}")
    print()

    # 특별 메시지 (컨디션 극단 시)
    if score >= 90:
        print(f"  {green('✨ 오늘 이 말은 다릅니다. 뭔가 다른 빛이 납니다.')}")
        print()
    elif score < 45:
        print(f"  {red('⚠️  무리한 출전은 부상으로 이어질 수 있습니다.')}")
        print()

    print("  1. 이 상태로 출전")
    print("  0. 오늘 레이스 패스 (휴양)")
    print()

    while True:
        ch = input("  선택: ").strip()
        if ch == "1":
            return True
        elif ch == "0":
            print(yellow("\n  오늘 레이스를 패스합니다. 충분히 쉬게 하겠습니다."))
            time.sleep(0.8)
            return False


def show_season_end_report(horse, owner, pop, season: int,
                           g1_wins: int, season_races: int,
                           season_wins: int, season_prize: int) -> None:
    """시즌 종료 종합 리포트"""
    clear()
    line("═")
    print(f"  🏆  시즌 {season} 종료 — 종합 리포트")
    line("═")
    print()

    # 말 정보
    from models.life_stage import get_age_params
    ap = get_age_params(horse.age)
    print(f"  {bold(horse.name)}  {horse.age}세  {yellow(ap['stage_label'])}")
    print()

    # 시즌 전적
    win_rate = (season_wins / season_races * 100) if season_races > 0 else 0
    print(bold("  [ 이번 시즌 성적 ]"))
    line("─")
    print(f"  출전    : {season_races}전")
    print(f"  우승    : {season_wins}승  (승률 {win_rate:.0f}%)")
    print(f"  상금    : {green(f'{season_prize:,}만엔')}")
    print(f"  G1 우승 : {g1_wins}회")
    print()

    # 누적 전적
    print(bold("  [ 누적 성적 ]"))
    line("─")
    total_wr = (horse.win_count / horse.race_count * 100) if horse.race_count > 0 else 0
    print(f"  통산    : {horse.race_count}전 {horse.win_count}승  ({total_wr:.0f}%)")
    print(f"  총 상금 : {horse.earnings:,}만엔")
    print()

    # 말 성장
    print(bold("  [ 능력치 ]"))
    line("─")
    try:
        spd = horse.race_day_speed(
            __import__('models.enums',fromlist=['SurfaceType']).SurfaceType.TURF, None)
        print(f"  스피드  : {spd:.1f}")
    except Exception:
        pass
    print(f"  컨디션  : {horse.fitness:.0f}/100")
    print(f"  피로도  : {horse.fatigue:.0f}/100")
    print()

    # 마주 현황
    print(bold("  [ 마주 현황 ]"))
    line("─")
    print(f"  자금    : {owner.budget:,}만엔")
    print(f"  명성    : {owner.fame}  ({owner.fame_tier()})")
    print(f"  인기    : {pop.popularity_label()}")
    print()

    # 시즌 평가 메시지
    if season_wins >= 4:
        msg = green("🌟 훌륭한 시즌이었습니다！ 이 말은 시대를 대표합니다！")
    elif season_wins >= 2:
        msg = yellow("👍 좋은 시즌이었습니다. 내년에는 더 큰 무대를 노립니다.")
    elif season_wins == 1:
        msg = "📈 꾸준한 한 해였습니다. 우승의 맛을 알았으니 다음이 기대됩니다."
    else:
        msg = yellow("⚠  어려운 시즌이었습니다. 재정비해서 다시 도전합시다.")

    print(f"  {msg}")
    print()
    pause()



# ────────────────────────────────────────────
# 마구 관리 (복수 말)
# ────────────────────────────────────────────

def show_stable(stable_horses: list, owner, active_idx: int = 0) -> int:
    """
    마구 전체 말 목록 표시 + 활성 말 전환.
    반환: 새 활성 말 인덱스
    """
    clear()
    title("🏠  마구 (厩舎) — 말 목록")
    print(f"  {bold(owner.name)}  마구  |  자금: {owner.budget:,}만엔  |  "
          f"명성: {owner.fame}({owner.fame_tier()})")
    print()
    line()
    print(f"  {'#':<3} {'이름':<16} {'나이':<5} {'성적':<12} {'피로':<6} {'컨디션':<8} 상태")
    line()

    for i, h in enumerate(stable_horses):
        active_mark = green("▶") if i == active_idx else " "
        wr = f"{h.race_count}전 {h.win_count}승" if h.race_count > 0 else "데뷔 전"
        fat_color   = red if h.fatigue > 70 else (yellow if h.fatigue > 40 else green)
        fit_color   = green if h.fitness > 70 else (yellow if h.fitness > 40 else red)
        print(f"  {active_mark} {i+1:<2} {h.name:<16} {h.age}세   "
              f"{wr:<12} "
              f"{fat_color(f'{h.fatigue:.0f}'):<14} "
              f"{fit_color(f'{h.fitness:.0f}'):<10} "
              f"{'●' if i == active_idx else '○'}")

    print()
    print("  번호를 입력해 관리할 말을 전환합니다.")
    print("  0. 돌아가기")
    print()

    while True:
        ch = input("  선택: ").strip()
        if ch == "0":
            return active_idx
        if ch.isdigit() and 1 <= int(ch) <= len(stable_horses):
            new_idx = int(ch) - 1
            if new_idx == active_idx:
                print(green(f"  {stable_horses[new_idx].name}은(는) 이미 활성 말입니다."))
            else:
                print(green(f"  활성 말을 {stable_horses[new_idx].name}(으)로 전환합니다."))
                time.sleep(0.5)
            return new_idx
        print("  올바른 번호를 입력해주세요.")


def buy_second_horse(owner, vworld, stable_horses: list) -> Optional[object]:
    """
    자금 조건 충족 시 두 번째 말 구매 옵션.
    조건: 자금 3,000만엔 이상 + 현재 마구 말 수 < 3
    """
    if owner.budget < 3000:
        print(red(f"  자금 부족. 두 번째 말 구매에는 3,000만엔 이상 필요합니다."))
        print(f"  현재 자금: {owner.budget:,}만엔")
        pause()
        return None
    if len(stable_horses) >= 3:
        print(yellow("  마구 수용 한도(3두)에 달했습니다. 말을 은퇴시킨 후 구매할 수 있습니다."))
        pause()
        return None

    print(green(f"  두 번째 말을 구매합니다. 현재 자금: {owner.budget:,}만엔"))
    print()
    new_horse = show_auction(owner, mandatory=True)
    if new_horse:
        stable_horses.append(new_horse)
        print(green(f"  {new_horse.name}이(가) 마구에 합류했습니다！"))
        time.sleep(0.8)
    return new_horse


# ────────────────────────────────────────────
# 저장 / 불러오기 화면
# ────────────────────────────────────────────

def show_save_screen(slot_data: dict, title_str: str = "💾  게임 저장") -> int:
    """저장/불러오기 슬롯 선택 화면. 반환: 선택 슬롯 (1~3) or 0(취소)"""
    clear()
    title(title_str)
    print()
    line()
    for slot in range(1, 4):
        info = slot_data.get(slot)
        if info:
            print(f"  {slot}. [슬롯 {slot}]  {bold(info['horse'])}  "
                  f"{info['age']}세  시즌{info['season']}/{info['week']}주  "
                  f"G1:{info['g1_wins']}승  "
                  f"{info['race_count']}전{info['win_count']}승")
            print(f"       💰 {info['budget']:,}만엔    저장: {info['saved_at']}")
        else:
            print(f"  {slot}. [슬롯 {slot}]  {yellow('— 비어있음 —')}")
        print()
    line()
    print("  0. 취소")
    print()
    while True:
        ch = input("  슬롯 선택: ").strip()
        if ch == "0":
            return 0
        if ch.isdigit() and 1 <= int(ch) <= 3:
            return int(ch)
        print("  1~3 또는 0을 입력하세요.")


def do_save(horse, owner, trainer, groom, jockeys, tm, pop,
            g1_wins, triple_crown, classic_wins,
            season_races, season_wins, season_prize, stable_horses) -> None:
    """저장 화면 표시 후 실행"""
    slot_data = {i: get_slot_info(i) for i in range(1, 4)}
    slot = show_save_screen(slot_data, "💾  게임 저장")
    if slot == 0:
        return
    ok = save_game(
        slot, horse, owner, trainer, groom, jockeys, tm, pop,
        g1_wins=g1_wins, triple_crown=triple_crown,
        classic_wins=classic_wins, season_races=season_races,
        season_wins=season_wins, season_prize=season_prize,
        stable_horses=stable_horses,
    )
    if ok:
        print(green(f"\n  슬롯 {slot}에 저장 완료！"))
    else:
        print(red("  저장 실패."))
    time.sleep(0.8)


def do_load() -> Optional[dict]:
    """불러오기 화면 표시 후 데이터 반환"""
    slot_data = {i: get_slot_info(i) for i in range(1, 4)}
    if all(v is None for v in slot_data.values()):
        clear()
        print(yellow("  저장된 게임이 없습니다."))
        pause()
        return None
    slot = show_save_screen(slot_data, "📂  게임 불러오기")
    if slot == 0:
        return None
    data = load_game(slot)
    if data is None:
        print(red(f"  슬롯 {slot}에 저장 데이터가 없습니다."))
        pause()
        return None
    return data

def show_season_news(news: list[str], season: int) -> None:
    """시즌 시작 시 경마계 뉴스 출력"""
    if not news:
        return
    clear()
    title(f"🗞  시즌 {season} 경마계 뉴스")
    print()
    for item in news:
        print(f"  {item}")
    print()
    pause()


# ────────────────────────────────────────────
# 경매 (セリ) 화면
# ────────────────────────────────────────────


def show_auction(owner: Owner, mandatory: bool = False) -> Optional[object]:
    """
    경매 화면.
    mandatory=True: 은퇴 후 반드시 말을 사야 함 (취소 불가)
    반환: 구매한 Horse 객체 or None
    """
    from models.auction import generate_auction_lot, AuctionLot

    clear()
    title("🏇  경마 경매 (セリ)")
    if mandatory:
        print(f"  {red('현재 말이 은퇴했습니다. 새 말을 구매해야 게임을 계속할 수 있습니다.')}")
    print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
    print()
    print("  혈통서와 마체 검사 결과만 공개됩니다.")
    print("  잠재력과 진짜 실력은 직접 키워봐야 알 수 있습니다.")
    print()

    # 명성에 따라 출품마 품질 상승 (budget_hint에 명성 보너스 반영)
    fame = getattr(owner, "fame", 0)
    fame_quality_bonus = min(2000, fame * 15)  # 명성 1당 15만엔 품질 상승
    effective_budget = owner.budget + fame_quality_bonus

    # 6두 출품
    lots = [generate_auction_lot(i + 1, effective_budget) for i in range(6)]

    if fame >= 60:
        print(f"  {green(f'명성 {fame} — 더 좋은 혈통의 말들이 출품됐습니다!')}")

    while True:
        line()
        print(f"  {'#':<3} {'이름':<18} {'부마':<16} {'적성':<12} {'시작가':<10} 상태")
        line()
        for lot in lots:
            status = green("구매가능") if not lot.sold and owner.budget >= lot.starting_bid else (
                red("낙찰완료") if lot.sold else red("자금부족"))
            dist_kr = {"sprint":"단거리","mile":"마일",
                       "intermediate":"중거리","long":"장거리"}.get(
                           lot.best_distance, lot.best_distance)
            surf_kr = "잔디" if lot.best_surface == "turf" else "더트"
            print(f"  {lot.lot_no:<3} {lot.name:<18} {lot.sire_name:<16} "
                  f"{surf_kr}/{dist_kr:<8} {lot.starting_bid:>6,}만엔  {status}")

        print()
        if not mandatory:
            print("  0. 경매 없이 넘어가기")
        print("  번호를 입력하면 상세 정보를 볼 수 있습니다.")
        print()
        choice = input("  선택: ").strip()

        if choice == "0" and not mandatory:
            return None

        if choice.isdigit() and 1 <= int(choice) <= len(lots):
            lot = lots[int(choice) - 1]
            if lot.sold:
                print(red("  이미 낙찰된 말입니다.")); time.sleep(0.8); continue

            # 상세 정보
            clear()
            section(f"경매 출품마 #{lot.lot_no} — {lot.name}")
            print(lot.public_info())

            if owner.budget < lot.starting_bid:
                print(red("  ⚠  자금이 부족합니다."))
                pause(); continue

            confirm = input(f"\n  {bold(lot.name)}을(를) {lot.starting_bid:,}만엔에 구매하겠습니까? (y/n): ").strip().lower()
            if confirm == "y":
                owner.budget -= lot.starting_bid
                lot.sold = True
                print(green(f"\n  {lot.name} 구매 완료! 자금 잔액: {owner.budget:,}만엔"))
                time.sleep(1.0)
                return lot.horse
        else:
            print("  올바른 번호를 입력하세요.")


# ────────────────────────────────────────────
# 브리딩 화면
# ────────────────────────────────────────────

# 가상 종마 풀 (G1마 or 가상 명마)
VIRTUAL_SIRES = [
    {"name": "Deep Shadow",    "g1_wins": 7, "specialty": "turf/long",   "fee": 500,
     "desc": "장거리 최강 혈통. 자마의 스태미나가 탁월하다."},
    {"name": "Speed Phantom",  "g1_wins": 5, "specialty": "turf/sprint", "fee": 350,
     "desc": "단거리 혈통의 정점. 순발력을 물려준다."},
    {"name": "Mile Maestro",   "g1_wins": 6, "specialty": "turf/mile",   "fee": 400,
     "desc": "마일 G1 6승. 지구력과 속도의 균형이 뛰어나다."},
    {"name": "Dirt Emperor",   "g1_wins": 4, "specialty": "dirt/intermediate", "fee": 280,
     "desc": "더트 최강. 모래 위의 황제 혈통."},
    {"name": "Classic Legend", "g1_wins": 8, "specialty": "turf/long",   "fee": 700,
     "desc": "3관마 혈통. 최고 잠재력을 물려줄 가능성이 있다."},
    {"name": "Wild Frontier",  "g1_wins": 3, "specialty": "turf/any",    "fee": 180,
     "desc": "범용 혈통. 가성비가 좋다."},
]


def show_breeding(horse: object, owner: Owner, pop: object,
                  ms: object, g1_wins: int) -> Optional[object]:
    """
    브리딩 화면.
    현재 말을 모마로, 가상 종마 중 선택.
    반환: 자마 Horse 객체 (2시즌 후 데뷔) or None
    """
    from models.breeding import BreedingEngine, RetiredHorse
    from models.naming import generate_horse_name, get_random_kanmei

    clear()
    title("🧬  브리딩 (번식 신청)")
    print(f"  {yellow('G1 제패로 브리딩이 잠금해제됐습니다!')}")
    print()
    print(f"  모마(어미): {bold(horse.name)}")
    print(f"  전적: {horse.race_count}전 {horse.win_count}승  상금: {horse.earnings:,}만엔")
    print(f"  현재 자금: {owner.budget:,}만엔")
    print()
    print("  ※ 종마 교배료가 청구됩니다. 자마는 2시즌 후 데뷔합니다.")
    print("  ※ 혈통·기성·특수스킬이 유전됩니다.")
    print()

    line()
    print(f"  {'#':<3} {'종마':<18} {'전문':<16} {'교배료':<10} 설명")
    line()
    for i, sire in enumerate(VIRTUAL_SIRES, 1):
        affordable = green(f"{sire['fee']:,}만엔") if owner.budget >= sire['fee'] else red(f"{sire['fee']:,}만엔")
        print(f"  {i:<3} {sire['name']:<18} {sire['specialty']:<16} {affordable:<18} {sire['desc']}")
    print()
    print("  0. 취소")
    print()

    choice = input("  종마 선택: ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(VIRTUAL_SIRES)):
        return None

    sire_data = VIRTUAL_SIRES[int(choice) - 1]
    if owner.budget < sire_data["fee"]:
        print(red("  ⚠  자금이 부족합니다.")); time.sleep(1.0); return None

    # 자마 이름 생성
    kanmei = get_random_kanmei()
    best_dist = max(horse.pedigree.distance_aptitude,
                    key=horse.pedigree.distance_aptitude.get)
    foal_name = generate_horse_name(sire_data["name"], kanmei, best_dist, "turf")

    confirm = input(f"\n  {sire_data['name']}과 교배하겠습니까? "
                    f"(교배료 {sire_data['fee']:,}만엔) (y/n): ").strip().lower()
    if confirm != "y":
        return None

    owner.budget -= sire_data["fee"]

    # 가상 종마 → RetiredHorse 객체로 변환
    from models.horse import Pedigree, Conformation
    from models.enums import Temperament
    import random

    sire_pedigree = Pedigree(
        sire_name=sire_data["name"],
        dam_name="Unknown",
        surface_aptitude={"turf": 0.85 if "turf" in sire_data["specialty"] else 0.55,
                          "dirt": 0.85 if "dirt" in sire_data["specialty"] else 0.55},
        distance_aptitude={
            "sprint":       0.85 if "sprint" in sire_data["specialty"] else 0.55,
            "mile":         0.85 if "mile"   in sire_data["specialty"] else 0.60,
            "intermediate": 0.80 if "intermediate" in sire_data["specialty"] else 0.60,
            "long":         0.85 if "long"   in sire_data["specialty"] else 0.55,
        },
        potential_ceiling=round(0.75 + sire_data["g1_wins"] * 0.02, 3),
        sire_g1_wins=sire_data["g1_wins"],
    )
    sire_conf = Conformation(
        height=random.uniform(160, 165),
        weight=random.uniform(450, 470),
        stride_length=random.uniform(0.70, 0.90),
        muscle_quality=random.uniform(0.75, 0.90),
        bone_density=random.uniform(0.72, 0.88),
    )
    from models.breeding import RetiredHorse
    sire_retired = RetiredHorse.__new__(RetiredHorse)
    sire_retired.name         = sire_data["name"]
    sire_retired.pedigree     = sire_pedigree
    sire_retired.conformation = sire_conf
    sire_retired.temperament  = Temperament.BRAVE
    sire_retired.race_count   = 30
    sire_retired.win_count    = sire_data["g1_wins"] * 2
    sire_retired.earnings     = sire_data["g1_wins"] * 500
    sire_retired.g1_wins      = sire_data["g1_wins"]
    sire_retired.triple_crown = sire_data["g1_wins"] >= 6
    sire_retired.legacy_skills = []
    sire_retired.stud_value   = round(0.7 + sire_data["g1_wins"] * 0.02, 3)
    sire_retired.offspring_ids = []

    dam_retired = RetiredHorse(horse, pop, g1_wins=g1_wins)

    engine = BreedingEngine()
    foal, report = engine.breed(sire_retired, dam_retired, foal_name)

    # 결과 출력
    clear()
    section("🧬  브리딩 결과")
    print(f"  자마 이름   : {bold(foal_name)}")
    print(f"  부마        : {sire_data['name']}")
    print(f"  모마        : {horse.name}")
    print(f"  마장 적성   : 잔디 {foal.pedigree.surface_aptitude.get('turf', 0):.2f} / "
          f"더트 {foal.pedigree.surface_aptitude.get('dirt', 0):.2f}")
    best_d = max(foal.pedigree.distance_aptitude,
                 key=foal.pedigree.distance_aptitude.get)
    dist_kr = {"sprint":"단거리","mile":"마일",
               "intermediate":"중거리","long":"장거리"}.get(best_d, best_d)
    print(f"  거리 적성   : {dist_kr} (최적)")
    print(f"  기성        : {foal.temperament.value}")
    if foal.special_skills:
        print(f"  유전 스킬   : {', '.join(foal.special_skills)}")
    print()
    ib = report.get("inbreeding", {})
    if ib.get("F", 0) > 0:
        f_val = ib["F"]
        print(f"  {yellow(f'근친교배계수 F={f_val:.3f}')}")
        if ib["F"] >= 0.125:
            print(f"  {red('⚠  근친교배 위험. 부상 확률이 높아집니다.')}")
    print()
    print(f"  {green('2시즌 후 이 말이 데뷔합니다.')}")
    pause()
    return foal


# ────────────────────────────────────────────
# 은퇴 후 처리 — 경매 or 브리딩 자마 인계
# ────────────────────────────────────────────

def handle_retirement(
    horse: object,
    owner: Owner,
    pop: object,
    ms: object,
    g1_wins: int,
    bred_foal: Optional[object],
    triple_crown: bool = False,
    last_jockey: str = "기수",
) -> object:
    """
    말 은퇴 시 호출. 다음 말을 결정해 반환.
    bred_foal이 있으면 자마 계승, 없으면 경매 or 브리딩.
    """
    # 은퇴 헤드라인 (G1 1승 이상 또는 5세 이상)
    if g1_wins >= 1 or horse.age >= 5:
        clear()
        ret_hl = make_retirement_headline(
            horse_name=horse.name, jockey_name=last_jockey,
            age=horse.age, g1_wins=g1_wins,
            total_wins=horse.win_count, total_races=horse.race_count,
            triple_crown=triple_crown,
        )
        print(format_headline(ret_hl))
        pause()

    clear()
    line("═")
    print(f"  🌅  {horse.name}의 경주마 생활이 끝났습니다")
    line("═")
    print(f"\n  최종 성적: {horse.race_count}전 {horse.win_count}승")
    print(f"  총 상금  : {horse.earnings:,}만엔")
    print(f"  G1 제패  : {g1_wins}회")
    print()

    # 브리딩 자마가 대기 중인 경우
    if bred_foal is not None:
        print(f"  {green(f'번식 예약한 자마 {bred_foal.name}이(가) 준비됐습니다!')}")
        print(f"  이 말을 계승하겠습니까?")
        print()
        print(f"  1. {bred_foal.name} 데뷔 (자마 계승)")
        print(f"  2. 경매에서 새 말 구매")
        print()
        ch = input("  선택: ").strip()
        if ch == "1":
            bred_foal.age = 2
            print(green(f"\n  {bred_foal.name} — 클래식 세대의 새 주인공입니다！"))
            time.sleep(1.2)
            return bred_foal

    # 경매로 새 말 구매
    breeding_unlocked = "breeding" in ms.unlocked_features()
    print(f"  자금: {owner.budget:,}만엔")
    print()

    if breeding_unlocked:
        print("  1. 경매에서 새 말 구매")
        print("  2. 지금 브리딩 신청 (자마는 2시즌 후 데뷔)")
        print()
        ch = input("  선택: ").strip()
        if ch == "2":
            foal = show_breeding(horse, owner, pop, ms, g1_wins)
            if foal:
                # 자마가 준비될 때까지 임시로 경매에서 브리지 말 구매
                print(f"\n  {yellow('자마가 태어났습니다. 성장할 때까지 경매에서 브리지 마를 구매합니다.')}")
                pause()
                bridge = show_auction(owner, mandatory=True)
                return bridge  # 브리지 마로 플레이, 자마는 별도 관리 (추후 확장)
    
    new_horse = show_auction(owner, mandatory=True)
    if new_horse is None:
        # 극단적 자금 부족 — 가장 저렴한 말 자동 배정
        from models.auction import generate_auction_lot
        emergency = generate_auction_lot(1, max(200, owner.budget))
        owner.budget -= min(emergency.starting_bid, owner.budget)
        new_horse = emergency.horse
        print(yellow(f"  자금이 부족하여 {new_horse.name}이(가) 배정됐습니다."))
        time.sleep(1.0)

    return new_horse
    hired = {}
    clear()
    title("🏇  기수 영입  (최대 3명)")
    print()
    print("  기수는 레이스 직전에 누구를 배정할지 선택합니다.")
    print("  유형이 다른 기수를 보유해두면 상황에 따라 교체할 수 있습니다.")
    print()

    for slot in range(1, 4):
        while True:
            clear()
            title(f"🏇  기수 영입  ({slot}번째 / 최대 3명)")
            print(f"  현재 자금: {bold(f'{owner.budget:,}만엔')}")
            print(f"  영입된 기수: {len(hired)}명")
            print()

            # 기수 유형 설명
            for jtype, desc in JOCKEY_TYPE_DESC.items():
                print(f"  {desc}")
            print()

            line()
            print(f"  {'#':<3} {'이름':<16} {'평판':<10} {'주급':<8} {'유형':<8} {'각질':<6} 소개")
            line()

            for i, (name, rep, salary, jtype, pace, intro) in enumerate(JOCKEY_POOL, 1):
                already = "✅" if any(j.name == name for j in hired.values()) else "  "
                affordable = green(f"{salary}만엔") if owner.budget >= salary * 4 else red(f"{salary}만엔")
                type_short = {"controller":"제어","pusher":"강완","tactician":"전술"}.get(jtype.value, "?")
                print(f"  {already}{i:<2} {name:<16} {_star(rep):<10} "
                      f"{affordable:<16} {type_short:<8} {pace:<6} {intro[:22]}")

            print()
            if slot > 1:
                print("  0. 영입 완료 (더 이상 고용하지 않음)")
            print()
            choice = input(f"  영입할 기수 번호 (1-7{', 0=완료' if slot>1 else ''}): ").strip()

            if choice == "0" and slot > 1:
                return hired

            if not choice.isdigit() or not (1 <= int(choice) <= len(JOCKEY_POOL)):
                print(red("  올바른 번호를 입력하세요."))
                time.sleep(0.8)
                continue

            idx  = int(choice) - 1
            name, rep, salary, jtype, pace, intro = JOCKEY_POOL[idx]

            if any(j.name == name for j in hired.values()):
                print(yellow("  이미 영입된 기수입니다."))
                time.sleep(0.8)
                continue

            # 상세 화면
            clear()
            section(f"기수 상세 — {name}")
            print(f"  평판    : {_star(rep)}  ({rep:.2f})")
            print(f"  주급    : {salary}만엔 / 주")
            print(f"  유형    : {JOCKEY_TYPE_DESC[jtype]}")
            print(f"  선호 각질: {pace}")
            print()
            print(f"  \"{intro}\"")
            print()
            print(f"  {yellow('※ 실제 제어력·채찍 타이밍은 레이스를 통해 드러납니다')}")
            print(f"  {yellow('※ 말과 함께 레이스를 거듭할수록 궁합이 쌓입니다')}")
            print()

            if owner.budget < salary * 4:
                print(red(f"  ⚠  자금 부족."))
                pause("  [Enter] 돌아가기...")
                continue

            confirm = input(f"  {bold(name)}을(를) 영입하겠습니까? (y/n): ").strip().lower()
            if confirm == "y":
                jid = f"j_{idx}"
                hired[jid] = Jockey(jid, name, salary, rep, jtype, pace)
                print(green(f"\n  {name} 영입 완료!"))
                time.sleep(0.8)
                break

        if len(hired) >= 3:
            break

    return hired


# ────────────────────────────────────────────
# 게임 초기화
# ────────────────────────────────────────────

def _apply_temperament_bonus(horse) -> None:
    """
    기성에 따른 초기 스탯 보정 + 훈련 배율 설정.
    TurnManager에서 training_mult에도 이 값을 반영한다.
    """
    t = horse.temperament
    if t == Temperament.HOT:
        # 다혈질: 스피드+, 피로 빠름, 이벤트 多
        horse._speed        = min(horse.speed_ceiling(), horse.speed + 2.0)
        horse.mental_state  = max(40.0, horse.mental_state - 10.0)
        horse._temp_train_mult = 1.15   # 훈련 효율 +15%
        horse._temp_fatigue_mult = 1.20  # 피로 누적 +20%
        horse._temp_guts_bonus   = 0.08  # 근성 발동 확률 +8%
    elif t == Temperament.CALM:
        # 냉정: 균형, 기복 없음
        horse._temp_train_mult   = 1.00
        horse._temp_fatigue_mult = 0.90
        horse._temp_guts_bonus   = 0.00
    elif t == Temperament.BRAVE:
        # 담력: G1 보너스, 밀집 레이스 강함
        horse._temp_train_mult   = 1.05
        horse._temp_fatigue_mult = 0.95
        horse._temp_guts_bonus   = 0.05
        horse._big_race_bonus    = 2.0   # G1에서 speed +2
    elif t == Temperament.NERVOUS:
        # 예민: 훈련 효율 최강, 멘탈 관리 필수
        horse._speed        = min(horse.speed_ceiling(), horse.speed + 1.0)
        horse._temp_train_mult   = 1.20  # 훈련 효율 +20%
        horse._temp_fatigue_mult = 1.10
        horse._temp_guts_bonus   = 0.03
        horse._incident_rate     = 1.40  # 돌발 확률 +40%
    elif t == Temperament.LAZY:
        # 게으름: 훈련 효율 낮음, 레이스 후반 폭발
        horse._temp_train_mult   = 0.85
        horse._temp_fatigue_mult = 0.75  # 피로 회복 빠름
        horse._temp_guts_bonus   = 0.12  # 근성 발동 확률 최강
        horse._late_burst        = 3.0   # 직선 후반 speed 보너스
    else:
        horse._temp_train_mult   = 1.00
        horse._temp_fatigue_mult = 1.00
        horse._temp_guts_bonus   = 0.00


def setup_game():
    clear()
    title("🏇  경마 타이쿤  — 당신의 왕조를 건설하세요")
    print()
    print("  안녕하세요, 마주님.")
    print("  오늘부터 당신의 경마 인생이 시작됩니다.")
    print()

    owner_name = input("  마주 이름을 정해주세요: ").strip() or "마주"
    stable     = input("  마사 이름: ").strip() or "사쿠라 목장"
    print()

    # ── 말 선택 화면 ─────────────────────────────
    clear()
    title("🐴  말 선택 — 당신의 첫 번째 파트너")
    print()
    print("  혈통서와 마체 검사 결과입니다.")
    print("  잠재력은 직접 키워봐야 알 수 있습니다.")
    print()

    # 후보마 5두 생성
    CANDIDATE_SIRES = [
        ("Deep Impact",  "장거리·중거리 최강 혈통. 스태미나가 탁월하다.",
         {"turf":0.90,"dirt":0.40}, {"sprint":0.55,"mile":0.78,"intermediate":0.90,"long":0.88}),
        ("Kitasan Black","중거리 만능. 균형 잡힌 능력. 클래식에 강하다.",
         {"turf":0.85,"dirt":0.55}, {"sprint":0.60,"mile":0.82,"intermediate":0.88,"long":0.72}),
        ("Lord Kanaloa", "단거리 최강 혈통. 폭발적인 스피드.",
         {"turf":0.88,"dirt":0.52}, {"sprint":0.95,"mile":0.80,"intermediate":0.62,"long":0.45}),
        ("Duramente",    "클래식 혈통. 더비 적성 탁월.",
         {"turf":0.87,"dirt":0.48}, {"sprint":0.58,"mile":0.75,"intermediate":0.90,"long":0.78}),
        ("Gold Ship",    "장거리 기인. 기복이 있지만 최고조엔 누구도 못 막는다.",
         {"turf":0.82,"dirt":0.50}, {"sprint":0.50,"mile":0.68,"intermediate":0.82,"long":0.95}),
    ]

    candidates = []
    for i, (sire, desc, surf, dist) in enumerate(CANDIDATE_SIRES):
        potential = round(random.uniform(0.70, 0.94), 2)
        pedigree = Pedigree(
            sire_name=sire, dam_name=random.choice(
                ["Air Groove","Admire Madre","Haru Urara","Fine Motion","Seeking the Pearl"]),
            surface_aptitude=surf,
            distance_aptitude=dist,
            potential_ceiling=potential,
            sire_g1_wins=random.randint(3,9),
        )
        height  = round(random.uniform(158.0, 166.0), 1)
        weight  = round(random.uniform(440.0, 470.0), 1)
        stride  = round(random.uniform(0.70, 0.90), 2)
        muscle  = round(random.uniform(0.68, 0.88), 2)
        bone    = round(random.uniform(0.70, 0.85), 2)
        conf = Conformation(height, weight, stride, muscle, bone)
        # 임시 이름 (선택 후 바꿈)
        cand = Horse(f"후보 {i+1}", 2, pedigree, conf, Temperament.HOT)
        cand._candidate_sire = sire
        cand._candidate_desc = desc
        cand._candidate_best_dist = max(dist, key=dist.get)
        cand._candidate_best_surf = max(surf, key=surf.get)
        cand._potential = potential
        candidates.append(cand)

    # 표 표시
    dist_kr = {"sprint":"단거리","mile":"마일","intermediate":"중거리","long":"장거리"}
    surf_kr = {"turf":"잔디","dirt":"더트"}
    line()
    print(f"  {'#':<3} {'부마':<16} {'최적 거리':<10} {'최적 마장':<8} {'체고':<8} {'골격'}")
    line()
    for i, c in enumerate(candidates, 1):
        bd = dist_kr.get(c._candidate_best_dist, c._candidate_best_dist)
        bs = surf_kr.get(c._candidate_best_surf, c._candidate_best_surf)
        print(f"  {i:<3} {c._candidate_sire:<16} {bd:<10} {bs:<8} "
              f"{c.conformation.height:.0f}cm  골밀도:{c.conformation.bone_density:.2f}")
    print()
    for i, c in enumerate(candidates, 1):
        print(f"  {i}. {c._candidate_desc}")
    print()

    while True:
        ch = input("  마음에 드는 말을 선택하세요 (1~5): ").strip()
        if ch.isdigit() and 1 <= int(ch) <= len(candidates):
            horse = candidates[int(ch)-1]
            break
        print("  올바른 번호를 입력해주세요.")

    # 이름 붙이기
    print()
    print(f"  {bold(horse._candidate_sire)} 혈통의 말을 선택했습니다.")
    horse_name = input("  이 말의 이름을 지어주세요: ").strip()
    if not horse_name:
        horse_name = random.choice(["사쿠라드림","골든플래시","스타라이너","블루다이아","레인보우킹"])
    horse.name = horse_name
    horse._name = horse_name  # 내부 참조용

    # 기성 선택 (강화)
    print()
    clear()
    title(f"🐴  {horse_name} — 기성(性格) 선택")
    print()
    print("  기성은 훈련 반응, 레이스 패턴, 돌발 이벤트 발생률에 영향을 줍니다.")
    print()

    TEMPERAMENTS = [
        ("1", Temperament.HOT,     "다혈질 (HOT)",
         "훈련 효율 +15%  |  정신 이벤트 多  |  피로 빠름  |  폭발력 최강\n"
         "     레이스에서 앞을 보면 억제하기 어렵다. 기수 실력이 중요하다."),
        ("2", Temperament.CALM,    "냉정 (CALM)",
         "기복 없음        |  안정적 성장    |  피로 보통  |  꾸준한 타입\n"
         "     어떤 상황에서도 흔들리지 않는다. 초보 마주에게 추천."),
        ("3", Temperament.BRAVE,   "담력 (BRAVE)",
         "대레이스 강함    |  밀집 레이스 최강 |  긴장 적음 |  G1 특화\n"
         "     큰 무대일수록 더 빛난다. 클래식 도전에 최적."),
        ("4", Temperament.NERVOUS, "예민 (NERVOUS)",
         "훈련 효율 +20%  |  컨디션 관리 중요 |  멘탈 케어 필수\n"
         "     최고의 잠재력. 단, 관리를 소홀히 하면 실력이 안 나온다."),
        ("5", Temperament.LAZY,    "게으름 (LAZY)",
         "훈련 효율 낮음  |  레이스에서 불이 붙으면 역전  |  피로 회복 빠름\n"
         "     평상시엔 느려 보이지만 진짜 실력은 레이스에서 나온다."),
    ]

    for num, temp, label, desc in TEMPERAMENTS:
        print(f"  {num}. {bold(label)}")
        print(f"     {desc}")
        print()

    while True:
        tc = input("  선택 (1~5): ").strip()
        match = [(t,l) for n,t,l,_ in TEMPERAMENTS if n==tc]
        if match:
            horse.temperament = match[0][0]
            print()
            print(f"  {bold(horse_name)} — {match[0][1]} 기성으로 확정되었습니다.")
            break
        print("  1~5 중에서 선택해주세요.")

    time.sleep(0.8)

    # 기성별 초기 스탯 보정 적용
    _apply_temperament_bonus(horse)

    print()
    print(f"  {green(bold(f'{stable} 출범！'))}")
    print(f"  파트너: {bold(horse_name)}  기성: {bold(horse.temperament.value)}")
    time.sleep(1.2)

    # ── 가상 JRA 세계 초기화 ──
    vworld = VirtualWorld()
    owner  = Owner("p1", owner_name, stable, budget=5_000)

    # ── FM 스탯 스태프 영입 ──
    clear()
    trainer = hire_trainer_vm(owner, vworld)
    groom   = hire_groom(owner)
    jockeys = hire_jockeys_vm(owner, vworld)

    calendar = []
    for r in RACE_CALENDAR:
        race_obj = Race(
            race_id=r.race_id, name=r.name,
            grade=r.grade, surface=r.surface,
            distance_m=r.distance_m, field_size=r.field_size,
            age_min=r.min_age, age_max=r.max_age,
            is_classic=r.is_classic,
        )
        race_obj.venue_key   = r.venue_key
        race_obj.prize_base  = r.prize_base
        race_obj.description = r.description
        race_obj.venue       = r.venue
        calendar.append(race_obj)

    tm  = TurnManager(horse, trainer, groom, owner, jockeys, calendar)
    pop = PopularityManager(horse.name, charisma=round(random.uniform(0.3, 0.85), 3))
    ms  = MilestoneTracker()
    rivals  = RivalSystem()
    events  = EventEngine()
    cardgen = RaceCardGenerator()

    init_db()

    return horse, owner, trainer, groom, jockeys, tm, pop, ms, rivals, events, cardgen, vworld


# ────────────────────────────────────────────
# 주간 리포트 출력
# ────────────────────────────────────────────

def show_report(tm, horse, owner, pop, rival_news: list = None):
    report = tm.generate_report()
    report._rival_news = rival_news or []
    clear()

    print(f"\n  {'═'*50}")
    print(f"  🏇  시즌 {report.season}  /  {report.week}주차")
    print(f"  💰 자금: {bold(f'{report.budget:,}만엔')}  "
          f"  🌟 명성: {bold(report.fame_tier)}")
    print(f"  🐴 {bold(horse.name)}  |  {pop.popularity_label()}")
    print(f"  {'═'*50}\n")

    # 어드바이저 메시지
    print(bold("  📋 이번 주 리포트"))
    line()
    for m in report.messages:
        icon = red("🚨") if m.urgency == "긴급" else (
               yellow("⚠ ") if m.urgency == "주의" else "  ")
        print(f"  {icon} [{m.sender}]")
        print(f"     {m.content[:65]}")
        print(f"     {cyan('→')} 추천: {m.suggested_action}")
        print()

    # 근성 힌트
    hint = horse.guts_hint()
    if "알 수 없습니다" not in hint:
        print(f"  ✨ {yellow(hint)}\n")

    # 출전 가능 레이스
    if report.available_races:
        print(bold("  🏁 출전 가능 레이스"))
        line()
        for i, r in enumerate(report.available_races, 1):
            grade_str = r["grade"].upper()
            grade_color = red if r["grade"] in ("g1",) else (
                          yellow if r["grade"] in ("g2","g3") else str)
            print(f"  {i}. {grade_color(bold(r['name'])):<30}  "
                  f"[{grade_str}]  "
                  f"{r.get('venue_short','?')} {r['distance_m']}m  "
                  f"상금: {r.get('prize_base',0):,}만엔")
        print()

    # 라이벌 주간 뉴스 (show_report 내에서 직접 출력)
    rival_news = getattr(report, '_rival_news', [])
    if rival_news:
        print(bold("  📰 경마계 소식"))
        line()
        for n in rival_news:
            print(f"  {n}")
        print()

    return report


# ────────────────────────────────────────────
# 말 현황 출력
# ────────────────────────────────────────────

def show_horse_status(horse):
    clear()
    section(f"🐴  {horse.name}  현재 상태")

    spd_bar  = make_bar(horse.speed, horse.speed_ceiling())
    stam_bar = make_bar(horse.stamina, horse.stamina_ceiling())
    fit_bar  = make_bar(horse.fitness, 100)
    fat_bar  = make_bar(horse.fatigue, 100, invert=True)

    print(f"  스피드    {spd_bar}  {horse.speed:.1f}/{horse.speed_ceiling():.1f}")
    print(f"  지구력    {stam_bar}  {horse.stamina:.1f}/{horse.stamina_ceiling():.1f}")
    print(f"  가속력    {'█'*int(horse.acceleration/5):<20}  {horse.acceleration:.1f}")
    print()
    print(f"  컨디션    {fit_bar}  {horse.fitness:.0f}/100")
    print(f"  피로도    {fat_bar}  {horse.fatigue:.0f}/100")
    print(f"  심리      {'█'*int(horse.mental_state/5):<20}  {horse.mental_state:.0f}/100")
    print()
    print(f"  기성:  {bold(horse.temperament.value)}")
    print(f"  최적:  {'잔디' if horse.pedigree.best_surface()=='turf' else '더트'} / "
          f"{horse.pedigree.best_distance()}")
    print(f"  전적:  {horse.race_count}전 {horse.win_count}승  "
          f"상금: {horse.earnings:,}만엔")
    if horse.special_skills:
        print(f"  스킬:  {', '.join(horse.special_skills)}")
    print(f"\n  {yellow(horse.guts_hint())}")
    print()
    pause()


def make_bar(value, maximum, width=20, invert=False):
    if maximum == 0:
        return "─" * width
    ratio = min(1.0, value / maximum)
    filled = int(ratio * width)
    bar = "█" * filled + "░" * (width - filled)
    if invert:
        bar = "░" * filled + "█" * (width - filled) if ratio > 0.6 else bar
    return bar


# ────────────────────────────────────────────
# 액션 선택
# ────────────────────────────────────────────

def choose_action(report, horse, jockeys, owner=None):
    """행동 선택 화면 — 훈련 9종 + 레이스 출전"""

    # 말 적성 기반 추천 훈련 계산
    best_dist = horse.pedigree.best_distance()
    best_surf = horse.pedigree.best_surface()
    dirt_apt  = horse.pedigree.surface_aptitude.get("dirt", 0.55)
    sprint_apt= horse.pedigree.distance_aptitude.get("sprint", 0.60)
    long_apt  = horse.pedigree.distance_aptitude.get("long", 0.60)

    clear()
    title(f"🎯  {horse.name}  ({horse.age}세)  — 이번 주 행동 선택")
    print(f"  피로: {red(f'{horse.fatigue:.0f}') if horse.fatigue > 60 else yellow(f'{horse.fatigue:.0f}')}  "
          f"컨디션: {green(f'{horse.fitness:.0f}')}  "
          f"정신력: {horse.mental_state:.0f}")
    print()
    line()
    print(bold("  [ 기본 훈련 ]"))
    print("  1. 갤럽 훈련         스피드 ↑↑↑  지구력 ↑")
    print("  2. 인터벌 훈련       지구력 ↑↑↑  스피드 ↑")
    print("  3. 게이트 훈련       가속력 ↑↑   출발 개선")
    print("  4. 트랙 워크         전체 균형↑  실전 감각↑")
    print()
    print(bold("  [ 특화 훈련 ]"))

    sprint_rec = "  ← 추천" if best_dist == "sprint" else ""
    long_rec   = "  ← 추천" if best_dist == "long"   else ""
    dirt_rec   = "  ← 추천" if best_surf == "dirt"   else ""

    print(f"  A. 단거리 대시       스피드 ↑↑↑↑  단거리 적성↑  피로↑↑{sprint_rec}")
    print(f"  B. 장거리 캔터       지구력 ↑↑↑↑  장거리 적성↑  피로↓{long_rec}")
    print(f"  C. 멘탈 케어         정신력 ↑↑↑   피로 회복↑↑")
    print(f"  D. 더트 훈련         가속력 ↑↑    더트 적성↑↑{dirt_rec}")
    print(f"  E. 합동 훈련         전체 균형↑   기수 궁합↑↑")
    print()
    print("  5. 휴양              피로 회복")
    print()

    if report.available_races:
        print(f"  {'─'*50}")
        print(bold(f"  🏁  출전 가능 레이스"))
        print(f"  {'─'*50}")
        for i, r in enumerate(report.available_races, 6):
            grade_color = {
                "g1": green, "g2": cyan, "g3": yellow,
            }.get(r.get("grade",""), str)
            venue = r.get("venue_short", "")
            dist  = r.get("distance_m", "")
            prize = r.get("prize_base", 0)
            print(f"  {i}. {grade_color(r['grade'].upper()):<8} "
                  f"{r['name']:<20} {venue} {dist}m  "
                  f"상금:{prize:,}만")

        # 잠긴 레이스 미리보기
        try:
            locked = tm.get_locked_races()
            if locked:
                print(f"  {'─'*50}")
                for race_obj, reason in locked[:3]:
                    print(f"  🔒 [{race_obj.grade.value.upper()}] {race_obj.name:<18} → {reason}")
        except Exception:
            pass

        print(f"  {'─'*50}")
        print(f"  {yellow('0. 이번 주 레이스 패스')}")

    print("  9. 말 현황 보기")
    print("  S. 마구 전체 보기    (복수 말 관리)")
    if owner.budget >= 3000:
        print(f"  M. {green('두 번째 말 구매')}  (자금 3,000만엔 이상)")
    print(f"  {cyan('V. 게임 저장')}")
    print()

    training_map = {
        "1": TrainingType.GALLOP,
        "2": TrainingType.INTERVAL,
        "3": TrainingType.GATE,
        "4": TrainingType.TRACK_WORK,
        "5": TrainingType.REST,
        "a": TrainingType.SPRINT_DASH,
        "b": TrainingType.LONG_CANTER,
        "c": TrainingType.MENTAL_CARE,
        "d": TrainingType.DIRT_TRAINING,
        "e": TrainingType.JOINT_TRAINING,
        # 대문자도 허용
        "A": TrainingType.SPRINT_DASH,
        "B": TrainingType.LONG_CANTER,
        "C": TrainingType.MENTAL_CARE,
        "D": TrainingType.DIRT_TRAINING,
        "E": TrainingType.JOINT_TRAINING,
    }

    while True:
        choice = input("  선택: ").strip()

        if choice in training_map:
            return PlayerAction(training_type=training_map[choice])

        elif choice == "0" and report.available_races:
            # 레이스 패스 — 휴양으로 처리
            print(f"\n  {yellow('이번 주 레이스를 패스합니다. 컨디션 조정 기간으로 활용합니다.')}")
            return PlayerAction(training_type=TrainingType.REST)

        elif choice == "9":
            return "status"

        elif choice.upper() == "S":
            return "stable"

        elif choice.upper() == "M":
            return "buy_horse"

        elif choice.upper() == "V":
            return "save"

        elif choice.isdigit() and int(choice) >= 6:
            idx = int(choice) - 6
            if idx < len(report.available_races):
                race_info = report.available_races[idx]

                # 레이스 상세 정보 표시
                clear()
                section(f"📋  {race_info['name']} 상세")
                venue_intro = race_info.get("venue_intro", "")
                if venue_intro:
                    print(f"  📍 {venue_intro}")
                print(f"  등급   : {green(race_info['grade'].upper())}")
                print(f"  거리   : {race_info.get('distance_m', '?')}m")
                print(f"  경마장 : {race_info.get('venue_name', '?')}")
                print(f"  출전마 : {race_info.get('field_size', '?')}두")
                print(f"  기준상금: {race_info.get('prize_base', 0):,}만엔")
                desc = race_info.get("description", "")
                if desc:
                    print(f"\n  {yellow(desc)}")
                print()

                # 기수 선택
                print("  기수를 선택하세요:")
                jlist = list(jockeys.items())
                for i, (jid, j) in enumerate(jlist, 1):
                    affinity = horse.jockey_affinity.get(jid, 0.5)
                    aff_str  = f"궁합:{affinity:.2f}"
                    print(f"  {i}. {j.name:<16} "
                          f"{j.jockey_type.value:<12} "
                          f"승률:{j.win_rate*100:.0f}%  {aff_str}")
                print("  0. 취소 (출전 안 함)")
                print()
                jchoice = input("  기수 선택: ").strip()
                if jchoice == "0":
                    continue
                if jchoice.isdigit() and 1 <= int(jchoice) <= len(jlist):
                    jid     = jlist[int(jchoice)-1][0]
                    jockey  = jlist[int(jchoice)-1][1]
                    odds    = race_info.get("odds", 5.0)
                    # 패독 점검
                    go = show_paddock(horse, jockey, race_info["name"], odds)
                    if not go:
                        print(f"\n  {yellow('출전을 취소했습니다. 이번 주는 휴양합니다.')}")
                        time.sleep(0.8)
                        return PlayerAction(training_type=TrainingType.REST)
                    return PlayerAction(
                        training_type=TrainingType.GALLOP,
                        enter_race_id=race_info["race_id"],
                        jockey_id=jid,
                    )
        print("  다시 선택해주세요.")


# ────────────────────────────────────────────
# 턴 결과 출력
# ────────────────────────────────────────────

def show_turn_result(result, guts_narrative, new_milestones, pop_label):
    clear()
    section("📊  이번 주 결과")

    td = result.training_delta
    if td.get("speed_gained", 0) > 0 or td.get("stamina_gained", 0) > 0:
        spd_g  = td["speed_gained"]
        stam_g = td["stamina_gained"]
        acc_g  = td["acceleration_gained"]
        print(f"  스피드  {green(f'+{spd_g:.2f}')}")
        print(f"  지구력  {green(f'+{stam_g:.2f}')}")
        print(f"  가속력  {green(f'+{acc_g:.2f}')}")

        # 조교 품질 코멘트
        total_gain = spd_g + stam_g
        if total_gain >= 3.0:
            comment = green("✨ 오늘 조교는 특별했습니다. 평소보다 월등한 움직임！")
        elif total_gain >= 1.5:
            comment = yellow("👍 좋은 조교였습니다. 착실히 성장하고 있습니다.")
        elif total_gain >= 0.5:
            comment = "📈 평범한 조교. 꾸준함이 쌓입니다."
        else:
            comment = yellow("⚠  오늘은 몸이 무거웠습니다. 피로를 확인하세요.")
        print(f"\n  {comment}")
    else:
        fat_rec = td.get("fatigue_recovered", 0)
        if fat_rec >= 15:
            print(f"  {green('충분한 휴양')} — 피로가 크게 회복됐습니다. (+{fat_rec:.0f})")
        else:
            print(f"  {yellow('휴양')} — 피로 회복 중 (+{fat_rec:.0f})")

    print(f"  피로도: {td['fatigue_now']:.0f}   컨디션: {td['fitness_now']:.0f}")

    # 돌발 행동
    for inc in result.incidents:
        print(f"\n  {yellow('⚡')} {inc}")

    # 레이스 결과
    if result.race_result:
        rr = result.race_result
        print()
        line()
        print(f"  🏁  {bold(rr.get('race_name',''))}")
        pos = rr.get("finish_pos", 0)
        field = rr.get("field_size", 0)
        prize = rr.get("prize", 0)

        if pos == 1:
            print(f"  {green(bold('🏆 우승!!!'))}  {field}두 중 1착")
        elif pos <= 3:
            print(f"  {yellow(f'  {pos}착')} / {field}두  입상!")
        else:
            print(f"  {pos}착 / {field}두")

        if prize > 0:
            print(f"  상금: {green(f'{prize:,}만엔')}")

        for inc in rr.get("incidents", []):
            print(f"\n  {red('【이벤트】')} {inc[:70]}")

        if guts_narrative:
            print(f"\n  {yellow('✦ ')} {guts_narrative}")

    # 마일스톤 달성
    for m in new_milestones:
        print()
        line("★")
        print(f"  {green('🎉 마일스톤 달성!')}  {bold(m['name'])}")
        reward = m.get("reward", {})
        if reward.get("budget"):
            print(f"  보상: +{reward['budget']:,}만엔")
        if reward.get("fame"):
            print(f"  명성: +{reward['fame']}")
        if reward.get("unlock"):
            unlock_msg = yellow(f'잠금 해제: {reward["unlock"]}')
            print(f"  {unlock_msg}  🔓")
        line("★")

    # 시즌 종료
    if result.season_ended:
        print()
        line("═")
        print(f"  {bold('🌸 시즌 종료!')}")
        line("═")

    # 은퇴
    if result.horse_retired:
        print()
        line("═")
        print(f"  {yellow(f'🌅 {result.retirement_reason}')}")
        print(f"  이 말의 이야기는 끝났습니다.")
        print(f"  브리딩으로 혈통을 이어가세요.")
        line("═")

    print()
    pause()
    return result.horse_retired


# ────────────────────────────────────────────
# 메인 게임 루프
# ────────────────────────────────────────────
# 실황 레이스 (출마표 + 해설 + 라이벌)
# ────────────────────────────────────────────

def show_paddock_check(horse, jockey, race_info) -> bool:
    """
    레이스 시작 직전 패독 점검 화면.
    말의 상태를 보고 출전 여부를 최종 결정한다.
    반환: True = 출전, False = 취소
    """
    clear()
    line("═")
    print(f"  🏇  パドック (패독) — 출전 직전 점검")
    line("═")
    print()

    race_name = race_info.name if hasattr(race_info,'name') else race_info.get('name','?')
    grade     = race_info.grade.value if hasattr(race_info,'grade') else race_info.get('grade','?')
    distance  = race_info.distance_m if hasattr(race_info,'distance_m') else race_info.get('distance_m',2000)
    print(f"  레이스 : {race_name} [{grade.upper()}]  {distance}m")
    print(f"  기수   : {jockey.name}")
    print()
    print(f"  {bold(horse.name)} 의 현재 상태:")
    print()

    # 컨디션
    fitness = horse.fitness
    fit_bar = int(fitness / 5)
    fit_label = (
        green("최고") if fitness >= 85 else
        cyan("양호") if fitness >= 70 else
        yellow("보통") if fitness >= 50 else
        red("저조")
    )
    print(f"  컨디션 : {'█'*fit_bar}{'░'*(20-fit_bar)} {fit_label}  ({fitness:.0f}/100)")

    # 피로
    fatigue = horse.fatigue
    fat_bar = int(fatigue / 5)
    fat_label = (
        green("쾌적") if fatigue < 25 else
        cyan("괜찮음") if fatigue < 50 else
        yellow("주의") if fatigue < 75 else
        red("위험")
    )
    print(f"  피로도 : {'█'*fat_bar}{'░'*(20-fat_bar)} {fat_label}  ({fatigue:.0f}/100)")

    # 정신력
    mental = horse.mental_state
    men_bar = int(mental / 5)
    men_label = (
        green("의욕적") if mental >= 80 else
        cyan("안정") if mental >= 60 else
        yellow("불안") if mental >= 40 else
        red("산만")
    )
    print(f"  정신력 : {'█'*men_bar}{'░'*(20-men_bar)} {men_label}  ({mental:.0f}/100)")

    print()

    # 조교사 코멘트
    if fitness >= 80 and fatigue < 30:
        comment = "최고의 상태입니다. 자신 있게 보내십시오."
        comment_color = green
    elif fitness >= 60 and fatigue < 50:
        comment = "괜찮은 상태입니다. 무난한 레이스가 가능합니다."
        comment_color = cyan
    elif fatigue >= 70:
        comment = "피로도가 높습니다. 무리하면 부상 위험이 있습니다."
        comment_color = red
    elif fitness < 50:
        comment = "컨디션이 좋지 않습니다. 좀 더 휴식이 필요해 보입니다."
        comment_color = yellow
    else:
        comment = "보통의 상태입니다. 결과는 레이스에 따라 다를 것입니다."
        comment_color = str

    print(f"  💬 조교사 코멘트:")
    print(f"     {comment_color(comment)}")
    print()

    # 위험 경고
    warnings = []
    if fatigue >= 75:
        warnings.append(f"⚠️  높은 피로도 — 부상 확률 +{int((fatigue-50)*0.4)}%")
    if fitness < 40:
        warnings.append("⚠️  낮은 컨디션 — 본 실력의 70% 이하로 달릴 수 있습니다")
    if mental < 40:
        warnings.append("⚠️  불안정한 정신 상태 — 출발이 좋지 않을 수 있습니다")
    if warnings:
        for w in warnings:
            print(f"  {red(w)}")
        print()

    print(f"  1. 출전 강행")
    print(f"  0. 출전 취소 (휴양으로 전환)")
    print()
    while True:
        ch = input("  선택: ").strip()
        if ch == "1":
            return True
        if ch == "0":
            print(yellow(f"\n  출전을 취소합니다. 다음 기회를 노립니다."))
            time.sleep(0.8)
            return False


def run_race_with_broadcast(
    horse, owner, jockeys,
    race_info, jockey_id,
    rivals_sys, cardgen, pop=None,
):
    """
    7단계 레이스 중계:
    [1] 게이트 전 소개  [2] 1코너  [3] 2코너  [4] 3코너
    [5] 4코너          [6] 최종직선 [7] 결착 후
    """
    from models.race import RaceEntry, RaceSimulator
    from models.race_narrative import NarrativeGenerator
    from models.ai_commentary import RaceCommentary

    jockey = jockeys.get(jockey_id)
    if not jockey:
        return None

    surface = race_info.surface

    # ── 라이벌 선정 ─────────────────────────────
    rival_entries_raw = rivals_sys.get_rivals_for_race(
        race_info.grade.value, race_info.distance_m,
        surface.value, race_info.field_size
    )
    rival_dicts = []
    for rh, ro in rival_entries_raw:
        rival_dicts.append({
            "name":   rh.name,
            "jockey": f"{ro.name}마사 기수",
            "speed":  rh.race_score(race_info.distance_m, surface.value),
            "owner":  ro.name,
        })

    # ── 출마표 생성 ─────────────────────────────
    affinity     = horse.jockey_affinity.get(jockey_id, 0.5)
    player_speed = horse.race_day_speed(surface, jockey_id)
    card         = cardgen.generate(
        race_name=race_info.name,
        grade=race_info.grade.value,
        distance_m=race_info.distance_m,
        surface=surface.value,
        player_horse=horse.name,
        player_jockey=jockey.name,
        player_speed=player_speed,
        rival_entries=rival_dicts,
        field_size=race_info.field_size,
    )
    player_card = card.player_entry()
    gate_no  = player_card.gate_no  if player_card else 1
    pop_rank = player_card.popularity if player_card else 5
    odds     = player_card.odds      if player_card else 5.0
    weight   = player_card.weight_kg if player_card else 55.0
    gate_bonus     = cardgen.player_gate_effect(gate_no, race_info.distance_m)
    weight_pen     = cardgen.weight_penalty(weight, race_info.grade.value)
    charisma_bonus = (pop.race_day_charisma_bonus() * 2.0) if pop else 0.0
    prize_mult     = pop.upset_prize_multiplier() if pop else 1.0
    big_race_bonus = 0.0
    if race_info.grade.value == "g1":
        big_race_bonus = getattr(jockey, "big_race_skill", 0.0) * 3.0

    # ── 레이스 시뮬 ─────────────────────────────
    sim = RaceSimulator()
    player_entry = RaceEntry(
        horse_id=horse.name, horse_name=horse.name,
        temperament=horse.temperament.value,
        base_speed=max(1.0, player_speed + gate_bonus + weight_pen + big_race_bonus + charisma_bonus),
        base_stamina=horse.race_day_stamina(race_info.distance_m),
        acceleration=horse.acceleration,
        guts=horse._guts,
        fitness=horse.fitness, fatigue=horse.fatigue,
        mental_state=horse.mental_state,
        bone_density=horse.conformation.bone_density,
        special_skills=horse.special_skills,
        jockey_id=jockey_id, jockey_type=jockey.jockey_type.value,
        jockey_gate_skill=jockey.gate_skill,
        jockey_control=jockey.control_skill,
        jockey_patience=jockey.patience,
        jockey_pace_reading=jockey.pace_reading,
        jockey_positioning=jockey.positioning,
        jockey_drive_power=jockey.drive_power,
        jockey_whip_timing=jockey.whip_timing,
        jockey_affinity=affinity,
        preferred_pace=jockey.preferred_pace,
    )
    rivals_sim = sim.generate_rivals(race_info)
    for i, (rh, _) in enumerate(rival_entries_raw):
        if i < len(rivals_sim):
            rivals_sim[i].horse_name = rh.name

    all_results = sim.simulate(race_info, [player_entry] + rivals_sim)
    player_r    = next(r for r in all_results if r.entry.horse_id == horse.name)

    # ── 내러티브 생성 ────────────────────────────
    narrator = NarrativeGenerator()
    weather  = random.choice(["sunny","sunny","cloudy","rainy"])
    narrative = narrator.generate(
        race_name=race_info.name,
        grade=race_info.grade.value,
        distance_m=race_info.distance_m,
        surface=surface.value,
        weather=weather,
        horse_name=horse.name,
        jockey_name=jockey.name,
        player_result=player_r,
        all_results=all_results,
    )

    # 해설자
    commentator = RaceCommentary(
        horse.name, jockey.name, race_info.name,
        race_info.grade.value, race_info.distance_m,
        race_info.field_size, horse.temperament.value,
        surface.value, weather,
        venue_key=race_info.get("venue_key", "tokyo"),
    )
    commentator.set_pace_style(jockey.preferred_pace)
    commentator.set_drama_flags(
        last_race=getattr(horse, "_is_last_race", False),
        triple_crown=getattr(horse, "_triple_crown_attempt", False),
    )

    rivals_top = [r.entry.horse_name for r in all_results[:4]
                  if r.entry.horse_name != horse.name]

    # ══════════════════════════════════════════════
    # [1] 게이트 입장 전 — 출마표 + 레이스 소개
    # ══════════════════════════════════════════════
    clear()
    print(card.display())
    print()
    print(f"  게이트 {gate_no}번 | 부담중량 {weight:.1f}kg | "
          f"배당 {odds:.1f}배 | {pop_rank}번인기")

    # AI 예측 표시
    try:
        from models.ml_predictor import PreRacePredictor
        predictor = PreRacePredictor()
        pred_entry = {
            "speed_at_race":    player_speed,
            "base_stamina":     horse.race_day_stamina(race_info.distance_m),
            "fitness":          horse.fitness,
            "fatigue":          horse.fatigue,
            "jockey_reputation": jockey.reputation,
            "grade":            race_info.grade.value,
            "field_size":       race_info.field_size,
            "distance_m":       race_info.distance_m,
        }
        pred = predictor.predict(pred_entry)
        if "win_probability" in pred:
            wp   = pred["win_probability"]
            t3p  = pred["top3_probability"]
            adv  = pred.get("advice", "")
            bar_w = int(wp * 20)
            bar_t = int(t3p * 20)
            print()
            print(f"  {'─'*40}")
            print(f"  🤖 AI 예측")
            print(f"  승률     : {'█'*bar_w}{'░'*(20-bar_w)}  {wp*100:.1f}%")
            print(f"  입상확률  : {'█'*bar_t}{'░'*(20-bar_t)}  {t3p*100:.1f}%")
            if adv:
                print(f"  조언     : {yellow(adv)}")
            risks = pred.get("risk_factors", [])
            if risks:
                print(f"  위험요인 : {red(', '.join(risks[:2]))}")
            print(f"  {'─'*40}")
    except Exception:
        pass
    print()

    pre_lines = commentator.pre_gate(
        pop_rank, odds, gate_no, weight,
        narrative.pre_drama, rivals_top,
    )
    for line_txt in pre_lines:
        print(line_txt)
    print()
    pause("  [Enter] 게이트 수납 — 레이스 시작...")

    # ══════════════════════════════════════════════
    # [2~5] 코너별 중계
    # ══════════════════════════════════════════════
    corner_funcs = [
        commentator.corner1,
        commentator.corner2,
        commentator.corner3,
        commentator.corner4,
    ]
    corner_icons = ["🚩", "🔄", "🏃", "⚡"]
    corner_labels = ["1코너", "2코너", "3코너", "4코너 (최종 코너)"]

    for i, (corner_sit, fn, icon, label) in enumerate(
        zip(narrative.corners, corner_funcs, corner_icons, corner_labels)
    ):
        clear()
        print(f"\n  {'─'*50}")
        print(f"  {icon}  {label}")
        print(f"  {'─'*50}\n")
        txt = fn(corner_sit)
        # 여러 줄 처리
        for line_txt in txt.split("\n"):
            print(f"  {line_txt.strip()}")
        print()
        time.sleep(1.0 + i * 0.3)   # 코너마다 점점 빠르게

    pause("  [Enter] 최종 직선！")

    # ══════════════════════════════════════════════
    # [6] 최종 직선 — 한 줄씩 간격을 두며 출력
    # ══════════════════════════════════════════════
    clear()
    print(f"\n  {'═'*50}")
    print(f"  🔥  최종 직선！")
    print(f"  {'═'*50}\n")

    final_lines = commentator.final_straight(narrative.final)
    for line_txt in final_lines:
        print(f"\n  {bold(line_txt)}")
        time.sleep(0.7)

    # G1 극적 상황 → Claude API 해설 시도
    if race_info.grade.value == "g1":
        claude_txt = commentator.claude_final_call(narrative.final, narrative)
        if claude_txt:
            print(f"\n  {yellow(claude_txt)}")

    print()
    time.sleep(0.5)

    # ══════════════════════════════════════════════
    # [7] 결착 후 — 풍부한 서사
    # ══════════════════════════════════════════════
    finish_pos  = player_r.finish_pos
    had_runaway = any(i.incident_type.value == "runaway"
                      for i in player_r.incidents)

    print(f"\n  {'═'*50}")
    post_lines = commentator.post_race(narrative)
    for line_txt in post_lines:
        print(f"  {line_txt}")
        if "！！！" in line_txt:
            time.sleep(0.4)

    # 최종 순위 표
    print(f"\n  {'─'*50}")
    print("  최종 순위")
    print(f"  {'─'*50}")
    for r in all_results[:6]:
        marker = green("▶") if r.entry.horse_id == horse.name else "  "
        gap_str = ""
        if r.finish_pos > 1:
            g = (all_results[0].final_score - r.final_score) / 4.5
            gap_str = f"  [{g:.1f}마신]" if g < 10 else "  [대차]"
        print(f"  {marker} {r.finish_pos}착  {r.entry.horse_name}{gap_str}")

    # 라이벌 반응
    print()
    for rh, ro in rival_entries_raw:
        rival_r = next((r for r in all_results if r.entry.horse_name == rh.name), None)
        if rival_r:
            reaction = rivals_sys.record_encounter(
                horse.name, rh.name, ro.name,
                finish_pos, rival_r.finish_pos, race_info.name,
            )
            if reaction:
                print(f"  {reaction}")
            ro.after_race(rh.name, rival_r.finish_pos)

    # 상금 계산
    prizes = {1:1.0, 2:0.40, 3:0.25, 4:0.15, 5:0.10}
    base   = {"g1":1000,"g2":400,"g3":150,"open":50,"maiden":20,"pre_op":25,"debut":10}
    prize  = int(base.get(race_info.grade.value, 30)
                 * prizes.get(finish_pos, 0.0)
                 * prize_mult)  # 인기 배율 적용
    if prize > 0:
        print(f"\n  {green(f'상금: {prize:,}만엔')}")

    # 근성 처리
    guts_narrative = None
    if had_runaway and finish_pos <= 3:
        if hasattr(horse, "reveal_guts"):
            gi = horse.reveal_guts("runaway_comeback")
            guts_narrative = gi["narrative"]
            print(f"\n  {yellow('✦')} {guts_narrative}")
    elif player_r.guts_revealed:
        if hasattr(horse, "reveal_guts"):
            gi = horse.reveal_guts("pusher_whip")
            guts_narrative = gi["narrative"]
            print(f"\n  {yellow('✦')} {guts_narrative}")

    print()
    pause()

    return {
        "finish_pos":     finish_pos,
        "field_size":     race_info.field_size,
        "prize":          prize,
        "race_name":      race_info.name,
        "incidents":      [i.narrative for i in player_r.incidents],
        "guts_narrative": guts_narrative,
        "had_runaway":    had_runaway,
        "grade":          race_info.grade.value,
    }


    jockey = jockeys.get(jockey_id)
    if not jockey:
        return None

    surface = race_info.surface

    # ── 라이벌 선정 ──────────────────────────
    rival_entries_raw = rivals_sys.get_rivals_for_race(
        race_info.grade.value, race_info.distance_m,
        surface.value, race_info.field_size
    )
    rival_dicts = []
    for rh, ro in rival_entries_raw:
        rival_dicts.append({
            "name":    rh.name,
            "jockey":  f"{ro.name}마사 기수",
            "speed":   rh.race_score(race_info.distance_m, surface.value),
            "owner":   ro.name,
        })

    # ── 출마표 생성 ──────────────────────────
    affinity     = horse.jockey_affinity.get(jockey_id, 0.5)
    player_speed = horse.race_day_speed(surface, jockey_id)
    card = cardgen.generate(
        race_name=race_info.name,
        grade=race_info.grade.value,
        distance_m=race_info.distance_m,
        surface=surface.value,
        player_horse=horse.name,
        player_jockey=jockey.name,
        player_speed=player_speed,
        rival_entries=rival_dicts,
        field_size=race_info.field_size,
    )

    # 출마표 출력
    clear()
    print(card.display())
    player_card = card.player_entry()
    gate_no  = player_card.gate_no if player_card else 1
    pop_rank = player_card.popularity if player_card else 5
    odds     = player_card.odds if player_card else 5.0
    weight   = player_card.weight_kg if player_card else 55.0

    # 게이트 보정 + 중량 페널티
    # 인기 보너스 — 관중 성원 효과
    charisma_bonus = (pop.race_day_charisma_bonus() * 2.0) if pop else 0.0
    # 업셋 상금 배율 (저인기 우승 시 보너스)
    prize_mult = pop.upset_prize_multiplier() if pop else 1.0

    gate_bonus   = cardgen.player_gate_effect(gate_no, race_info.distance_m)
    weight_pen   = cardgen.weight_penalty(weight, race_info.grade.value)

    # G1 레이스 — big_race_skill 보너스
    big_race_bonus = 0.0
    if race_info.grade.value == "g1":
        big_race_bonus = getattr(jockey, "big_race_skill", 0.0) * 3.0

    print()
    print(f"  게이트 {gate_no}번  "
          f"보정: {'+' if gate_bonus>=0 else ''}{gate_bonus:.1f}pt  "
          f"부담 중량 {weight:.1f}kg  페널티: {weight_pen:.1f}pt")
    pause("\n  [Enter] 레이스 시작...")

    # ── 레이스 시뮬 ──────────────────────────
    sim = RaceSimulator()
    player_entry = RaceEntry(
        horse_id=horse.name, horse_name=horse.name,
        temperament=horse.temperament.value,
        base_speed=max(1.0, player_speed + gate_bonus + weight_pen),
        base_stamina=horse.race_day_stamina(race_info.distance_m),
        acceleration=horse.acceleration,
        guts=horse._guts,
        fitness=horse.fitness, fatigue=horse.fatigue,
        mental_state=horse.mental_state,
        bone_density=horse.conformation.bone_density,
        special_skills=horse.special_skills,
        jockey_id=jockey_id, jockey_type=jockey.jockey_type.value,
        jockey_gate_skill=jockey.gate_skill,
        jockey_control=jockey.control_skill,
        jockey_patience=jockey.patience,
        jockey_pace_reading=jockey.pace_reading,
        jockey_positioning=jockey.positioning,
        jockey_drive_power=jockey.drive_power,
        jockey_whip_timing=jockey.whip_timing,
        jockey_affinity=affinity,
        preferred_pace=jockey.preferred_pace,
    )
    rivals_sim = sim.generate_rivals(race_info)
    # 라이벌 말 교체 (이름이 있는 라이벌 우선 적용)
    for i, (rh, ro) in enumerate(rival_entries_raw):
        if i < len(rivals_sim):
            rivals_sim[i].horse_name = rh.name

    all_results = sim.simulate(race_info, [player_entry] + rivals_sim)
    player_r    = next(r for r in all_results if r.entry.horse_id == horse.name)

    # ── 실황 중계 (AI 해설 또는 static 폴백) ──
    commentator = RaceCommentary(
        horse.name, jockey.name, race_info.name,
        race_info.grade.value, race_info.distance_m,
        race_info.field_size, horse.temperament.value,
    )
    clear()
    intro = commentator.pre_race_intro(gate_no, pop_rank, odds, weight)
    print(f"\n  {'═'*52}")
    print(f"  🎙  {race_info.name} 실황 중계")
    print(f"  {'═'*52}\n")
    print(f"  {intro}")
    pause("  [Enter] 출발...")

    # 각 구간 중계
    phases = [
        ("gate",       "🚩 게이트 출발"),
        ("early",      "🏃 초반"),
        ("mid_front",  "💨 중반 전반"),
        ("mid_back",   "🎯 중반 후반"),
        ("pre_final",  "⚡ 직선 진입"),
        ("final",      "🔥 최종 직선"),
    ]

    # 구간별 순위 시뮬 (스코어 누적 기반)
    cumulative = {r.entry.horse_id: 0.0 for r in all_results}
    phase_weights = [0.08, 0.15, 0.18, 0.20, 0.17, 0.22]
    phase_keys    = ["gate","early","mid_front","mid_back","pre_final","final"]

    incidents_so_far = []
    for step, (pk, label) in enumerate(phases):
        # 누적 스코어로 현재 순위 계산
        for r in all_results:
            cumulative[r.entry.horse_id] += (
                r.phase_scores.get(pk, 0) * phase_weights[step]
            )
        sorted_ids = sorted(cumulative, key=cumulative.get, reverse=True)
        cur_pos = sorted_ids.index(horse.name) + 1

        # 이 구간 이벤트
        phase_incidents = [
            inc for inc in player_r.incidents
            if inc.phase == step + 1
        ]
        inc_text = phase_incidents[0].narrative if phase_incidents else None
        incidents_so_far += phase_incidents

        # 해설 생성 (AI 또는 static)
        guts_f = player_r.guts_revealed and pk == "final"
        txt = commentator.phase_commentary(
            pk, cur_pos, inc_text, guts_fired=guts_f
        )

        print(f"\n  {bold(label)}  ({'선두' if cur_pos==1 else f'{cur_pos}번째'})")
        print(f"  {txt}")
        time.sleep(0.8)

    # ── 최종 결과 ────────────────────────────
    finish_pos  = player_r.finish_pos
    had_runaway = any(i.incident_type.value == "runaway"
                      for i in player_r.incidents)
    print()
    line("═")
    final_comment = commentator.result_commentary(
        finish_pos, had_runaway, player_r.phase_scores
    )
    print(f"  {final_comment}")
    line("═")
    print()

    # 상위 5두 표시
    print("  최종 순위:")
    for r in all_results[:5]:
        marker = green("▶") if r.entry.horse_id == horse.name else " "
        print(f"  {marker} {r.finish_pos}착  {r.entry.horse_name}")

    # 라이벌 맞대결 반응
    for rh, ro in rival_entries_raw:
        rival_r = next((r for r in all_results if r.entry.horse_name == rh.name), None)
        if rival_r:
            reaction = rivals_sys.record_encounter(
                horse.name, rh.name, ro.name,
                finish_pos, rival_r.finish_pos, race_info.name,
            )
            if reaction:
                print()
                print(reaction)
            # 라이벌 전적 업데이트
            ro.after_race(rh.name, rival_r.finish_pos)

    # 상금 계산
    prizes = {1:1.0, 2:0.40, 3:0.25, 4:0.15, 5:0.10}
    base   = {"g1":1000,"g2":400,"g3":150,"open":50,"maiden":20}
    prize  = int(base.get(race_info.grade.value, 30) * prizes.get(finish_pos, 0))

    # 근성 체크
    guts_narrative = None
    if had_runaway and finish_pos <= 3:
        gi = horse.reveal_guts("runaway_comeback")
        guts_narrative = gi["narrative"]
        print()
        print(f"  {yellow('✦')} {guts_narrative}")
    elif player_r.guts_revealed:
        gi = horse.reveal_guts("pusher_whip")
        guts_narrative = gi["narrative"]
        print()
        print(f"  {yellow('✦')} {guts_narrative}")

    print()
    pause()

    return {
        "finish_pos":  finish_pos,
        "field_size":  race_info.field_size,
        "prize":       prize,
        "race_name":   race_info.name,
        "incidents":   [i.narrative for i in player_r.incidents],
        "guts_narrative": guts_narrative,
        "had_runaway": had_runaway,
    }


# ────────────────────────────────────────────
# 이벤트 처리
# ────────────────────────────────────────────

def process_event(event, horse, owner, trainer, groom):
    """랜덤 이벤트를 화면에 출력하고 플레이어 선택을 처리한다."""
    from models.events import EventEngine
    engine = EventEngine.__new__(EventEngine)

    clear()
    line("★")
    print(f"  📣  {bold(event.title)}")
    line("★")
    print()

    desc = engine.build_description(event, horse.name, trainer.name, groom.name)
    print(f"  {desc}")
    print()

    for i, choice in enumerate(event.choices, 1):
        print(f"  {i}. {choice['label']}")
    print()

    while True:
        sel = input("  선택: ").strip()
        if sel.isdigit() and 1 <= int(sel) <= len(event.choices):
            idx    = int(sel) - 1
            effect = event.choices[idx]["effect"]
            note   = effect.get("note", "")

            # 효과 적용
            if effect.get("budget"):
                owner.receive(effect["budget"]) if effect["budget"] > 0 else owner.pay(-effect["budget"])
            if effect.get("fame"):
                owner.add_fame(effect["fame"])
            if effect.get("fatigue"):
                horse.fatigue = max(0, min(100, horse.fatigue + effect["fatigue"]))
            if effect.get("mental") or effect.get("mental_state"):
                delta = effect.get("mental", effect.get("mental_state", 0))
                horse.mental_state = max(0, min(100, horse.mental_state + delta))
            if effect.get("fitness"):
                horse.fitness = max(0, min(100, horse.fitness + effect["fitness"]))
            # 신규 효과
            if effect.get("speed_bonus"):
                horse._speed = min(horse.speed_ceiling(),
                    horse.speed + effect["speed_bonus"])
            if effect.get("stamina_bonus"):
                horse._stamina = min(horse.stamina_ceiling(),
                    horse.stamina + effect["stamina_bonus"])
            if effect.get("popularity"):
                pop_ref = globals().get('_current_pop')
                if pop_ref:
                    pop_ref.popularity_score = min(100, pop_ref.popularity_score + effect["popularity"])
            if effect.get("jockey_affinity_all"):
                bonus = effect["jockey_affinity_all"]
                for jid in horse.jockey_affinity:
                    cur = horse.jockey_affinity.get(jid, 0.50)
                    horse.jockey_affinity[jid] = round(min(1.0, cur + bonus), 3)
            if effect.get("injury_risk"):
                # 부상 리스크 증가 — 이번 턴 추가 판정
                from models.life_stage import roll_injury
                extra = effect["injury_risk"]
                inj = roll_injury(horse.age, horse.conformation.bone_density, extra)
                if inj and inj.get("retire"):
                    print(red("\n  ⚠️  부상이 악화됐습니다！ 강제 은퇴 처리됩니다."))
                elif inj:
                    print(yellow(f"\n  ⚠️  {inj['name']} — {inj['desc']}"))
                    horse.fatigue = min(100, horse.fatigue + inj["effect"].get("fatigue", 0))

            print()
            if note:
                print(f"  {cyan('→')} {note}")
            pause()
            return effect
        print("  다시 선택해주세요.")


# ────────────────────────────────────────────
# game_loop (전면 개정)
# ────────────────────────────────────────────

def game_loop(horse, owner, trainer, groom, jockeys,
              tm, pop, ms, rivals, events, cardgen, vworld):

    bred_foal    = None
    foal_seasons = 0
    g1_wins      = 0
    triple_crown = False
    classic_wins  = {"satsuki": False, "derby": False, "kikka": False}
    season_races  = 0
    season_wins   = 0
    season_prize  = 0
    force_retire  = False

    # 복수 말 관리
    stable_horses = [horse]    # 마구 전체 말 목록
    active_idx    = 0          # 현재 플레이 중인 말 인덱스

    while True:
        # ── 나이별 파라미터 적용 ──────────────
        age_p = get_age_params(horse.age)

        # 훈련 효율 TurnManager에 반영
        tm.age_training_mult = age_p["training_mult"]

        # ── 나이별 이벤트 (시즌 초 랜덤) ─────
        if tm.current_week == 1:
            age_ev = get_age_event(horse.age)
            if age_ev:
                effects = show_age_event(age_ev, horse.name)
                # 효과 적용
                if "mental_state" in effects:
                    horse.mental_state = min(100, horse.mental_state + effects["mental_state"])
                if "fatigue" in effects:
                    horse.fatigue = min(100, horse.fatigue + effects["fatigue"])
                if "fitness" in effects:
                    horse.fitness = max(0, horse.fitness + effects["fitness"])
                if "base_speed_bonus" in effects:
                    horse._base_speed += effects["base_speed_bonus"]
                if "popularity" in effects:
                    pop.popularity_score = min(100, pop.popularity_score + effects["popularity"])
                if "fame" in effects:
                    owner.add_fame(effects["fame"])

        # ── 부상 체크 (레이스 후 or 훈련 후) ──
        if not force_retire:
            extra_risk = age_ev.get("injury_risk_bonus", 0.0) if 'age_ev' in dir() and age_ev else 0.0
            injury = roll_injury(horse.age, horse.conformation.bone_density, extra_risk)
            if injury and random.random() < 0.15:  # 매주 15% 확률로 판정
                force_retire = show_injury(injury, horse.name)
                if not force_retire:
                    # 부상 효과 적용
                    for k, v in injury.get("effect", {}).items():
                        if k == "fatigue":
                            horse.fatigue = min(100, horse.fatigue + v)
                        elif k == "fitness":
                            horse.fitness = max(0, horse.fitness + v)
                        elif k == "base_speed":
                            horse._base_speed += v

        if force_retire:
            # 강제 은퇴 처리
            show_stallion_decision(horse, owner, g1_wins, triple_crown, forced=True)
            new_horse = handle_retirement(horse, owner, pop, ms, g1_wins,
                                          bred_foal if foal_seasons >= 2 else None,
                                          triple_crown=triple_crown)
            if new_horse:
                horse = new_horse
                bred_foal = None; foal_seasons = 0
                g1_wins = 0; triple_crown = False
                classic_wins = {"satsuki": False, "derby": False, "kikka": False}
                season_races = 0; force_retire = False
                pop = PopularityManager(horse.name, charisma=round(random.uniform(0.3, 0.85), 3))
                tm.horse = horse
                continue
            return

        # ── 랜덤 이벤트 ──────────────────────
        event = events.check_events(
            horse_name=horse.name,
            trainer_name=trainer.name,
            groom_name=groom.name,
            horse_fatigue=horse.fatigue,
            horse_race_count=horse.race_count,
            owner_fame=owner.fame,
            trainer_rep=trainer.reputation,
            week=tm.current_week,
        )
        if event:
            process_event(event, horse, owner, trainer, groom)

        # ── 주간 리포트 ──────────────────────
        # 라이벌 뉴스 생성 후 report에 주입 → show_report 내에서 표시
        try:
            _rival_news = rivals.generate_week_news(
                tm.current_week, tm.current_season, RACE_CALENDAR)
        except AttributeError:
            _rival_news = []
        
        report = show_report(tm, horse, owner, pop,
                             rival_news=_rival_news)

        # ── 액션 선택 ────────────────────────
        action = choose_action(report, horse, jockeys, owner)

        if action == "status":
            show_horse_status(horse)
            continue

        if action == "stable":
            active_idx = show_stable(stable_horses, owner, active_idx)
            horse = stable_horses[active_idx]
            tm.horse = horse
            continue

        if action == "buy_horse":
            buy_second_horse(owner, vworld, stable_horses)
            continue

        if action == "save":
            do_save(horse, owner, trainer, groom, jockeys, tm, pop,
                    g1_wins, triple_crown, classic_wins,
                    season_races, season_wins, season_prize, stable_horses)
            continue

        tm.current_week = report.week

        # ── 레이스 출전 시 실황 중계 ─────────
        race_result_override = None
        if action.enter_race_id and action.jockey_id:
            from models.classic_calendar import RACE_CALENDAR as CAL
            race_info = next(
                (r for r in CAL if r.race_id == action.enter_race_id), None
            )
            if race_info:
                jockey = jockeys.get(action.jockey_id)

                # ── 패독 점검 화면 ──────────────────
                player_card = None
                try:
                    from models.race_card import RaceCardGenerator
                    _cg = RaceCardGenerator()
                    _odds = 5.0  # 기본 배당
                    proceed = show_paddock(horse, jockey, race_info.name, _odds)
                    if not proceed:
                        # 패스 → 휴양 처리
                        action = PlayerAction(training_type=TrainingType.REST)
                        # 아래 race 실행 스킵
                        race_info = None
                except Exception:
                    proceed = True

            if race_info:
                from models.race import Race as RaceObj
                race_obj = RaceObj(
                    race_id=race_info.race_id, name=race_info.name,
                    grade=race_info.grade, surface=race_info.surface,
                    distance_m=race_info.distance_m,
                    field_size=race_info.field_size,
                    age_min=race_info.min_age, age_max=race_info.max_age,
                    is_classic=race_info.is_classic,
                )
                race_result_override = run_race_with_broadcast(
                    horse, owner, jockeys, race_obj,
                    action.jockey_id, rivals, cardgen, pop,
                )
                # 레이스 후 말 상태 업데이트
                prize = race_result_override.get("prize", 0)
                pos   = race_result_override.get("finish_pos", 99)

                # 시즌 전적 업데이트
                season_races += 1
                season_prize += prize
                if pos == 1:
                    season_wins += 1

                # after_race 메서드가 있으면 호출, 없으면 인라인 처리
                race_grade_str = race_info.grade.value
                if hasattr(horse, "after_race"):
                    horse.after_race(pos, prize, action.jockey_id, grade=race_grade_str)
                else:
                    horse.race_count = getattr(horse, "race_count", 0) + 1
                    horse.earnings   = getattr(horse, "earnings", 0) + prize
                    if pos == 1:
                        horse.win_count = getattr(horse, "win_count", 0) + 1
                        horse.mental_state = min(100.0, horse.mental_state + 10.0)

                # ── 레이스 후 신문 헤드라인 ─────────
                try:
                    show_newspaper(
                        horse_name=horse.name,
                        jockey_name=jockey.name if jockey else "",
                        race_name=race_info.name,
                        grade=race_grade_str,
                        finish_pos=pos,
                        field_size=race_info.field_size,
                        prize=prize,
                        time_str=race_result_override.get("time_str",""),
                    )
                except Exception:
                    pass

                if pos > 5:
                    horse.mental_state = max(0.0, horse.mental_state - 5.0)
                horse.fatigue = min(100.0, horse.fatigue + 25.0)
                horse.fitness = max(0.0, horse.fitness - 20.0)
                if action.jockey_id:
                    aff = horse.jockey_affinity.get(action.jockey_id, 0.5)
                    gain = 0.05 if pos == 1 else (0.02 if pos <= 3 else -0.01)
                    horse.jockey_affinity[action.jockey_id] = round(
                        max(0.0, min(1.0, aff + gain)), 3)

                owner.receive(prize)

        # ── 턴 처리 (훈련 부분만) ────────────
        train_action = PlayerAction(training_type=action.training_type)
        result = tm.advance_turn(train_action)

        # 레이스 결과를 TurnManager 결과에 병합
        if race_result_override:
            result.race_result = race_result_override

        # ── 근성 ─────────────────────────────
        guts_narrative = race_result_override.get("guts_narrative") if race_result_override else None

        # ── 마일스톤 ─────────────────────────
        new_milestones = []
        w = tm.current_week
        if horse.win_count >= 1:
            m = ms.check_and_achieve("first_win", w)
            if m:
                new_milestones.append({"name": m.name, "reward": m.reward})
                owner.receive(m.reward.get("budget", 0))
                owner.add_fame(m.reward.get("fame", 0))
        if race_result_override and race_result_override.get("finish_pos") == 1:
            rid = action.enter_race_id or ""
            if any(x in rid for x in ("g3","g2","g1","classic")):
                m = ms.check_and_achieve("g3_win", w)
                if m:
                    new_milestones.append({"name": m.name, "reward": m.reward})
                    owner.receive(m.reward.get("budget", 0))

        # ── 인기 업데이트 ─────────────────────
        if race_result_override:
            rr = race_result_override
            pop.update_after_race(
                race_name=rr.get("race_name",""),
                grade="open",
                finish_pos=rr.get("finish_pos", 99),
                field_size=rr.get("field_size", 12),
                had_incident=rr.get("had_runaway", False),
                margin=2.0, week=w,
                season=tm.current_season,
                owner_fame=owner.fame,
            )

        # ── 결과 출력 ─────────────────────────
        retired = show_turn_result(result, guts_narrative,
                                   new_milestones, pop.popularity_label())

        # 레이스 우승 신문 헤드라인 (G2 이상)
        if hasattr(result, 'race_result') and result.race_result:
            rr = result.race_result
            if rr.get("finish_pos") == 1 and rr.get("grade","") in ("g1","g2","g3"):
                show_headline(
                    horse_name  = horse.name,
                    jockey_name = rr.get("jockey_name", ""),
                    race_name   = rr.get("race_name", ""),
                    grade       = rr.get("grade", "g3"),
                    finish_pos  = 1,
                    finish_gap  = rr.get("finish_gap", 0.0),
                    is_record   = rr.get("new_record", False),
                )

        # G1 우승 + 삼관 추적
        if hasattr(result, 'race_result') and result.race_result:
            rr = result.race_result
            if rr.get("finish_pos") == 1 and rr.get("grade") == "g1":
                g1_wins += 1

                # 신문 헤드라인 표시
                clear()
                race_obj_h = next((x for x in tm.calendar
                                   if x.race_id == rr.get('race_id','')), None)
                venue_short = race_obj_h.venue.short if race_obj_h and hasattr(race_obj_h,'venue') else "도쿄"
                margin = float(rr.get('final_gap', 1.0))
                pop_rank = rr.get('popularity', 5)
                hl = make_g1_win_headline(
                    horse_name=horse.name,
                    jockey_name=jockeys[rr.get('jockey_id','')].name if rr.get('jockey_id') in jockeys else "기수",
                    race_name=rr.get('race_name',''),
                    venue=venue_short,
                    distance_m=rr.get('distance_m', 2000),
                    time_str=rr.get('time_str',''),
                    margin=margin,
                    popularity=pop_rank,
                    is_record=rr.get('new_record', False),
                    age=horse.age,
                )
                print(format_headline(hl))
                pause()

                race_name = rr.get("race_name", "")
                if "사츠키" in race_name:
                    classic_wins["satsuki"] = True
                elif "더비" in race_name:
                    classic_wins["derby"] = True
                elif "국화" in race_name:
                    classic_wins["kikka"] = True
                if all(classic_wins.values()) and not triple_crown:
                    triple_crown = True
                    clear()
                    line("═")
                    print(f"  🏆🏆🏆  {horse.name} — 삼관왕 달성！！！")
                    line("═")
                    print()
                    print(f"  {bold('사츠키상 · 일본 더비 · 국화상')}")
                    print(f"  {yellow('역사에 이름이 새겨졌습니다.')}")
                    print()
                    owner.add_fame(200)
                    pause()
                    # 삼관 헤드라인
                    clear()
                    tc_hl = make_triple_crown_headline(
                        horse.name,
                        jockeys[rr.get('jockey_id','')].name if rr.get('jockey_id') in jockeys else "기수",
                        horse.age,
                    )
                    print(format_headline(tc_hl))
                    pause()

        # 다음 레이스 드라마 플래그 설정
        # 삼관 도전: 사츠키+더비 이겼고 국화상 출전 시
        if classic_wins["satsuki"] and classic_wins["derby"] and not classic_wins["kikka"]:
            horse._triple_crown_attempt = True
        else:
            horse._triple_crown_attempt = False

        # 마지막 레이스 플래그: 4세 이상이고 플레이어가 다음 종마 예약한 경우
        horse._is_last_race = (horse.age >= 5 and bred_foal is not None and foal_seasons >= 2)

        # 시즌 종료 처리
        if result.season_ended:
            news = vworld.advance_season(tm.current_season)

            # 시즌 종료 리포트 먼저 표시
            show_season_end_report(
                horse, owner, pop, tm.current_season,
                g1_wins, season_races, season_wins, season_prize
            )

            show_season_news(news, tm.current_season)

            # 자동 저장 (슬롯 1)
            save_game(1, horse, owner, trainer, groom, jockeys, tm, pop,
                      g1_wins=g1_wins, triple_crown=triple_crown,
                      classic_wins=classic_wins, season_races=season_races,
                      season_wins=season_wins, season_prize=season_prize,
                      stable_horses=stable_horses)
            print(cyan(f"  💾 자동 저장 완료 (슬롯 1)"))
            time.sleep(0.5)

            # 나이 증가 + 전적 초기화
            horse.age += 1
            season_races = 0
            season_wins  = 0
            season_prize = 0
            age_p = get_age_params(horse.age)

            clear()
            line("═")
            print(f"  🎂  {horse.name} — {horse.age}세가 됐습니다")
            print(f"  {yellow(age_p['stage_label'])} — {age_p['flavor']}")
            line("═")
            print()
            pause()

            # 4세 이후 매 시즌 종료마다 종마 선택
            if horse.age >= 4:
                want_retire = show_stallion_decision(
                    horse, owner, g1_wins, triple_crown, forced=False
                )
                if want_retire:
                    new_horse = handle_retirement(
                        horse, owner, pop, ms, g1_wins,
                        bred_foal if foal_seasons >= 2 else None,
                        triple_crown=triple_crown,
                    )
                    if new_horse:
                        horse = new_horse
                        bred_foal = None; foal_seasons = 0
                        g1_wins = 0; triple_crown = False
                        classic_wins = {"satsuki": False, "derby": False, "kikka": False}
                        season_races = 0; force_retire = False
                        pop = PopularityManager(horse.name, charisma=round(random.uniform(0.3, 0.85), 3))
                        tm.horse = horse
                        continue
                    return

            # 자마 성장 카운터
            if bred_foal is not None:
                foal_seasons += 1
                if foal_seasons >= 2:
                    clear()
                    print(f"\n  {green(f'번식 예약한 자마 {bred_foal.name}이(가) 데뷔 준비를 마쳤습니다!')}")
                    pause()

            # 시즌 종료 경매/브리딩
            breeding_unlocked = "breeding" in ms.unlocked_features()
            if bred_foal is None:
                clear()
                title(f"🗓  시즌 {tm.current_season} 종료 — 다음 행동")
                print(f"  자금: {owner.budget:,}만엔  |  명성: {owner.fame_tier()}")
                print(f"  {horse.name} — {horse.age}세  {get_age_params(horse.age)['stage_label']}")
                print()
                print("  1. 경매 구경 (미래 말 물색)")
                if breeding_unlocked:
                    print("  2. 브리딩 신청 (G1 제패 잠금해제)")
                print("  0. 그냥 넘어가기")
                print()
                ch = input("  선택: ").strip()
                if ch == "1":
                    bought = show_auction(owner, mandatory=False)
                    if bought:
                        foal_seasons = 2
                        bred_foal = bought
                        pause()
                elif ch == "2" and breeding_unlocked:
                    foal = show_breeding(horse, owner, pop, ms, g1_wins)
                    if foal:
                        bred_foal = foal; foal_seasons = 0

        # 은퇴 처리
        if retired:
            foal_ready = bred_foal is not None and foal_seasons >= 2
            new_horse  = handle_retirement(
                horse, owner, pop, ms, g1_wins,
                bred_foal if foal_ready else None,
                triple_crown=triple_crown,
            )
            if new_horse is None:
                again = input("  새 게임을 시작하겠습니까? (y/n): ").strip().lower()
                if again == "y":
                    main()
                return

            # 새 말로 교체
            horse     = new_horse
            bred_foal = None
            foal_seasons = 0
            g1_wins   = 0
            pop = PopularityManager(horse.name, charisma=round(random.uniform(0.3, 0.85), 3))
            tm.horse = horse   # TurnManager에도 반영
            clear()
            print(green(f"\n  {horse.name} — 새로운 여정이 시작됩니다！"))
            time.sleep(1.2)
            continue

        if owner.budget <= 0:
            clear()
            print(f"\n  {red('💸 파산했습니다. 게임 오버.')}")
            pause()
            return


# ────────────────────────────────────────────
# 진입점
# ────────────────────────────────────────────

def main():
    if os.name == "nt":
        os.system("color")

    try:
        # 타이틀 화면
        clear()
        title("🏇  경마 타이쿤")
        print()
        print("  1. 새 게임 시작")
        print("  2. 게임 불러오기")
        print("  0. 종료")
        print()

        result = None
        while True:
            ch = input("  선택: ").strip()
            if ch == "1":
                result = setup_game()
                break
            elif ch == "2":
                data = do_load()
                if data is None:
                    result = setup_game()
                    break
                # 저장 데이터 복원
                (r_horse, r_owner, r_trainer, r_groom, r_jockeys,
                 r_season, r_week, r_g1w, r_tc,
                 r_cw, r_sr, r_sw, r_sp, r_stable) = restore_game(data)

                vworld2 = VirtualWorld()
                cal2 = []
                for r in RACE_CALENDAR:
                    o = Race(race_id=r.race_id,name=r.name,grade=r.grade,surface=r.surface,
                             distance_m=r.distance_m,field_size=r.field_size,
                             age_min=r.min_age,age_max=r.max_age,is_classic=r.is_classic)
                    o.venue_key=r.venue_key; o.prize_base=r.prize_base
                    o.description=r.description; o.venue=r.venue
                    cal2.append(o)

                from models.life_stage import get_age_params as _gap
                tm2 = TurnManager(r_horse, r_trainer, r_groom, r_owner, r_jockeys, cal2)
                tm2.current_season = r_season
                tm2.current_week   = r_week
                tm2.age_training_mult = _gap(r_horse.age)["training_mult"]

                pop2     = PopularityManager(r_horse.name, 0.65)
                ms2      = MilestoneTracker()
                rivals2  = RivalSystem()
                events2  = EventEngine()
                cardgen2 = RaceCardGenerator()
                init_db()

                print(green(f"\n  {r_horse.name}의 이야기가 돌아왔습니다！"))
                time.sleep(0.8)
                result = (r_horse, r_owner, r_trainer, r_groom, r_jockeys,
                          tm2, pop2, ms2, rivals2, events2, cardgen2, vworld2)
                break
            elif ch == "0":
                return
            else:
                print("  1, 2, 0 중에서 선택하세요.")

        (horse, owner, trainer, groom, jockeys,
         tm, pop, ms, rivals, events, cardgen, vworld) = result
        game_loop(horse, owner, trainer, groom, jockeys,
                  tm, pop, ms, rivals, events, cardgen, vworld)
    except KeyboardInterrupt:
        print("\n\n  게임을 종료합니다. 안녕히 가세요!")


if __name__ == "__main__":
    main()

