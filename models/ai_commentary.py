"""
ai_commentary.py — 7단계 경마 실황 해설

[1] 게이트 입장 전    — 레이스 소개, 드라마, 날씨·마장
[2] 게이트 ~ 1코너   — 출발, 차분한 위치 정보
[3] 2코너 반환점     — 1000m 시간, 페이스 판정
[4] 3코너            — 움직임 시작, 리듬 가속
[5] 4코너 최종 코너  — 폭발 직전
[6] 최종 직선        — 언어 붕괴, 이름 절규
[7] 결착 후          — 심의, 사진, 기록, 서사 착지

사카이 마사유키 스타일:
  왔다！왔다！〇〇가 왔다！ → 〇〇다！〇〇다！ → 기수 서사 착지
"""

from __future__ import annotations

import json
import random
import urllib.request
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from models.race_narrative import RaceNarrative, CornerSituation, FinalSituation


# ════════════════════════════════════════════════════════
# 더트 레이스 전용 해설 풀 — 스크립트 기반
# ════════════════════════════════════════════════════════

# 더트 도주 버팀 (스마트 팔콘 스타일) — 마신 차를 숫자로
DIRT_ESCAPE_HOLD = [
    "아직 {n}마신！ {horse}！ 추격을 뿌리칩니다！ 아직입니다！",
    "리드가 줄어듭니다！ {horse}！ 그래도 버팁니다！ {rival}이 쫓아옵니다！",
    "{horse}！ 리드가 좁혀지고 있습니다！ 그래도 선두！ {horse}！！！",
    "아직 2마신！ 아직 2마신！ {horse}！ 필사적으로 달립니다！！！",
]

DIRT_ESCAPE_WIN = [
    "도주 완봉！ {horse}！ 모래 위의 최강은 이 말입니다！！！",
    "{horse}！ 끝까지 버텼습니다！ 더트 도주 완봉승！！！",
    "이 리드를 지켰습니다！ {horse}！ 더트 최강의 칭호는 이 말에게！！！",
    "{horse}의 독무대！ 아무도 따라잡지 못했습니다！！！",
]

# 더트 선두 리드 확대
DIRT_LEAD_EXPAND = [
    "{horse} 선두！ 리드가 3마신 4마신으로 넓어집니다！！！",
    "{horse}가 벌려나갑니다！ 벌려나갑니다！ 아무도 막을 수 없습니다！！！",
    "리드가 넓어집니다！ {horse}！ {horse}！ 독무대입니다！！！",
]

# 더트 추입·돌파 (원더큐트 스타일)
DIRT_BREAKTHROUGH = [
    "뚫고 나왔습니다！ 뚫고 나왔습니다！ {horse}！ {jockey}！ 해냈습니다！！！",
    "{horse}！ 모래를 차고 선두로！ {horse}！！！",
    "선두가 바뀌었습니다！ {horse}！ {horse}！ 더트의 힘！！！",
]

# 세대교체 (키타코타루마에 스타일)
DIRT_GENERATION = [
    "세대교체입니다！ 모래 위의 정점에 섰습니다！ {horse}！！！",
    "{horse}！ 새로운 더트 챔피언의 탄생입니다！！！",
    "모래 위의 새로운 왕！ {horse}！ {jockey}！！！",
    "새로운 세대가 왔습니다！ 더트의 왕좌는 {horse}에게！！！",
]

# 챔피언 서사 (포에버 영 스타일)
DIRT_CHAMPION_STORY = [
    "역시 챔피언은 세계를 아는 이 말이었습니다！ {horse}！！！",
    "{horse}！ 챔피언의 품격이 다릅니다！！！",
    "세계를 경험한 말의 강함이 여기서 드러났습니다！ {horse}！！！",
]

# 세계 제패·역사적 의미
DIRT_WORLD_WIN = [
    "일본 경마에 또 하나의 새 역사가 새겨졌습니다！ {horse}！！！",
    "세계 최강의 더트 호스에 올라섰습니다！ {horse}！！！",
    "{horse}！ 이 말의 이름이 세계 경마 역사에 새겨집니다！！！",
]

# 더트 레이스 소개 (pre_gate)
DIRT_PRE_INTRO = [
    "더트 {dist}m. 모래 위의 강자들이 결집했습니다. {field}두 출전.",
    "잔디와는 전혀 다른 세계. 더트 {dist}m. 파워와 지구력의 결전.",
    "이 모래 위에서만 통하는 강함이 있습니다. {field}두가 격돌합니다.",
    "모래 위의 드라마가 시작됩니다. {field}두. {dist}m.",
]

# 더트 결착 후 착지
DIRT_POST_WIN = [
    "{horse}！ 더트 최강의 칭호는 이 말에게！ {jockey}！！！",
    "모래 위의 왕！ {horse}！ {jockey}！ 해냈습니다！！！",
    "{horse}！ {horse}！ 이것이 더트의 강함입니다！！！",
]




# ════════════════════════════════════════════════════════
# 스크립트 2차 추가 — 실제 명장면 기반
# ════════════════════════════════════════════════════════

# 라스트런 우승 — 오르페브르 스타일 "これだ！これだ！"
ORFEVRE_LAST_WIN = [
    "이거다！ 이거다！ 들어라！ 이것이 {horse}다！！！",
    "너무 강하다！ {horse}！ 이것이 라스트런이라니 믿기지 않는다！！！",
    "3년 반을 함께 싸워온 파트너！ {jockey}！ {horse}！ 최고의 마무리！！！",
    "{horse}다！ {horse}다！ 이것이 이 말의 진짜 힘이다！ 이것이 라스트런이라니！！！",
]

# 박빙 대결 왕좌 수성 — 오페라 오 스타일
KING_HOLDS_THRONE = [
    "{horse}냐 {rival}냐！ 어느 쪽이냐！ 어느 쪽이냐！！！",
    "왕좌는 양보할 수 없다！ {horse}！ {horse}！！！",
    "21세기가 되어도 왕좌는 양보하지 않았습니다！ {horse}！！！",
    "{horse}냐 {rival}냐！ 두 말이 나란히！！！ 어느 쪽이냐！",
]

# 무명마·대이변 — 1997 국화상 스타일
UPSET_UNBELIEVABLE = [
    "또！ 또！ 또！ {horse}가 왔다！！！",
    "설마！ 설마！ {horse}！ 믿을 수 없습니다！！！",
    "무명마가！ {horse}！ 이 말이！！！ 여기서！！！",
    "{horse}！ {horse}！ 이 레이스도！ 이 말이！！！",
]

# 장내 동요 — 도주·사건 발생
INCIDENT_CHAOS = [
    "장내가 술렁입니다！ 믿기 어려운 상황입니다！",
    "설마！ 설마！ 아무도 예상하지 못했습니다！",
    "장내가 조용해졌습니다. 이것이 경마의 냉혹함입니다.",
    "뭐라 이름 붙이기 어려운 전개입니다！",
]

# 도주(逃げ) 이벤트 — 오르페브르 2012 한신대상전 스타일
RUNAWAY_CHAOS = [
    "설마！ 설마！ {horse}가 도주합니다！ 장내 술렁！！！",
    "{horse}！ 고삐를 잡아당겨！ {jockey} 기수 필사적입니다！",
    "장내가 술렁입니다！ 이런 일이！ {horse}가！！！",
    "믿을 수 없습니다！ {horse}！ 이 말이 도주합니다！！！",
]

# 추격 점층 — 아몬드아이 스타일 "よく来た！よく来た！前まで来た！"
CATCH_UP_GRADUAL = [
    "{horse}가 잘 왔습니다！ {horse}가 잘 왔습니다！ 앞까지 왔습니다！",
    "{horse}！ 쫓아왔습니다！ {horse}！ 쫓아왔습니다！ 선두가 보입니다！",
    "왔습니다！ {horse}！ 왔습니다！ 이 말이！ 앞까지！！！",
]

