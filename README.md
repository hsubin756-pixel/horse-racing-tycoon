# 🏇 競馬タイクーン (Horse Tycoon)

> **Pythonポートフォリオ作品 — バックエンド・機械学習エンジニア志望**

ターン制競馬シミュレーションゲーム。馬主としてサラブレッドを育て、JRA実際レースカレンダーに基づくレースに出走し、クラシック三冠・繁殖・後継馬育成まで一貫して体験できる。

---

## 📋 プロジェクト概要

| 項目 | 内容 |
|------|------|
| 言語 | Python 3.11+ |
| アーキテクチャ | OOP / ドメイン駆動設計 |
| データベース | SQLite (sqlite3) |
| ML | scikit-learn (ハイブリッド予測モデル) |
| API | Anthropic Claude API (実況解説) |
| インターフェース | ターミナル (rich-text) |
| 開発期間 | 3ヶ月 |

---

## 🏗️ システムアーキテクチャ

```
horse_tycoon/
├── play.py                  # ゲームメインループ・UI制御
├── models/
│   ├── horse.py             # 馬ドメインモデル (成長・体調・血統)
│   ├── race.py              # レースシミュレーター (6区間物理モデル)
│   ├── race_narrative.py    # レース実況ナラティブ生成
│   ├── ai_commentary.py     # 7段階実況解説エンジン
│   ├── turn_manager.py      # ターン管理・出走資格判定
│   ├── classic_calendar.py  # JRAベース45レース年間カレンダー
│   ├── life_stage.py        # 馬の年齢別成長システム
│   ├── breeding.py          # 繁殖システム (Wright近親交配係数)
│   ├── auction.py           # 競走馬セリシステム
│   ├── ml_predictor.py      # 勝率予測モデル (ハイブリッドML)
│   ├── virtual_world.py     # FMスタイル騎手・調教師スタット
│   ├── popularity.py        # 人気・名声システム
│   ├── rivals.py            # ライバル馬主システム
│   ├── staff.py             # 騎手・調教師・厩務員
│   ├── owner.py             # 馬主 (プレイヤー)
│   ├── events.py            # ランダムイベントエンジン
│   └── database.py          # SQLite永続化
```

---

## 🔬 実装した主要アルゴリズム

### 1. 6区間レースシミュレーター (`race.py`)

レースを6つの区間に分割し、各馬の物理パラメータを用いてフレームごとにスコアを計算する。

```python
# 各区間スコア計算 (簡略版)
def _calc_segment_score(self, entry, segment, pace_factor):
    base    = entry.base_speed * pace_factor
    stamina = entry.base_stamina * self._stamina_decay(segment)
    jockey  = entry.jockey_control * self._jockey_influence(segment)
    guts    = entry.guts * self._guts_trigger(entry, segment)
    return base + stamina + jockey + guts + random.gauss(0, 1.5)
```

**設計のポイント:**
- 各馬を独立した状態機械として扱い、区間ごとに状態を更新
- 根性発動確率を確率的に処理 (guts threshold判定)
- 騎手の脚質 (逃げ/先行/差し/追込) が各区間の重み付けに影響

### 2. Wright近親交配係数 (`breeding.py`)

繁殖時に3代血統表をDAG(有向非巡回グラフ)として表現し、共通祖先を持つパスからWrightの係数Fを算出する。

```python
def calc_inbreeding_coefficient(sire_pedigree, dam_pedigree):
    """
    F = Σ [(0.5)^(n1+n2+1) × (1 + F_A)]
    n1: 父系から共通祖先までの世代数
    n2: 母系から共通祖先までの世代数
    F_A: 共通祖先自身の近親交配係数
    """
    common = find_common_ancestors(sire_pedigree, dam_pedigree)
    F = sum(
        (0.5 ** (n1 + n2 + 1)) * (1 + ancestor.F)
        for ancestor, n1, n2 in common
    )
    return round(F, 4)
```

F >= 0.125 で警告表示、遺伝スキル・体質に影響。

### 3. ハイブリッド機械学習予測モデル (`ml_predictor.py`)

**規則ベース (常時動作)** + **scikit-learn (学習完了後に補正)** のアンサンブル。

```python
def predict(self, entry: dict) -> dict:
    # 規則ベース (フィールドサイズ・能力値・等級から確率算出)
    rule_win, rule_top3 = self._rule_based_predict(entry)

    # ML補正 (学習データあり時)
    ml_win = self._ml_predict(entry) if self.is_trained else None

    # アンサンブル (規則70% + ML30%)
    win_p = rule_win * 0.7 + (ml_win or rule_win) * 0.3
    return {"win_probability": win_p, "advice": self._advice(win_p)}
```

