"""
auto_simulator.py — 자동 게임 시뮬레이터

목적:
  ML 학습에 충분한 데이터(수백~수천 건)를 생성하기 위해
  게임을 자동으로 N 시즌 돌린다.

  - 말, 기수, 조교사를 랜덤 생성
  - 매 턴 휴리스틱으로 행동 결정 (훈련 종류, 레이스 출전)
  - 결과를 SQLite에 저장
  - 유저가 실제 플레이한 데이터와 같은 DB에 저장됨
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from models.database import (
    init_db, save_race_result, save_training_log, db_stats
)
from models.enums import (
    RaceGrade, SurfaceType, Temperament, TrainingType
)
from models.horse import Horse, Pedigree, Conformation, TrainingRecord
from models.race import Race, RaceEntry, RaceSimulator
from models.staff import Jockey, JockeyType


# ────────────────────────────────────────────
# 랜덤 엔티티 생성
# ────────────────────────────────────────────

SIRE_POOL  = ["Deep Impact", "Orfevre", "Frankel", "Kingman", "Dubawi"]
DAM_POOL   = ["Air Groove", "Storm Cat Mare", "Galileo Mare", "Danehill Mare"]
NAME_POOL  = [
    "SakuraDream", "MoonRider", "StormKing", "GoldenFlash",
    "SilverWind", "IronHorse", "CherryBlossom", "BlueLagoon",
    "RedDawn", "WhiteStorm", "BlackPearl", "GreenValley",
]


def random_horse(name: str | None = None, season: int = 1) -> Horse:
    sire = random.choice(SIRE_POOL)
    dam  = random.choice(DAM_POOL)

    # 거리 적성: 한 거리에 강하게 편중
    dist_best = random.choice(["sprint", "mile", "intermediate", "long"])
    dist_apt  = {
        k: round(random.uniform(0.4, 0.6) + (0.3 if k == dist_best else 0.0), 2)
        for k in ["sprint", "mile", "intermediate", "long"]
    }
    surf_best = random.choice(["turf", "dirt"])
    surf_apt  = {
        "turf": round(random.uniform(0.5, 0.65) + (0.25 if surf_best == "turf" else 0.0), 2),
        "dirt": round(random.uniform(0.5, 0.65) + (0.25 if surf_best == "dirt" else 0.0), 2),
    }

    pedigree = Pedigree(
        sire_name=sire, dam_name=dam,
        surface_aptitude=surf_apt,
        distance_aptitude=dist_apt,
        potential_ceiling=round(random.uniform(0.55, 0.92), 2),
        sire_g1_wins=random.randint(0, 3),
    )
    conf = Conformation(
        height=round(random.uniform(156, 164), 1),
        weight=round(random.uniform(430, 470), 1),
        stride_length=round(random.uniform(0.55, 0.90), 2),
        muscle_quality=round(random.uniform(0.55, 0.88), 2),
        bone_density=round(random.uniform(0.55, 0.85), 2),
    )
    horse = Horse(
        name=name or random.choice(NAME_POOL) + str(random.randint(1, 99)),
        age=random.randint(2, 4),
        pedigree=pedigree,
        conformation=conf,
        temperament=random.choice(list(Temperament)),
    )
    horse.special_skills = []
    horse.inbreeding_penalty = 0.0
    return horse


def random_jockey(name: str | None = None) -> Jockey:
    return Jockey(
        staff_id=f"j_{random.randint(1000,9999)}",
        name=name or f"Jockey_{random.randint(1,99)}",
        weekly_salary=random.randint(40, 100),
        reputation=round(random.uniform(0.45, 0.90), 2),
        jockey_type=random.choice(list(JockeyType)),
        preferred_pace=random.choice(["front", "mid", "back"]),
    )


# ────────────────────────────────────────────
# 자동 시뮬레이터
# ────────────────────────────────────────────

class AutoSimulator:
    """
    N 시즌을 자동으로 시뮬레이션해 SQLite에 데이터를 쌓는다.

    각 '마사'는 말 1~2마리와 기수 풀을 가지며
    매 턴 휴리스틱(피로도 > 60 → 휴양 등)으로 행동을 결정한다.
    """

    RACE_SCHEDULE = [
        Race("maiden_w2",   "신마전A",       RaceGrade.MAIDEN, SurfaceType.TURF,  1600, 10),
        Race("maiden_w3",   "신마전B",       RaceGrade.MAIDEN, SurfaceType.TURF,  1600, 10),
        Race("open_w4",     "오픈전A",       RaceGrade.OPEN,   SurfaceType.TURF,  1800, 12),
        Race("open_w5",     "오픈전B",       RaceGrade.OPEN,   SurfaceType.DIRT,  1800, 12),
        Race("open_w6",     "오픈전C",       RaceGrade.OPEN,   SurfaceType.TURF,  2000, 12),
        Race("classic1_w8", "봄 클래식 1관", RaceGrade.G1,     SurfaceType.TURF,  2000, 18,
             age_min=3, age_max=3, is_classic=True),
        Race("g3_w9",       "봄 G3",         RaceGrade.G3,     SurfaceType.TURF,  2200, 14),
        Race("open_w10",    "오픈전D",       RaceGrade.OPEN,   SurfaceType.TURF,  1600, 12),
        Race("classic2_w12","더비",           RaceGrade.G1,     SurfaceType.TURF,  2400, 18,
             age_min=3, age_max=3, is_classic=True),
        Race("g3_w13",      "여름 G3",       RaceGrade.G3,     SurfaceType.DIRT,  1800, 14),
        Race("open_w14",    "오픈전E",       RaceGrade.OPEN,   SurfaceType.TURF,  2000, 12),
        Race("g2_w15",      "시니어 G2",     RaceGrade.G2,     SurfaceType.TURF,  2200, 16,
             age_min=4),
        Race("open_w16",    "오픈전F",       RaceGrade.OPEN,   SurfaceType.DIRT,  1800, 14),
        Race("g1_w18",      "시니어 G1",     RaceGrade.G1,     SurfaceType.TURF,  2500, 16,
             age_min=4),
        Race("open_w19",    "오픈전G",       RaceGrade.OPEN,   SurfaceType.TURF,  2200, 12),
        Race("classic3_w22","가을 클래식",   RaceGrade.G1,     SurfaceType.TURF,  3000, 18,
             age_min=3, age_max=3, is_classic=True),
        Race("g3_w23",      "가을 G3",       RaceGrade.G3,     SurfaceType.TURF,  2000, 14),
        Race("open_w24",    "연말 오픈전",   RaceGrade.OPEN,   SurfaceType.TURF,  1800, 12),
        Race("open_w25",    "연말 더트전",   RaceGrade.OPEN,   SurfaceType.DIRT,  2000, 12),
    ]

    def __init__(self, n_stables: int = 8, n_seasons: int = 3):
        self.n_stables = n_stables
        self.n_seasons = n_seasons
        self.simulator = RaceSimulator()

    def run(self) -> dict:
        """전체 시뮬 실행. 완료 후 DB 통계 반환"""
        init_db()
        total_races = 0

        for stable_idx in range(self.n_stables):
            horses  = [random_horse() for _ in range(random.randint(1, 2))]
            jockeys = [random_jockey() for _ in range(3)]

            for season in range(1, self.n_seasons + 1):
                for week in range(1, 27):
                    for horse in horses:
                        # ── 훈련 결정 (휴리스틱) ──
                        training = self._choose_training(horse)
                        self._apply_and_log(horse, training, week, season,
                                            trainer_skill=round(random.uniform(0.5, 0.85), 2))

                        # ── 레이스 출전 결정 ──
                        race = self._choose_race(horse, week)
                        if race:
                            jockey = random.choice(jockeys)
                            result = self._run_and_log(
                                horse, jockey, race, week, season,
                                is_player=(stable_idx == 0),
                            )
                            total_races += 1

                    # 나이 증가 (시즌 종료마다)
                if season < self.n_seasons:
                    for horse in horses:
                        horse.age += 1
                    # 6세 이상 은퇴
                    horses = [h for h in horses if h.age <= 6]
                    if not horses:
                        horses = [random_horse()]

        return db_stats()

    # ── 휴리스틱 행동 결정 ──────────────────────

    def _choose_training(self, horse: Horse) -> TrainingType:
        if horse.fatigue > 65:
            return TrainingType.REST
        if horse.race_count % 3 == 0 and horse.race_count > 0:
            return TrainingType.INTERVAL
        return random.choice([
            TrainingType.GALLOP, TrainingType.GALLOP,
            TrainingType.TRACK_WORK, TrainingType.INTERVAL,
            TrainingType.GATE,
        ])

    def _apply_and_log(
        self, horse: Horse, training: TrainingType,
        week: int, season: int, trainer_skill: float,
    ) -> None:
        spd_before  = horse.speed
        stam_before = horse.stamina

        if training == TrainingType.REST:
            horse.rest()
            log = dict(
                horse_id=horse.name, horse_name=horse.name,
                season=season, week=week,
                training_type="rest", trainer_skill=trainer_skill,
                speed_before=spd_before, stamina_before=stam_before,
                speed_delta=0.0, stamina_delta=0.0,
                fatigue_added=0.0,
                fatigue_after=round(horse.fatigue, 2),
                fitness_after=round(horse.fitness, 2),
                incident_occurred=0,
            )
        else:
            gains = {
                TrainingType.GALLOP:     (3.0, 1.0, 18),
                TrainingType.INTERVAL:   (1.0, 3.5, 15),
                TrainingType.GATE:       (0.5, 0.5, 10),
                TrainingType.TRACK_WORK: (2.0, 2.0, 22),
            }.get(training, (1.5, 1.5, 15))

            rec = TrainingRecord(
                week=week, training_type=training,
                trainer_skill=trainer_skill,
                speed_delta=gains[0]*trainer_skill,
                stamina_delta=gains[1]*trainer_skill,
                acceleration_delta=gains[0]*0.5*trainer_skill,
                fatigue_added=float(gains[2]),
            )
            result = horse.apply_training(rec)
            log = dict(
                horse_id=horse.name, horse_name=horse.name,
                season=season, week=week,
                training_type=training.value, trainer_skill=trainer_skill,
                speed_before=spd_before, stamina_before=stam_before,
                speed_delta=result["speed_gained"],
                stamina_delta=result["stamina_gained"],
                fatigue_added=float(gains[2]),
                fatigue_after=result["fatigue_now"],
                fitness_after=result["fitness_now"],
                incident_occurred=0,
            )
        save_training_log(log)

    def _choose_race(
        self, horse: Horse, week: int
    ) -> Race | None:
        if horse.fatigue > 55:
            return None
        candidates = [
            r for r in self.RACE_SCHEDULE
            if r.race_id.endswith(f"_w{week}")
            and r.age_min <= horse.age
            and (r.age_max is None or horse.age <= r.age_max)
        ]
        return candidates[0] if candidates else None

    def _run_and_log(
        self, horse: Horse, jockey: Jockey,
        race: Race, week: int, season: int,
        is_player: bool = False,
    ) -> dict:
        affinity = horse.jockey_affinity.get(jockey.staff_id, 0.5)
        entry = RaceEntry(
            horse_id=horse.name, horse_name=horse.name,
            temperament=horse.temperament.value,
            base_speed=horse.race_day_speed(race.surface, jockey.staff_id),
            base_stamina=horse.race_day_stamina(race.distance_m),
            acceleration=horse.acceleration,
            guts=horse._guts,
            fitness=horse.fitness,
            fatigue=horse.fatigue,
            mental_state=horse.mental_state,
            bone_density=horse.conformation.bone_density,
            special_skills=horse.special_skills,
            jockey_id=jockey.staff_id,
            jockey_type=jockey.jockey_type.value,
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
        rivals  = self.simulator.generate_rivals(race)
        results = self.simulator.simulate(race, [entry] + rivals)
        my_r    = next(r for r in results if r.entry.horse_id == horse.name)

        # 근성 드러남 처리
        if my_r.guts_revealed:
            horse.reveal_guts("pusher_whip" if jockey.jockey_type == JockeyType.PUSHER
                              else "runaway_comeback")

        # 레이스 후 처리
        prize = {1: 1.0, 2: 0.4, 3: 0.25, 4: 0.15, 5: 0.1}
        prize_base = {"g1": 1000, "g2": 400, "g3": 150,
                      "open": 50, "maiden": 20}
        prize_won = int(
            prize_base.get(race.grade.value, 30) *
            prize.get(my_r.finish_pos, 0.0)
        )
        horse.after_race(my_r.finish_pos, prize_won, jockey.staff_id)

        # ── DB 저장 ──
        inc_flags = {i.incident_type.value for i in my_r.incidents}
        row = dict(
            race_id=race.race_id, race_name=race.name,
            grade=race.grade.value, surface=race.surface.value,
            distance_m=race.distance_m,
            weather=random.choice(["sunny","sunny","cloudy","rainy"]),
            track_condition=random.choice(["good","good","good","yielding","soft"]),
            field_size=race.field_size, season=season, week=week,
            # 말 스냅샷
            horse_id=horse.name, horse_name=horse.name,
            temperament=horse.temperament.value,
            speed_at_race=round(entry.base_speed, 2),
            stamina_at_race=round(entry.base_stamina, 2),
            acceleration=round(entry.acceleration, 2),
            fitness=round(entry.fitness, 2),
            fatigue=round(entry.fatigue, 2),
            mental_state=round(entry.mental_state, 2),
            guts=round(entry.guts, 3),
            speed_ceiling_ratio=round(
                horse.speed / horse.speed_ceiling(), 3),
            # 기수
            jockey_id=jockey.staff_id,
            jockey_type=jockey.jockey_type.value,
            jockey_gate_skill=round(jockey.gate_skill, 3),
            jockey_control=round(jockey.control_skill, 3),
            jockey_pace_reading=round(jockey.pace_reading, 3),
            jockey_drive_power=round(jockey.drive_power, 3),
            jockey_whip_timing=round(jockey.whip_timing, 3),
            jockey_affinity=round(affinity, 3),
            preferred_pace=jockey.preferred_pace,
            # 구간 스코어
            score_gate=my_r.phase_scores.get("gate", 0),
            score_early=my_r.phase_scores.get("early", 0),
            score_mid_front=my_r.phase_scores.get("mid_front", 0),
            score_mid_back=my_r.phase_scores.get("mid_back", 0),
            score_pre_final=my_r.phase_scores.get("pre_final", 0),
            score_final=my_r.phase_scores.get("final", 0),
            total_score=round(my_r.final_score, 3),
            # 이벤트 플래그
            runaway_occurred=int("runaway" in inc_flags),
            guts_fired=int("guts_burst" in inc_flags),
            crowd_trapped=int("crowd_trapped" in inc_flags),
            pusher_backfire=int("pusher_backfire" in inc_flags),
            stumble_occurred=int("stumble" in inc_flags),
            # 결과
            finish_pos=my_r.finish_pos,
            field_size_actual=race.field_size,
            prize=prize_won,
            is_player_horse=int(is_player),
        )
        save_race_result(row, is_player_horse=is_player)
        return row