# 도전 끝 우승 — 골드쉽 스타일 "4度目の挑戦で"
CHALLENGE_WIN = [
    "{n}번째 도전 끝에！ {horse}！ 드디어！！！",
    "계속 도전했습니다！ {horse}！ 이번에야말로！！！",
    "포기하지 않았습니다！ {horse}！ {jockey}！ 드디어 정상！！！",
]

# 압도적 격차 우승 — 기록 연속 발표
DOMINANT_GAP = [
    "{horse}！ 차이가 벌어집니다！ 벌어집니다！ {horse}！！！",
    "아무도 따라잡지 못합니다！ {horse}！ {horse}！ {horse}！！！",
    "{horse}！ 무인의 경지！ 이것이 진짜 강함입니다！！！",
]

# ════════════════════════════════════════════════════════
# 스크립트 기반 추가 해설 풀
# ════════════════════════════════════════════════════════

# 압도적 여유 선두 (이쿠이녹스 "持ったまま" 스타일)
DOMINANT_MID = [
    "{horse} 여유가 넘칩니다！ {jockey} 기수, 아직 손을 움직이지 않습니다！",
    "지금은 가지고 있습니다！ {horse}！ {jockey} 기수 아직 여유롭습니다！",
    "{horse} 완벽한 위치！ {jockey} 기수는 아직 손을 쓰지 않고 있습니다！",
]

DOMINANT_FINAL = [
    "그러나 뚫었습니다！ 그러나 뚫었습니다！ {horse}！！！",
    "{horse}！ {horse}！ 이것이 이 말의 진짜 힘입니다！！！",
    "뚫었습니다！ {horse}！ {jockey} 기수도 여유롭습니다！！！",
    "모든 것을 압도합니다！ {horse}！ {horse}！ {horse}！！！",
]

# 노마 마지막 레이스
LAST_RACE_INTRO = [
    "현역 마지막 레이스를 맞이했습니다. {horse}. 이 레이스가 마지막입니다.",
    "{horse}의 현역 마지막 레이스. 이 말이 달리는 모습을 눈에 새겨두십시오.",
    "오늘이 마지막입니다. {horse}. 이 말이 달릴 수 있는 마지막 기회입니다.",
]

LAST_RACE_WIN = [
    "슈퍼！ {horse}입니다！ 마지막 레이스에서！ 마지막 레이스에서 우승！！！",
    "{horse}！ {horse}！ 은퇴의 꽃길！ 멋진 그랑프리！！！",
    "뭐라 형언할 수 없는 환성입니다！ {horse}！ 마지막에 웃었습니다！！！",
    "안녕히 계세요 {horse}！ 이보다 더 완벽한 마지막은 없습니다！！！",
]

LAST_RACE_CROWD = [
    "지금 관중석에서 {horse}의 이름을 부르는 소리가 끊이지 않습니다.",
    "형언할 수 없는 환성. {horse}. {horse}. {horse}의 이름이 울려 퍼집니다.",
    "눈물을 흘리는 관중도 있습니다. 이것이 이 말이 만들어낸 드라마입니다.",
]

# 충격 사건
INCIDENT_FALL = [
    "쓰러졌습니다！ {horse} 쓰러졌습니다！ 스타트 직후！！！",
    "낙마！ {horse} 낙마！ 믿기 어려운 광경입니다！",
    "장내가 술렁입니다. {horse}가 쓰러졌습니다. 무사한지 확인 중입니다.",
]

INCIDENT_SHOCK = [
    "이런 일이 일어나다니. 이것이 경마의 냉혹함입니다.",
    "뭐라 이를 수 없는 전개입니다. 이것이 경마입니다.",
    "장내가 조용해졌습니다. 이런 전개는 아무도 예상하지 못했습니다.",
]

# 경쟁마 언급 (직선)
RIVAL_BATTLE = [
    "{rival}과 {horse}！ 나란히！ 나란히！ 한 발도 양보하지 않습니다！",
    "{horse}！ {rival}을 뒤쫓습니다！ 추격！ 추격！",
    "선두 {rival}에 {horse}가 달려듭니다！ 잡습니다！ 잡습니다！",
    "{rival}을 제쳤습니다！ {horse}！ 선두에 나섰습니다！！！",
]

# 압승 후 기록 선언
RECORD_ANNOUNCE = [
    "레코드！ 뭐라고요！ 레코드！ {time}！ 믿을 수 없는 기록입니다！！！",
    "타임은 레코드！ 타임은 레코드！ {time}！ 이 기록은 역사에 남을 것입니다！",
    "{time}！ 레코드 경신！！！ 이 말의 이름이 역사에 새겨졌습니다！！！",
]

# 삼관 달성 직선
TRIPLE_CROWN_FINAL = [
    "삼관입니다！ 삼관！ {horse}！ {horse}！ {horse}！！！",
    "역사가 만들어지고 있습니다！ {horse}！ 삼관왕！！！",
    "사츠키！ 더비！ 그리고 국화！ {horse}！！！ 완성입니다！！！",
]


# ════════════════════════════════════════════════════════
# 경마장별 특색 해설
# ════════════════════════════════════════════════════════

VENUE_NOTES: dict[str, dict[str, str]] = {
    "nakayama": {
        "straight": "나카야마의 짧은 직선！ 310m！ 선두 다툼이 여기서 결판납니다！",
        "hill":     "나카야마의 급경사！ 이 언덕이 진짜 강한 말을 가립니다！",
        "corner":   "나카야마의 급코너！ 코너 돌파력이 승부를 가릅니다！",
        "intro":    "나카야마 경마장. 짧은 직선과 급경사. 체력과 코너 기술의 레이스.",
    },
    "tokyo": {
        "straight": "도쿄의 긴 직선！ 525m！ 진짜 실력이 드러나는 무대입니다！",
        "hill":     "",
        "corner":   "도쿄의 넓은 코스！ 포지션 싸움이 핵심입니다！",
        "intro":    "도쿄 경마장. 525m 긴 직선. 추입마에게 유리한 코스.",
    },
    "hanshin": {
        "straight": "한신의 직선！ 외회り 474m！ 강한 말이 살아남습니다！",
        "hill":     "한신의 급경사！ 이 오르막을 넘은 자가 챔피언입니다！",
        "corner":   "한신의 코너！ 외회り와 내회り의 차이가 전략을 바꿉니다！",
        "intro":    "한신 경마장. 급경사와 긴 직선. 스태미나의 시험장.",
    },
    "kyoto": {
        "straight": "교토의 직선！ 403m！ 여기서 모든 것이 결정됩니다！",
        "hill":     "교토 3코너의 내리막！ 이 내리막에서 타이밍을 잡는 것이 핵심！",
        "corner":   "교토 3코너 내리막！ 여기서 선행마가 살아납니다！",
        "intro":    "교토 경마장. 3코너 내리막. 도주·선행마의 성지.",
    },
    "niigata": {
        "straight": "니가타의 긴 직선！ JRA 최장！ 지구력이 전부입니다！",
        "hill":     "",
        "corner":   "니가타의 평탄한 코스！ 페이스 조절이 승부를 가릅니다！",
        "intro":    "니가타 경마장. JRA 최장 직선. 추입마가 폭발하는 코스.",
    },
    "chukyo": {
        "straight": "주쿄의 직선！ 412m！ 언덕을 넘은 자가 웃습니다！",
        "hill":     "주쿄의 언덕！ 급경사가 직선 中間에！ 체력 소모가 관건！",
        "corner":   "주쿄의 코너！ 급경사와 함께 쏟아집니다！",
        "intro":    "주쿄 경마장. 직선 중간의 언덕. 체력 분배가 핵심.",
    },
    "hakodate": {
        "straight": "하코다테의 직선！ 260m！ 선행마가 버텨냅니다！",
        "hill":     "",
        "corner":   "하코다테의 급코너！ 코너 기술이 승부를 가릅니다！",
        "intro":    "하코다테 경마장. 260m 짧은 직선. 선행마 유리.",
    },
    "sapporo": {
        "straight": "삿포로의 직선！ 266m！ 코너 마지막 힘 비축이 열쇠！",
        "hill":     "",
        "corner":   "삿포로의 평탄한 코너！ 평등한 조건에서의 실력 싸움！",
        "intro":    "삿포로 경마장. 평탄한 코스. 순수 실력의 대결.",
    },
    "fukushima": {
        "straight": "후쿠시마의 직선！ 292m！ 선두 다툼이 치열합니다！",
        "hill":     "",
        "corner":   "후쿠시마의 急コーナー！ 위치 선정이 승부처！",
        "intro":    "후쿠시마 경마장. 짧은 직선. 코너 기술의 차이가 나온다.",
    },
    "kokura": {
        "straight": "고쿠라의 직선！ 293m！ 선행마의 무대입니다！",
        "hill":     "",
        "corner":   "고쿠라의 빠른 코너！ 선행마가 유리한 코스！",
        "intro":    "고쿠라 경마장. 서일본의 경마. 빠른 코너.",
    },
}