データ不足でもゼロ予測にならない設計。学習が進むにつれ精度が向上する。

### 4. 7段階実況解説エンジン (`ai_commentary.py`)

実際のJRAレース実況スクリプトを分析し、以下のパターンを実装:

| 脚質 | 解説の感情曲線 |
|------|---------------|
| 追込 | 「後方から待ちます」→「動いた！」→「来た！来た！{馬名}が来た！！！」 |
| 差し | 「中団でリズムを刻む」→「3コーナーで進出」→「差し切りました！！！」 |
| 先行 | 「先団に構える」→「粘っています！」→「先頭を守り切った！！！」 |
| 逃げ | 「単独先頭！」→「バテています！バテています！」→「逃げ切り！！！」 |

レースタイプ別 (スプリント/クラシック/ダート/GI/デビュー戦) にも分岐。
全出走馬をフィールドスナップショットとして保持し、実況内で全頭を言及。

### 5. 馬の年齢別ライフシステム (`life_stage.py`)

```
2歳: 訓練効率120%, 怪我リスク3%  → デビューイベント
3歳: 訓練効率110%, クラシックシーズン → 三冠挑戦ドラマ
4歳: 訓練効率100% → 毎シーズン種牡馬選択肢
5歳: 訓練効率85%, 怪我リスク12% → 「老馬の奇跡」イベント
6歳: 訓練効率70%, 怪我リスク16% → 「限界」イベント
7歳: 訓練効率55%, 怪我リスク22% → 「伝説の老馬」
```

怪我は3段階 (軽傷/重傷/骨折) で、骨折は強制引退。
種牡馬価値 = G1勝利数 × 300 + 三冠ボーナス1500万円 + 賞金換算。

---

## 📊 データベース設計 (`database.py`)

```sql
CREATE TABLE race_results (
    id          INTEGER PRIMARY KEY,
    season      INTEGER,
    week        INTEGER,
    race_name   TEXT,
    grade       TEXT,
    finish_pos  INTEGER,
    field_size  INTEGER,
    prize       INTEGER,
    time_str    TEXT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE training_log (
    id              INTEGER PRIMARY KEY,
    week            INTEGER,
    training_type   TEXT,
    speed_before    REAL,
    speed_after     REAL,
    fatigue_before  REAL,
    fatigue_after   REAL
);
```

---

## 🎮 ゲームフロー

```
ゲーム開始
  └─ 馬・馬主・調教師・厩務員・騎手 セットアップ
       └─ 週次ループ (1シーズン=26ターン)
            ├─ 年齢別イベント発生
            ├─ ライバルニュース表示
            ├─ 行動選択 (訓練 / レース出走 / 休養)
            │    └─ レース出走時
            │         ├─ パドック点検 (出走/パス判断)
            │         ├─ 出馬表 + AI勝率予測
            │         ├─ 7段階リアルタイム実況
            │         └─ 新聞ヘッドライン
            └─ シーズン終了
                 ├─ 4歳以上: 種牡馬引退 or 現役継続
                 ├─ セリ参加 (次走馬物色)
                 └─ 繁殖申請 (G1制覇後解放)
```

---

## 🚀 セットアップ

```bash
pip install scikit-learn pandas anthropic
cd horse_tycoon
python play.py
```

**動作環境:** Python 3.11+ / Windows・macOS・Linux

---

## 📈 技術的な工夫

### ドメイン駆動設計
`Horse`, `Jockey`, `Race`, `Owner` などを独立したドメインモデルとして設計。
ビジネスロジックはモデル内に閉じ込め、UIレイヤー (`play.py`) と分離。

### FMスタイルスタット連動
Football Manager風の 1〜20スタット (ペース読み・ゲートスキル・大舞台適性) を実レース速度に変換。
GI限定ボーナス (`big_race_skill`) はGIレースのみ適用される設計。

### 実況解説の多様性
実際のJRAレース実況を参考に、脚質別・レースタイプ別・競馬場別に
パターンを実装。全出走馬のフィールドスナップショットを保持し実況内で全頭を言及する。

---

## 👤 作者

競馬とプログラミングが好きなバックエンド志望エンジニア。
日本でのバックエンド / 機械学習エンジニアポジションを目指して開発中。

**技術スタック:** Python / FastAPI / scikit-learn / SQLite / Claude API
