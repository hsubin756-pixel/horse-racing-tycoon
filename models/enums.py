from enum import Enum


class SurfaceType(Enum):
    """마장 종류"""
    TURF = "turf"   # 잔디
    DIRT = "dirt"   # 더트


class DistanceCategory(Enum):
    """거리 적성 카테고리"""
    SPRINT       = "sprint"       # 1000-1400m  단거리
    MILE         = "mile"         # 1400-1800m  마일
    INTERMEDIATE = "intermediate" # 1800-2200m  중거리
    LONG         = "long"         # 2200m+      장거리


class Temperament(Enum):
    """
    기성(氣性) - 말의 성격
    레이스 결과와 훈련 효율에 직접 영향을 준다.
    """
    CALM    = "calm"    # 냉정  : 컨디션 변동 작음, 안정적인 성적
    HOT     = "hot"     # 예민  : 잠재력 높지만 컨디션 기복 큼
    LAZY    = "lazy"    # 나태  : 훈련 효율 낮음, 자극 필요
    BRAVE   = "brave"   # 담력  : 밀집 마군에서 강함, 접촉 페널티 감소
    NERVOUS = "nervous" # 소심  : 게이트 출발 불안정, 선두 회피


class StaffRole(Enum):
    """스태프 역할"""
    TRAINER  = "trainer"   # 조교사  : 훈련 효율 향상
    GROOM    = "groom"     # 마필관리사: 컨디션·피로 관리
    JOCKEY   = "jockey"    # 기수    : 레이스 판단력
    VET      = "vet"       # 수의사  : 부상 회복·예방


class RaceGrade(Enum):
    """레이스 등급 (실제 JRA 체계)"""
    DEBUT  = "debut"   # 신마전 (데뷔전)
    MAIDEN = "maiden"  # 미승리전
    PRE_OP = "pre_op"  # 오픈하위 (3승클래스 등)
    OPEN   = "open"    # 오픈특별 (리스티드 포함)
    G3     = "g3"
    G2     = "g2"
    G1     = "g1"      # 최고 등급


class TrainingType(Enum):
    """훈련 종류"""
    GALLOP      = "gallop"        # 갤럽        : 스피드 중점
    INTERVAL    = "interval"      # 인터벌      : 지구력 중점
    GATE        = "gate"          # 게이트      : 출발 훈련
    REST        = "rest"          # 휴양        : 피로 회복
    TRACK_WORK  = "track_work"    # 모의 레이스 : 가속력+정신력
    # ── 신규 ─────────────────────────────────
    SPRINT_DASH    = "sprint_dash"    # 단거리 대시  : 단거리 적성↑, 스피드↑↑
    LONG_CANTER    = "long_canter"    # 장거리 캔터  : 장거리 적성↑, 지구력↑↑
    MENTAL_CARE    = "mental_care"    # 멘탈 케어    : 정신력↑↑, 피로↓
    DIRT_TRAINING  = "dirt_training"  # 더트 훈련   : 더트 적성↑, 가속↑
    JOINT_TRAINING = "joint_training" # 합동 훈련  : 전체 균형↑, 기수 궁합↑