def get_venue_note(venue_key: str, note_type: str) -> str:
    """경마장 특색 문구 반환"""
    v = VENUE_NOTES.get(venue_key, {})
    return v.get(note_type, "")


# ════════════════════════════════════════════════════════
# 각질(脚質)별 해설 풀
#
# 추입(追い込み) — 최후방에서 한 번에 뚫고 나옴
# 선입(差し)    — 중단에서 직선 스퍼트
# 선행(先行)    — 선단에 자리잡고 지구력으로 버팀
# 도주(逃げ)    — 처음부터 선두, 버텨내는 드라마
# ════════════════════════════════════════════════════════

# 추입 — 코너별 기다림의 서사
OIMIKO_WAIT = [   # 2~3코너: 뒤에서 기다리는 표현
    "{horse} 아직 후방. {jockey} 기수, 때를 기다립니다.",
    "{horse} 최후방 가까이. 그러나 {jockey} 기수, 침착합니다.",
    "뒤에서 달리는 {horse}. 이 말의 진짜 승부처는 직선입니다.",
    "{horse} 후방에서 숨을 고릅니다. 직선에서 한 번에 뚫습니다.",
]

OIMIKO_4CORNER = [  # 4코너: 본격 움직임 시작
    "4코너！ {horse}가 드디어 움직이기 시작했습니다！ 외곽으로！",
    "자！ {horse}！ 후방에서 대외로 나왔습니다！ 이제부터입니다！",
    "4코너！ {horse}！ 바깥으로 활로를 찾습니다！ 뻗어나옵니다！",
    "지금입니다！ {horse}가 포지션을 올립니다！ 4코너！",
]

OIMIKO_FINAL = [   # 최종직선: 폭발
    "왔다！ 왔다！ {horse}가 왔다！ 대외에서 뚫습니다！！！",
    "대외에서！ {horse}！ {horse}！ 믿을 수 없는 추입！！！",
    "{horse}가 왔다！ 후방에서 한 번에！ {horse}！！！",
    "후방에서 일거에！ {horse}！ {horse}！ 뻗어나옵니다！！！",
]

OIMIKO_WIN = [     # 추입 우승 착지
    "{jockey} 기수！ 완벽한 타이밍！ {horse}！ 후방에서 정상을 빼앗았습니다！！！",
    "{horse}！ {horse}！ {horse}！！！ {jockey}！ 추입의 예술입니다！！！",
    "마지막에 웃는 자가 진짜 강한 자입니다！ {horse}！ {jockey}！！！",
]

# 선입(差し) — 중단에서 직선 스퍼트
SASHI_WAIT = [
    "{horse} 중단에서 리듬을 타고 있습니다. 호시탐탐 기회를 노립니다.",
    "{horse} 중단. {jockey} 기수가 포지션을 가늠하고 있습니다.",
    "{horse} 중단에서 여유 있는 달리기. 선두는 시야에 있습니다.",
]

SASHI_3CORNER = [
    "3코너！ {horse}가 움직이기 시작합니다！ 외곽으로 나옵니다！",
    "3코너！ {horse}！ {jockey} 기수의 손이 움직입니다！",
    "여기다！ {horse}！ 3코너에서 포지션 상승！ 바깥으로！",
]

SASHI_FINAL = [
    "{horse}！ 중단에서 뻗어나왔습니다！ {horse}！！！",
    "好位(호위)에서！ {horse}！ 직선으로 쏘아나옵니다！！！",
    "{horse}！ 선두가 보입니다！ 따라잡을 수 있습니다！！！",
]

SASHI_WIN = [
    "{jockey} 기수！ 완벽한 위치 선정！ {horse}！！！",
    "{horse}！ {horse}！ {horse}！！！ 중단에서 일직선！！！",
    "이것이 선입의 교과서입니다！ {horse}！ {jockey}！！！",
]

# 선행(先行) — 선단에서 버텨내는 드라마
SENKOU_EARLY = [
    "{horse} 선단에 자리를 잡았습니다. 좋은 포지션입니다.",
    "{horse} 선단 {pos}번째. {jockey} 기수, 페이스를 조절합니다.",
    "{horse} 선단에서 리듬을 잡았습니다. 여기서 버텨낼 수 있을까요.",
]

SENKOU_MID = [
    "{horse} 선단을 유지합니다. 추격마들의 기세가 보입니다.",
    "{horse} 선단에서 버팁니다. 남은 힘이 관건입니다.",
    "{horse} 선두권. {jockey} 기수, 자신의 페이스로 달립니다.",
]

SENKOU_FINAL = [
    "선단에서 뻗어나옵니다！ {horse}！ 버텨낼 수 있습니다！",
    "{horse}！ 선두권에서 직선！ 이 말의 지구력을 보십시오！",
    "선단의 {horse}！ 추격마들을 거부합니다！ 버팁니다！！！",
]

SENKOU_WIN = [
    "{horse}！ {horse}！ {horse}！！！ 선단에서 끝까지 버텼습니다！！！",
    "{jockey} 기수！ 완벽한 페이스 배분！ {horse}！！！",
    "선단에서 선단으로！ {horse}！ 이것이 선행의 힘입니다！！！",
]

# 도주(逃げ) 버팀 — 기존 KIKKA_RUNAWAY보다 다양하게
ESCAPE_MID = [
    "도주！ {horse}가 버팁니다. 추격마들이 오고 있습니다.",
    "{horse} 선두！ 그러나 후방의 발소리가 들려옵니다.",
    "{horse} 단독 선두！ 언제까지 이 리드를 지킬 수 있을까요.",
    "도주 {horse}！ 아직 여유가 있습니다. 그러나 추격이 시작됩니다.",
]

ESCAPE_4CORNER = [
    "{horse} 여전히 선두！ 4코너！ 추격마들이 바짝 다가왔습니다！",
    "도주 {horse}！ 4코너에서도 선두！ 버텨낼 수 있겠습니까！",
    "{horse} 선두！ 4코너！ {jockey} 기수가 필사적으로 달립니다！",
]

ESCAPE_FINAL_HOLD = [
    "버티고 있습니다！ {horse}！ 버티고 있습니다！！！",
    "{horse}！ {horse}！ 도주로 끝까지！ 버텨냅니다！！！",
    "도주 {horse}！ 선두를 놓치지 않습니다！ {horse}！！！",
]

ESCAPE_FINAL_CAUGHT = [
    "{horse}가 잡혔습니다. 장거리 도주의 대가를 치릅니다.",
    "도주 {horse}，한계가 왔습니다. 추격마에게 선두를 내줍니다.",
]

ESCAPE_WIN = [
    "{horse}！ {horse}！ {horse}！！！ 도주 완승！！！ 끝까지 버텼습니다！！！",
    "도주 완봉승！ {horse}！ {jockey} 기수！ 완벽한 페이스 조절！！！",
    "{horse}！ 아무도 잡지 못했습니다！ 도주로 정상！！！",
]


# ════════════════════════════════════════════
# 스프린트 전용 해설 (1200~1400m)
# 레이스 전체 = 중거리의 최종직선 하나
# ════════════════════════════════════════════

SPRINT_PRE_RACE = [
    "전광석화의 6펄롱 전！ {field}두가 1200m에 집결했습니다.",
    "전광석화의 단거리 결전！ {field}두 출전.",
    "스프린트의 정점을 가리는 레이스！ {field}두가 게이트를 기다립니다.",
]

SPRINT_START = [
    "스타트！ 순식간에 선두 다툼！ {leader}이 나섭니다！",
    "달립니다！ 눈 깜짝할 사이에！ 선두 {leader}！",
    "게이트 오픈！ 폭발합니다！ {leader} 선두！",
]

SPRINT_FINAL_200 = [
    "200을 끊었습니다！ {horse}！ {horse}！ {horse}！！！",
    "200！ {horse}다！ {horse}다！ 결승선！！！",
    "남은 200！ {horse}가 왔다！ {horse}가 왔다！！！",
]

SPRINT_RESULT = [
    "{horse}！ 상가리 3펄롱 {last3}초！ 압도적입니다！",
    "우승 타임 {time}！ {horse}！ 스프린트의 왕！！！",
    "{horse}！ {horse}！ {horse}！！！ 전광석화의 질주！！！",
]

# ════════════════════════════════════════════
# 클래식 전용 해설
# ════════════════════════════════════════════

CLASSIC_SATSUKI = [  # 사츠키상 - 2000m 속도
    "자！ 봄의 성장은 겨울의 서열을 바꾸었는가！",
    "세 살 최강을 가리는 결전！ 클래식 첫 관문！",
    "이 봄을 기다려온 말들이 달립니다！",
]

CLASSIC_DERBY = [  # 더비 - 2400m 격
    "평생 단 한 번의 더비！ 이 말들에게 다음은 없습니다！",
    "세 살 최고의 무대！ 더비！ 오직 한 번의 기회！",
    "더비를 제패한 말만이 역사에 이름을 남깁니다！",
]

CLASSIC_KIKKA = [  # 국화상 - 3000m 스태미나
    "가을！ 3000m！ 마지막 관문！ 국화의 무대！",
    "스태미나의 왕자를 가리는 최후의 클래식！",
    "봄의 두 관문을 넘은 말들이 가을에 다시 집결합니다！",
]

KIKKA_RUNAWAY = [  # 국화상 도주말 버티는 장면
    "도주！ 도주！ 도주！ {horse}가 버팁니다！ 버팁니다！",
    "{horse} 버티고 있습니다！ 버티고 있습니다！ 버티고 있습니다！",
    "도주！ {horse} 아직 버팁니다！ 아직입니다！ 아직！",
]

KIKKA_SKY_FINISH = [  # 국화상 시적 마무리 (セイウンスカイ 스타일)
    "오늘의 {venue} 하늘과 똑같습니다！ {horse}！ {horse}！！！",
    "{horse}！ 이 가을 하늘처럼 거침없이 달렸습니다！！！",
    "전통에 새 이름이 새겨집니다！ {horse}！！！",
]

# ════════════════════════════════════════════
# 더트 레이스 전용
# ════════════════════════════════════════════

DIRT_MID = [
    "{horse}이 모래 위를 달립니다！ {pos}！",
    "모래가 튀깁니다！ {horse} {pos}에서 기회를 노립니다！",
    "{horse} {pos}！ 더트의 강자들이 한자리에 모였습니다！",
]

DIRT_FINAL_INTERLEAVE = [
    "{horse1}！ {horse1}！ {horse2}！ {horse2}！ 어느 쪽이냐！",
    "{horse1}과 {horse2}！ 모래 위의 혈투！ 어느 쪽이냐！！！",
    "나란히！ 나란히！ {horse1}과 {horse2}！ 나란한 채로！！！",
]

DIRT_RESULT = [
    "{horse}！ 이것이 더트의 강함입니다！",
    "{horse}！ 모래 위의 왕자！！！",
    "{horse}！ {horse}！ {jockey}！ 더트 G1 제패！！！",
]

# ════════════════════════════════════════════
# 데뷔전 / 미승리전 전용
# ════════════════════════════════════════════

DEBUT_INTRO = [
    "오늘 {field}두가 처음으로 이 무대에 섭니다.",
    "{field}두의 데뷔전！ 미래의 별들이 첫 발을 내딛습니다.",
    "이 중 몇 마리가 클래식 무대에 서게 될까요. {field}두 출전.",
]

DEBUT_MID = [
    "{horse} {pos}에서 달립니다. 첫 레이스, 아직 가능성을 모릅니다.",
    "{horse} {pos}. 데뷔전의 긴장감 속에서 달리고 있습니다.",
    "{horse} {pos}. 이 말의 진짜 실력은 오늘 처음 드러납니다.",
]

DEBUT_RESULT_WIN = [
    "{horse}！ 데뷔 우승！ 이 말의 미래가 기대됩니다！",
    "{horse} 데뷔전에서 우승！ 앞으로가 더 기대됩니다！",
    "첫 레이스에서 {horse}！ 이 말은 다릅니다！",
]

DEBUT_RESULT_LOSS = [
    "{horse} {pos}착으로 데뷔전을 마쳤습니다. 다음을 기약합니다.",
    "오늘은 {pos}착. {horse}에게는 아직 시간이 있습니다.",
    "{horse} {pos}착. 데뷔전. 이제 시작입니다.",
]

# ════════════════════════════════════════════
# 마일 챔피언십 / 압도적 실력차
# ════════════════════════════════════════════

DOMINANT_WIN = [
    "이것은 차원이 다릅니다！ {horse}！ 이것이 진짜 실력！！！",
    "{horse}！ 비교가 되지 않습니다！ 이것이 최강！！！",
    "압도적입니다！ 이것이 {horse}의 진짜 힘！！！",
]


def _call_claude(prompt: str, max_tokens: int = 250) -> Optional[str]:
    try:
        data = json.dumps({
            "model":      "claude-sonnet-4-6",
            "max_tokens": max_tokens,
            "messages":   [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            result = json.loads(resp.read().decode())
            return result["content"][0]["text"].strip()
    except Exception:
        return None


def _pos(pos: int, field: int) -> str:
    if pos == 1:   return "선두"
    if pos == 2:   return "2번째"
    if pos <= field // 3:   return f"선단 {pos}번째"
    if pos <= field * 2//3: return f"중단 {pos}번째"
    return f"후방 {pos}번째"


# ═══════════════════════════════════════════════════════
# 7단계 해설 클래스
# ═══════════════════════════════════════════════════════

class RaceCommentary:

    def __init__(
        self,
        horse_name:   str,
        jockey_name:  str,
        race_name:    str,
        grade:        str,
        distance_m:   int,
        field_size:   int,
        temperament:  str,
        surface:      str,
        weather:      str,
        venue_key:    str = "tokyo",
    ):
        self.horse       = horse_name
        self.jockey      = jockey_name
        self.race        = race_name
        self.grade       = grade
        self.dist        = distance_m
        self.field       = field_size
        self.temperament = temperament
        self.surface     = surface
        self.weather     = weather
        self.venue_key   = venue_key
        self._cache: dict[str, str] = {}

        self.is_sprint   = distance_m <= 1400
        self.is_dirt     = surface == "dirt"
        self.is_debut    = grade in ("maiden", "debut", "pre_op")
        self.is_classic  = grade == "g1" and distance_m >= 2000
        self.is_kikka    = grade == "g1" and distance_m >= 3000
        self.is_mile     = 1500 <= distance_m <= 1700
        self.pace_style  = "mid"
        self.is_last_race    = False   # 현역 마지막 레이스
        self.is_triple_crown = False   # 삼관 달성 가능 레이스

    def set_pace_style(self, preferred_pace: str) -> None:
        self.pace_style = preferred_pace

    def set_drama_flags(self, last_race: bool = False, triple_crown: bool = False) -> None:
        """드라마틱 플래그 설정"""
        self.is_last_race    = last_race
        self.is_triple_crown = triple_crown

    def venue_note(self, note_type: str = "straight") -> str:
        return get_venue_note(self.venue_key, note_type)

    # ─────────────────────────────────────────────────────────
    # 전체 필드 실황 — 모든 말이 언급된다
    # ─────────────────────────────────────────────────────────

    def _full_field_call(self, sit) -> list[str]:
        """
        코너 시점 전체 필드를 실황 중계 스타일로 읽는다.
        선두부터 후방까지 전 말을 언급. 플레이어 말은 항상 포함.
        """
        snap = getattr(sit, 'field_snapshot', [])
        n    = len(snap)
        my   = self.horse
        jk   = self.jockey
        lines = []
        if not snap:
            return lines

        def pos_of(h):
            try: return snap.index(h) + 1
            except ValueError: return n

        my_pos = pos_of(my)

        # ── 선두 그룹 (1~4위) ──
        front = snap[:min(4, n)]
        if front[0] == my:
            lines.append(f"선두！ {my}！ {jk} 기수！")
        else:
            lines.append(f"선두 {front[0]}！")

        mid_parts = []
        for i, h in enumerate(front[1:], 2):
            if h == my:
                mid_parts.append(f"{i}번째에 {my}！ {jk} 기수！")
            else:
                mid_parts.append(f"{i}번째 {h}.")
        if mid_parts:
            lines.append("  ".join(mid_parts))

        # ── 중단 그룹 ──
        mid_start = min(4, n)
        mid_end   = max(mid_start, n - 3)
        mid       = snap[mid_start:mid_end]
        if mid:
            mid_line_parts = []
            # 플레이어 말이 중단에 있는 경우 우선 언급
            if my_pos - 1 in range(mid_start, mid_end):
                mid_line_parts.append(f"{my} {my_pos}번째. {jk} 기수.")
            # 주변 말 2~3마리
            for idx in range(mid_start, min(mid_start + 3, mid_end)):
                h = snap[idx]
                if h != my:
                    mid_line_parts.append(f"{h}")
            if mid_line_parts:
                lines.append("중단: " + ",  ".join(mid_line_parts) + ".")

        # ── 후방 그룹 (뒤 3마리) ──
        if n > 5:
            back = snap[max(0, n - 3):]
            back_parts = []
            my_in_back = False
            for h in back:
                if h == my:
                    back_parts.insert(0, f"후방에서 {my}！ {jk} 기수, 때를 기다립니다！")
                    my_in_back = True
                else:
                    back_parts.append(h)
            my_back   = [p for p in back_parts if my in p]
            rest_back = [p for p in back_parts if my not in p][:2]
            if my_back:
                lines.append(my_back[0])
            if rest_back:
                lines.append("후방: " + ",  ".join(rest_back) + ".")

        return lines

    def _race_type_tag(self) -> str:
        """레이스 유형 태그"""
        if self.is_debut:    return "debut"
        if self.is_sprint:   return "sprint"
        if self.is_dirt:     return "dirt"
        if self.is_kikka:    return "kikka"
        if self.is_classic:  return "classic"
        if self.is_mile:     return "mile"
        return "standard"

    # ──────────────────────────────────────────────────
    # [1] 게이트 입장 전 — 레이스 소개
    # ──────────────────────────────────────────────────

    def pre_gate(
        self,
        popularity:   int,
        odds:         float,
        gate_no:      int,
        weight:       float,
        pre_drama:    list[str],
        rivals:       list[str],
    ) -> list[str]:
        lines = []
        grade_label = {
            "g1": "G1", "g2": "G2 중상", "g3": "G3 중상",
            "open": "오픈특별", "maiden": "미승리전",
        }.get(self.grade, self.grade.upper())
        surf_label   = "잔디" if self.surface == "turf" else "더트"
        weather_label = {"sunny":"맑음","cloudy":"흐림","rainy":"비","heavy_rain":"폭우"}.get(self.weather, "맑음")

        # 레이스 유형별 헤더
        if self.is_sprint:
            type_line = random.choice(SPRINT_PRE_RACE).format(field=self.field)
        elif self.is_debut:
            type_line = random.choice(DEBUT_INTRO).format(field=self.field)
        elif self.is_kikka:
            type_line = random.choice(CLASSIC_KIKKA)
        elif "사츠키" in self.race or (self.is_classic and self.dist <= 2000):
            type_line = random.choice(CLASSIC_SATSUKI)
        elif "더비" in self.race or (self.is_classic and self.dist == 2400):
            type_line = random.choice(CLASSIC_DERBY)
        elif self.is_dirt:
            type_line = random.choice(DIRT_PRE_INTRO).format(
                dist=self.dist, field=self.field)
        else:
            type_line = f"{self.field}두가 게이트를 향합니다."

        venue_intro = self.venue_note("intro")
        lines.append(
            f"{'─'*52}\n"
            f"  {self.race}  {grade_label} {self.dist}m  "
            f"{surf_label}  날씨: {weather_label}\n"
            f"  {self.field}두 출전\n"
            f"{'─'*52}"
        )
        if venue_intro:
            lines.append(f"\n  📍 {venue_intro}")
        lines.append(f"\n  {type_line}")

        if rivals and not self.is_debut:
            lines.append(f"  주목마: {', '.join(rivals[:3])}. 그리고 {self.horse}.")

        temp_desc = {
            "hot":"다혈질 기성으로 유명한","calm":"냉정하고 안정적인",
            "brave":"어떤 마군에서도 굴하지 않는","nervous":"예민하지만 잠재력이 넘치는",
            "lazy":"한 번 불이 붙으면 걷잡을 수 없는",
        }.get(self.temperament, "")
        pop_desc = {
            1:"단연 1번인기. 이 말을 막을 자가 있을까요.",
            2:"2번인기. 강력한 우승 후보입니다.",
            3:"3번인기. 충분한 실력을 갖추고 있습니다.",
        }.get(popularity, f"{popularity}번인기입니다.")

        lines.append(
            f"\n  {self.horse}. 게이트 {gate_no}번. {pop_desc}\n"
            f"  기수는 {self.jockey}. 부담 중량 {weight:.1f}kg. 배당 {odds:.1f}배.\n"
            f"  {temp_desc} 이 말이 오늘 어떤 이야기를 쓸까요."
        )
        if pre_drama and not self.is_debut:
            lines.append(f"\n  {random.choice(pre_drama[:3])}")

        # 마지막 레이스 특별 소개
        if self.is_last_race:
            intro = random.choice(LAST_RACE_INTRO).format(horse=self.horse)
            lines.append(f"\n  {intro}")

        # 삼관 도전 특별 소개
        if self.is_triple_crown and self.is_classic:
            lines.append(
                f"\n  오늘 {self.horse}이(가) 이기면 삼관왕입니다."
                f" 역사가 만들어지는 날이 될 수도 있습니다."
            )

        lines.append(f"\n  자. 전 말이 게이트에 수납됩니다.")
        return lines
        grade_label = {
            "g1": "G1", "g2": "G2 중상", "g3": "G3 중상",
            "open": "오픈특별", "maiden": "미승리전",
        }.get(self.grade, self.grade.upper())
        surf_label = "잔디" if self.surface == "turf" else "더트"
        weather_label = {
            "sunny": "맑음", "cloudy": "흐림",
            "rainy": "비", "heavy_rain": "폭우",
        }.get(self.weather, "맑음")

        lines.append(
            f"{'─'*52}\n"
            f"  {self.race}  {grade_label} {self.dist}m  "
            f"{surf_label}  날씨: {weather_label}\n"
            f"  {self.field}두 출전\n"
            f"{'─'*52}"
        )

        # 라이벌 소개 (상위 인기마 중심)
        lines.append(f"\n  지금 {self.field}두가 게이트로 향합니다.")

        if rivals:
            lines.append(
                f"  주목마는 {', '.join(rivals[:3])}."
                f" 그리고 {self.horse}."
            )

        # 내 말 소개
        temp_desc = {
            "hot":     "다혈질 기성으로 유명한",
            "calm":    "냉정하고 안정적인",
            "brave":   "어떤 마군에서도 굴하지 않는",
            "nervous": "예민하지만 잠재력이 넘치는",
            "lazy":    "한 번 불이 붙으면 걷잡을 수 없는",
        }.get(self.temperament, "")

        pop_desc = {
            1: "단연 1번인기. 이 말을 막을 자가 있을까요.",
            2: "2번인기. 강력한 우승 후보입니다.",
            3: "3번인기. 충분한 실력을 갖추고 있습니다.",
        }.get(popularity, f"{popularity}번인기입니다.")

        lines.append(
            f"\n  {self.horse}. 게이트 {gate_no}번. {pop_desc}\n"
            f"  기수는 {self.jockey}. 부담 중량 {weight:.1f}kg. "
            f"배당 {odds:.1f}배.\n"
            f"  {temp_desc} 이 말이 오늘 어떤 이야기를 쓸까요."
        )

        # 드라마 중 하나 소개 (랜덤)
        if pre_drama:
            drama = random.choice(pre_drama[:3])
            lines.append(f"\n  {drama}")

        lines.append(f"\n  자. 전 말이 게이트에 수납됩니다.")
        return lines

    # ──────────────────────────────────────────────────
    # [2] 출발 & 1코너
    # ──────────────────────────────────────────────────

    def corner1(self, sit) -> str:
        """1코너 — 전체 필드 실황 후 플레이어 말 강조"""
        if sit.incidents:
            return "아！ " + sit.incidents[0] + " 혼란 속에 달립니다！"

        # 전체 필드 실황 생성
        field_lines = self._full_field_call(sit)
        if field_lines:
            return "\n".join(field_lines)

        # 폴백
        pos = _pos(sit.my_pos, sit.field_size)
        return "스타트！ " + self.horse + " " + pos + "에서 출발합니다."

    def corner2(self, sit) -> str:
        pos = _pos(sit.my_pos, sit.field_size)
        gap = sit.gap_to_leader
        pace_comment = {
            "하이 페이스":   "상당히 빠른 페이스입니다！ 체력 소모가 걱정됩니다.",
            "평균 페이스":   "평균적인 페이스. 안정된 흐름입니다.",
            "슬로우 페이스": "여기까지는 느린 페이스. 직선 승부가 될 것입니다.",
        }.get(sit.pace_type, "")
        time_line = ("1000m 통과 " + str(sit.pace_time) + ". " + pace_comment + "\n") if sit.pace_time else ""

        if self.pace_style == "back":
            wait = random.choice(OIMIKO_WAIT).format(horse=self.horse, jockey=self.jockey)
            return "반환점 방향을 통과합니다. " + time_line + "  " + wait
        elif self.pace_style == "front":
            if sit.my_pos == 1:
                if self.is_dirt:
                    hold = random.choice(DIRT_ESCAPE_HOLD).format(
                        horse=self.horse, rival=sit.leader_name or "추격마", n="3")
                else:
                    hold = random.choice(ESCAPE_MID).format(horse=self.horse)
                return "반환점. " + time_line + "  " + hold
            else:
                return "반환점 방향. " + time_line + "  " + self.horse + " " + pos + ". 선단을 유지합니다."
        else:
            wait = random.choice(SASHI_WAIT).format(horse=self.horse, jockey=self.jockey)
            return "반환점. " + time_line + "  " + wait

    def corner3(self, sit) -> str:
        pos = _pos(sit.my_pos, sit.field_size)
        gap = sit.gap_to_leader

        # 스프린트 — 여기가 사실상 직선 진입
        if self.is_sprint:
            if sit.my_pos == 1:
                return f"3코너！ {self.horse}！ 선두！ 직선으로 향합니다！"
            elif sit.my_pos <= 3:
                return f"3코너！ {self.horse} {pos}！ 선두까지 {_fmt_gap(gap)}！"
            else:
                return f"3코너！ {self.horse} {pos}！ 남은 거리가 없습니다！"

        # 국화상 — 도주말이 버티는 경우
        if self.is_kikka and sit.my_pos == 1:
            return random.choice(KIKKA_RUNAWAY).format(horse=self.horse)

        openers = ["자！ 3코너！", "3코너를 돌았습니다！", "자. 여기서부터입니다！"]
        base = random.choice(openers) + f" {self.horse} {pos}！"

        if sit.my_pos == 1:
            base += f" {self.horse}이 여전히 선두를 지킵니다！"
        elif sit.movement.startswith("상승"):
            base += f" {sit.movement}！ 올라갑니다！ 선두까지 {_fmt_gap(gap)}！"
        elif sit.my_pos <= sit.field_size // 3:
            base += f" 선단에서 기회를 노립니다. 선두까지 {_fmt_gap(gap)}."
        else:
            base += f" 아직 {pos}. 여기서 움직일 수 있을까요. 선두까지 {_fmt_gap(gap)}."

        if sit.beside_horse:
            base += f" 바로 옆 {sit.beside_horse}."
        if sit.incidents:
            base += f" {sit.incidents[0]}"
        return base

    def corner4(self, sit) -> str:
        pos = _pos(sit.my_pos, sit.field_size)
        gap = sit.gap_to_leader

        # 스프린트 — 이미 200m 부근
        if self.is_sprint:
            return random.choice(SPRINT_FINAL_200).format(horse=self.horse)

        # 클래식 포에틱 + 경마장 특색
        if self.is_classic and not self.is_kikka:
            venue_str = self.venue_note("hill") or self.venue_note("straight")
            if sit.my_pos <= 3:
                return (f"4코너！ {self.horse} {pos}！ {self.jockey} 기수！"
                        f" 선두까지 {_fmt_gap(gap)}！"
                        + (f" {venue_str}" if venue_str else " 영광이 기다립니다！！！"))
            else:
                return f"4코너！ {self.horse} {pos}！ 봄의 성장이 지금 시험대에 오릅니다！"

        # 국화상 도주 클라이맥스
        if self.is_kikka and sit.my_pos == 1:
            return f"4코너！ {self.horse} 아직 선두！ 버티고 있습니다！ 버티고 있습니다！！！"

        # 더트 — 위치별 분기
        if self.is_dirt:
            if sit.my_pos == 1 and self.pace_style == "front":
                lead_txt = random.choice(DIRT_LEAD_EXPAND).format(horse=self.horse)
                return f"4코너！ {lead_txt}"
            elif sit.my_pos <= 2:
                return (f"4코너！ {self.horse} {pos}！ 모래 위의 혈투가 최고조에 달합니다！！！")
            elif sit.movement.startswith("상승"):
                return random.choice(DIRT_BREAKTHROUGH).format(
                    horse=self.horse, jockey=self.jockey)

        # 데뷔전
        if self.is_debut:
            if sit.my_pos <= 3:
                return f"4코너！ {self.horse} {pos}！ 데뷔전！ 이 말의 가능성이 드러납니다！"
            else:
                return f"4코너. {self.horse} {pos}. 데뷔전. 이 경험이 다음을 만들 것입니다."

        if sit.my_pos == 1:
            return (f"4코너！ {self.horse}이 선두！ {self.jockey} 기수！ 이제 직선만 남았습니다！")
        elif sit.my_pos <= 3:
            return (f"4코너를 돌았습니다！ {self.horse} {pos}！"
                    f" 선두 {sit.leader_name}까지 {_fmt_gap(gap)}！"
                    f" {self.jockey} 기수의 손이 움직이기 시작합니다！")
        elif sit.my_pos <= sit.field_size // 2:
            return (f"4코너！ {self.horse} {pos}！ 아직 {_fmt_gap(gap)} 차이！ 직선 승부！")
        else:
            return (f"4코너. {self.horse} {pos}. 선두까지 {_fmt_gap(gap)}."
                    f" 이 말 특유의 무언가가 필요합니다.")


    # ──────────────────────────────────────────────────
    # [6] 최종 직선 — 언어 붕괴, 이름 절규
    # ──────────────────────────────────────────────────

    def final_straight(self, final_sit) -> list[str]:
        """
        최종직선은 한 번에 출력하지 않고 여러 줄을 순서대로 반환.
        play.py에서 0.5초 간격으로 출력.
        """
        lines = []
        pos  = final_sit.my_pos_200m
        gap  = final_sit.gap_200m
        rival = final_sit.rival_200m
        h    = self.horse
        j    = self.jockey

        # ── 200m 진입 + 경마장 직선 + 전체 필드 순위 ──
        venue_str = self.venue_note("straight")
        snap_f    = getattr(final_sit, 'field_snapshot_200m', [])

        # 선두 3마리 콜 (전체 필드 스냅샷 있을 때)
        if snap_f and len(snap_f) >= 3:
            top3 = "선두 " + snap_f[0] + "！  "
            top3 += "2번째 " + snap_f[1] + "！  "
            top3 += "3번째 " + snap_f[2] + "！"
            lines.append((f"자！ {venue_str} " if venue_str else "자！ 직선이다！ ") + top3)
        elif pos == 1:
            lines.append(
                (f"자！ {venue_str} " if venue_str else "자！ 직선이다！ ")
                + f"{h}이 선두！ {h}！ {h}！"
            )
        elif pos <= 3:
            lines.append(
                (f"자！ {venue_str} " if venue_str else "자！ 직선！ ")
                + f"{h} {_pos(pos, self.field)}！ 선두까지 {_fmt_gap(gap)}！"
            )
        else:
            lines.append(
                f"직선에 들어섭니다. {h} {_pos(pos, self.field)}."
                f" 선두까지 {_fmt_gap(gap)}. 역전은 가능한가."
            )

        # ── 200m 진입 후 추격 ──
        if final_sit.guts_fired:
            lines.append(
                f"왔다！ 왔다！ {h}가 왔다！"
                f" 지쳐있음에도 포기하지 않습니다！"
                f" 이 말의 근성이 폭발했습니다！！！"
            )
        elif final_sit.had_runaway and pos <= 3:
            lines.append(
                f"믿을 수 없습니다！ {h}가 돌아왔습니다！"
                f" 도주로 크게 뒤처졌던 그 말이！"
            )
        elif pos == 1:
            if self.is_dirt and self.pace_style == "front":
                # 더트 도주 버팀 — 스마트 팔콘 스타일 (마신 차 줄이기)
                rival_name = rival or "추격마"
                gap_n = "2" if gap and gap < 1.0 else "3"
                lines.append(
                    random.choice(DIRT_ESCAPE_HOLD).format(
                        horse=h, rival=rival_name, n=gap_n)
                )
            else:
                lines.append(
                    f"버텨냅니다！ {h}！ {h}！ {j} 기수！"
                    f" 선두를 놓지 않습니다！"
                )
        elif pos == 2 and rival:
            lines.append(
                f"{h}와 {rival}！ 나란히！ 나란히！"
                f" 한 발도 양보하지 않습니다！"
            )
        elif pos <= 4:
            lines.append(
                f"{h}가 왔다！ {h}가 왔다！"
                f" 외곽에서 뚫고 나옵니다！"
            )
        else:
            lines.append(
                f"{h}. 아직 버티고 있습니다."
                f" 이 말의 마지막 힘이 남아있습니다."
            )

        # ── 결승선 직전 — 경쟁마 이름 + 드라마 ──
        if self.is_triple_crown:
            lines.append(random.choice(TRIPLE_CROWN_FINAL).format(horse=h))
        elif final_sit.result_type == "photo" or final_sit.photo_finish:
            rival_name = rival or "선두마"
            # 박빙 대결 — 두 패턴 혼합
            if random.random() < 0.5:
                lines.append(random.choice(KING_HOLDS_THRONE).format(
                    horse=h, rival=rival_name))
            else:
                lines.append(random.choice(RIVAL_BATTLE).format(
                    horse=h, rival=rival_name))
        elif final_sit.result_type == "dominant":
            if random.random() < 0.4:
                lines.append(random.choice(DOMINANT_GAP).format(horse=h))
            else:
                lines.append(random.choice(DOMINANT_FINAL).format(horse=h, jockey=j))
        elif final_sit.result_type in ("close", "clear"):
            if rival:
                lines.append(random.choice(RIVAL_BATTLE).format(horse=h, rival=rival))
            else:
                lines.append(f"{h}！ {h}！ {h}！！！")
        elif final_sit.result_type == "comeback":
            lines.append(
                f"기적이 일어나고 있습니다！ {h}！ {h}！ 도주의 실수를 뒤집는다！！！"
            )
        else:
            if self.is_last_race:
                lines.append(f"{h}. 마지막까지 달립니다. 이 말의 최후.")
            else:
                lines.append(f"{h}. {h}. 달리고 있습니다.")

        return lines

    # ──────────────────────────────────────────────────
    # [7] 결착 후 — 가장 다양한 패턴
    # ──────────────────────────────────────────────────

    def post_race(self, narrative) -> list[str]:
        """
        결착 후 상황별 해설. 순서대로 출력할 줄 리스트 반환.
        """
        from models.race_narrative import RaceNarrative
        lines = []
        final = narrative.final
        post  = narrative.post
        h     = self.horse
        j     = self.jockey
        pos   = final.final_pos
        gap   = final.final_gap

        # ── 결착 직후 ──

        if final.photo_finish and pos <= 2:
            # 사진 판정
            lines.append("─" * 52)
            lines.append(
                f"  사진 판정입니다！ {h}와 "
                f"{final.rival_200m or '선두마'}！"
                f" 너무 가깝습니다！ 결과를 기다립니다！"
            )
            lines.append(f"  잠시 기다려 주십시오……")
            lines.append("")

            if post.inquiry:
                lines.append(
                    f"  심의 램프가 들어왔습니다！"
                    f" {' vs '.join(post.inquiry_horses)}의 심의입니다."
                )
                if post.inquiry_result == "places_changed":
                    lines.append(f"  순위가 변경됐습니다！")
                else:
                    lines.append(f"  심의 결과 — 결과 그대로입니다.")
                lines.append("")

        elif pos == 1 and final.result_type == "dominant":
            # 압승
            lines.append("─" * 52)
            lines.append(
                f"  {h}！ {h}！ {h}！！！"
                f" {self.race} 우승！！！"
                f" {_fmt_gap(gap)} 차이의 완벽한 승리입니다！！！"
            )

        elif pos == 1:
            lines.append("─" * 52)
            lines.append(
                f"  {h}！ {h}！ {h}！！！"
                f" {self.race} 우승！！！"
            )

        elif pos == 2:
            lines.append("─" * 52)
            lines.append(
                f"  {h} 2착！ 아쉽습니다！"
                f" {_fmt_gap(gap)} 차이. 오늘은 이 차이가 전부였습니다."
            )

        else:
            lines.append("─" * 52)
            lines.append(
                f"  {h} {pos}착으로 레이스를 마쳤습니다."
            )

        # ── 서사 착지 ──

        if pos == 1:
            landing = self._result_landing(final, j, h)
            lines.append(f"\n  {landing}")

        # ── 기록 발표 ──

        lines.append(f"\n  레이스 타임: {post.time_str}")
        if post.new_record:
            rec_txt = random.choice(RECORD_ANNOUNCE).format(
                time=post.record_time or post.time_str)
            lines.append(f"  {rec_txt}")

        # 더트 G1 우승 — 세대교체 or 챔피언 서사
        if self.is_dirt and pos == 1 and self.grade == "g1":
            if random.random() < 0.4:
                gen_txt = random.choice(DIRT_GENERATION).format(horse=h, jockey=j)
                lines.append(f"\n  {gen_txt}")
            else:
                champ_txt = random.choice(DIRT_CHAMPION_STORY).format(horse=h, jockey=j)
                lines.append(f"\n  {champ_txt}")

        # 마지막 레이스 + 우승
        if self.is_last_race and pos == 1:
            lines.append("")
            crowd = random.choice(LAST_RACE_CROWD).format(horse=h)
            lines.append(f"  {crowd}")
            lines.append(
                f"  {bold('이 말과의 마지막 레이스. 관중 모두가 기억할 것입니다.')}"
            )

        # ── 결착 상황 코멘트 ──

        if final.had_runaway and pos == 1:
            lines.append(
                f"\n  도주라는 큰 실수가 있었습니다."
                f" 그러나 이 말의 능력은 그 실수마저 덮어버렸습니다."
                f" 이것이 경마입니다."
            )
        elif final.guts_fired and pos == 1:
            lines.append(
                f"\n  지쳐있음에도 포기하지 않았습니다."
                f" {j} 기수의 채찍 한 번에 답했습니다."
                f" 이 말에게는 보이지 않는 힘이 있습니다."
            )
        elif pos == 2 and gap < 0.20:
            lines.append(
                f"\n  코 차이. 머리 차이. 그 차이에 경마의 모든 것이 담겨 있습니다."
                f" {h}의 달리기는 부끄럽지 않았습니다."
            )
        elif pos >= 6:
            lines.append(
                f"\n  오늘은 이런 날이었습니다."
                f" {h}에게는 다음이 있습니다."
            )

        return lines

    def _result_landing(self, final, jockey: str, horse: str) -> str:
        """우승 서사 착지 — 사카이 마사유키 스타일 + 레이스 유형별"""

        # 마지막 레이스 우승 — 오르페브르 스타일
        if self.is_last_race:
            if random.random() < 0.5:
                return random.choice(ORFEVRE_LAST_WIN).format(horse=horse, jockey=jockey)
            else:
                return random.choice(LAST_RACE_WIN).format(horse=horse, jockey=jockey)

        # 삼관 달성 우승
        if self.is_triple_crown:
            return (
                f"{horse}！ {horse}！ {horse}！！！ 삼관왕！！！ "
                f"{jockey} 기수！ 역사를 만들었습니다！！！"
            )

        # 스프린트 — 속도와 순발력 강조
        if self.is_sprint:
            return random.choice([
                f"{horse}！ {horse}！ {horse}！！！ 전광석화의 질주！ {jockey} 기수！",
                f"상가리 3펄롱！ {horse}！ 이것이 스프린터의 왕！！！",
                f"{horse}！ 스프린트의 정상에 섰습니다！ {jockey}！！！",
            ])

        # 데뷔전 — 조용하고 미래 지향적
        if self.is_debut:
            return random.choice([
                f"{horse} 데뷔 우승！ 이 말의 앞날이 기대됩니다.",
                f"데뷔전 우승！ {horse}！ 이제 시작입니다.",
                f"{horse}！ 첫 번째 레이스, 첫 번째 우승！ 앞으로가 더 기대됩니다.",
            ])

        # 국화상 — 도주 버팀 + 시적 착지
        if self.is_kikka:
            if final.had_runaway or final.result_type == "dominant":
                return random.choice([
                    f"도주！ 도주！ 버텼습니다！ {horse}！ {jockey}！ 국화의 왕！！！",
                    f"{horse}！ {horse}！ 끝까지 버텼습니다！ 이것이 스태미나의 왕！！！",
                    f"국화의 무대！ {horse}！ {jockey}！ 역사에 이름을 새겼습니다！！！",
                ])

        # 더트 — 스크립트 기반 착지
        if self.is_dirt:
            if final.result_type == "dominant":
                return random.choice(DIRT_ESCAPE_WIN).format(
                    horse=horse, jockey=jockey)
            elif final.result_type in ("comeback", "close"):
                return random.choice(DIRT_BREAKTHROUGH).format(
                    horse=horse, jockey=jockey)
            else:
                return random.choice(DIRT_POST_WIN).format(
                    horse=horse, jockey=jockey)

        # 압도적 실력차
        if final.result_type == "dominant":
            return random.choice(DOMINANT_WIN).format(horse=horse, jockey=jockey)

        # 도주 후 우승
        if final.had_runaway:
            return random.choice([
                f"{jockey} 기수！ 도주를 딛고 이루어낸 우승입니다！ 믿을 수 없는 레이스！",
                f"이것이 경마입니다！ 도주 후에도 {horse}은 포기하지 않았습니다！",
            ])

        # 근성 발동
        if final.guts_fired:
            return random.choice([
                f"{jockey} 기수！ {horse}의 근성이 이 레이스를 만들었습니다！",
                f"한계를 넘었습니다！ {horse}！ {jockey}！ 이것이 경마의 감동입니다！",
            ])

        # 일반 우승 — 클래식
        if self.is_classic:
            return random.choice([
                f"{horse}！ {horse}！ {horse}！！！ {jockey} 기수！ 클래식 제패！！！",
                f"{jockey} 기수！ {horse}과 함께 클래식의 정상에 섰습니다！！！",
                f"이것이 경마입니다！ {horse}！ {jockey}！ 오늘의 이 레이스를 잊지 마십시오！",
            ])

        # 일반
        return random.choice([
            f"{jockey} 기수！ 두 주먹을 쥐었습니다！ {horse}！ 꿈을 이루었습니다！",
            f"{horse}！ {horse}！ {jockey} 기수와 함께 정상에 섰습니다！",
            f"이것이 경마입니다！ {horse}！ {jockey}！ 오늘의 이 레이스를 잊지 마십시오！",
        ])

    # ──────────────────────────────────────────────────
    # Claude API 연동 (G1 극적 순간)
    # ──────────────────────────────────────────────────

    def claude_final_call(self, final_sit, narrative) -> Optional[str]:
        """
        G1이고 극적인 상황일 때 Claude API로 즉흥 해설.
        실패 시 None 반환 (호출자가 static으로 폴백).
        """
        if self.grade != "g1":
            return None
        if final_sit.result_type not in ("comeback", "photo", "dead_heat", "dominant"):
            return None

        situation_desc = {
            "comeback": f"도주 후 기적적으로 역전하여 {self.horse}이 우승한 장면",
            "photo":    f"{self.horse}와 {final_sit.rival_200m}의 사진 판정 박빙 승부",
            "dead_heat": f"{self.horse}와 {final_sit.rival_200m}의 사실상 동착",
            "dominant": f"{self.horse}이 {_fmt_gap(final_sit.final_gap)} 차이로 압도적 우승",
        }.get(final_sit.result_type, "")

        prompt = f"""당신은 사카이 마사유키 스타일의 경마 실황 아나운서입니다.

사카이 마사유키의 핵심 패턴:
- "왔다！ 왔다！ {self.horse}가 왔다！" — 이름을 2~3번 점층 반복
- "{self.horse}다！ {self.horse}다！ {self.horse}！" — 이름만으로 절정
- "{self.jockey} 기수, [인생 서사 한 문장]！" — 기수 이야기로 착지
- "이것이 경마입니다！" — 철학적 마무리 가능

상황: {situation_desc}
레이스: {self.race} (G1, {self.dist}m)
말: {self.horse} | 기수: {self.jockey}

실황 마무리 3~4문장. 한국어로. 이름 반복 포함.

[마무리 해설]:"""

        return _call_claude(prompt, 220)


def _fmt_gap(gap: float) -> str:
    if gap < 0.05:   return "코 차이"
    if gap < 0.15:   return "머리 차이"
    if gap < 0.30:   return "목 차이"
    if gap < 0.50:   return "반 마신"
    if gap < 1.50:   return f"{gap:.1f}마신"
    return f"{int(gap)}마신"
