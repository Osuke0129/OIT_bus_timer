import datetime
import math
import os
from typing import Optional, Tuple

import jpholiday
import requests
from flask import Flask, jsonify, render_template

from main import (
    BOARD_STOP_NAME,
    LABEL_KUZUHA,
    LABEL_NAGAO,
    TIMETABLE_HOLIDAY_KUZUHA,
    TIMETABLE_HOLIDAY_NAGAO,
    TIMETABLE_WEEKDAY_KUZUHA,
    TIMETABLE_WEEKDAY_NAGAO,
)

app = Flask(__name__)

# ODPT API設定
ODPT_API_BASE = "https://api.odpt.org/api/v4"
ODPT_API_KEY = os.environ.get("ODPT_API_KEY", "")

# 京阪バスのバス停ID（実際のIDに置き換えてください）
# 例: 長尾駅行きのバス停IDと樟葉駅行きのバス停ID
# 発車標の設置バス停（北山中央）をデフォルトにしています（実際のIDに置き換え推奨）
BUS_STOP_NAGAO = os.environ.get("BUS_STOP_NAGAO", "odpt.BusstopPole:KeihanBus.北山中央")
BUS_STOP_KUZUHA = os.environ.get("BUS_STOP_KUZUHA", "odpt.BusstopPole:KeihanBus.北山中央")

# 京阪バスの路線ID（実際のIDに置き換えてください）
BUS_ROUTE_NAGAO = os.environ.get("BUS_ROUTE_NAGAO", "odpt.BusroutePattern:KeihanBus.長尾駅行")
BUS_ROUTE_KUZUHA = os.environ.get("BUS_ROUTE_KUZUHA", "odpt.BusroutePattern:KeihanBus.樟葉駅行")

# auto: ODPT_API_KEYがあればODPT→なければ時刻表
# timetable: 常にmain.pyの時刻表
# odpt: 常にODPT（取得失敗時は時刻表へフォールバック）
BUS_BOARD_MODE = os.environ.get("BUS_BOARD_MODE", "auto")


def get_day_type(today: Optional[datetime.date] = None) -> str:
    """
    今日が「平日」か「土休日（土日祝）」かを判定する。
    - 返り値: "weekday" or "holiday"
    """
    d = today or datetime.date.today()
    if d.weekday() >= 5:  # 土日
        return "holiday"
    if jpholiday.is_holiday(d):  # 祝日
        return "holiday"
    return "weekday"


def select_timetable(direction: str, day_type: str) -> list[str]:
    """
    direction: "nagao" / "kuzuha"
    day_type: "weekday" / "holiday"
    """
    if day_type == "holiday":
        return TIMETABLE_HOLIDAY_NAGAO if direction == "nagao" else TIMETABLE_HOLIDAY_KUZUHA
    return TIMETABLE_WEEKDAY_NAGAO if direction == "nagao" else TIMETABLE_WEEKDAY_KUZUHA


def _parse_hhmm(value: str) -> Optional[Tuple[int, int]]:
    """'HH:MM' を (H, M) にする。失敗したら None。"""
    if not isinstance(value, str) or len(value) < 5:
        return None
    try:
        hh, mm = value[:5].split(":")
        h = int(hh)
        m = int(mm)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h, m
        return None
    except Exception:
        return None


def _minutes_until(next_hhmm: str, now: datetime.datetime) -> Optional[int]:
    """次の便が next_hhmm のとき、あと何分か（切り上げ）。計算不能なら None。"""
    hm = _parse_hhmm(next_hhmm)
    if hm is None:
        return None
    h, m = hm

    now_floor = now.replace(second=0, microsecond=0)
    next_dt = now_floor.replace(hour=h, minute=m)
    diff_sec = (next_dt - now_floor).total_seconds()
    if diff_sec < 0:
        return None
    return int(math.ceil(diff_sec / 60))


def _next_from_timetable(timetable: list[str], now: datetime.datetime) -> Tuple[str, Optional[int]]:
    """ローカル時刻表から (次の時刻 or メッセージ, 残り分) を返す。"""
    now_hhmm = now.strftime("%H:%M")
    times = sorted([t for t in timetable if _parse_hhmm(t) is not None])
    for t in times:
        if t > now_hhmm:
            return t, _minutes_until(t, now)
    return "本日の運行終了", None


# -----------------------------
# ODPT リアルタイム化の枠組み
# -----------------------------

def odpt_calendar_today() -> str:
    """今日のカレンダーID（平日/土曜/休日）。必要に応じて調整。"""
    day_type = get_day_type()
    if day_type == "holiday":
        return "odpt.Calendar:Holiday"
    return "odpt.Calendar:Weekday"


def odpt_fetch(endpoint: str, params: dict) -> list:
    """
    ODPT API呼び出しの共通枠組み。
    endpoint例: 'odpt:Bus', 'odpt:BusstopPoleTimetable'
    """
    if not ODPT_API_KEY:
        return []
    url = f"{ODPT_API_BASE}/{endpoint}"
    merged = {"acl:consumerKey": ODPT_API_KEY, **params}
    res = requests.get(url, params=merged, timeout=10)
    res.raise_for_status()
    data = res.json()
    return data if isinstance(data, list) else []


def fetch_bus_data(stop_name: str = "北山中央") -> dict:
    """
    ODPTから「北山中央」関連データを取得するための骨組み（必要に応じて拡張してください）。

    想定ユースケース:
    - stop_name から候補となる BusstopPole を検索
    - 得られた owl:sameAs（例: odpt.BusstopPole:...）を元に
      - odpt:Bus（リアルタイム）
      - odpt:BusstopPoleTimetable（時刻表）
      などを取得して発車標表示へ反映

    NOTE:
    - ODPTの検索キーは事業者やデータセットで揺れがあるため、ここは「枠組み」として
      代表的なパターンを入れてあります。実データに合わせて params を調整してください。
    """
    if not ODPT_API_KEY:
        return {"stop_name": stop_name, "busstop_poles": [], "note": "ODPT_API_KEYが未設定です"}

    result: dict = {"stop_name": stop_name, "busstop_poles": [], "note": "TODO: パラメータ調整"}
    try:
        # 代表例: dc:title でバス停名検索（完全一致/部分一致の挙動はデータ次第）
        poles = odpt_fetch("odpt:BusstopPole", {"dc:title": stop_name})

        # うまく引けない場合に備え、追加の条件（operator等）を入れる余地を残す
        # 例: {"odpt:operator": "odpt.Operator:KeihanBus"} など

        simplified = []
        for p in poles:
            simplified.append(
                {
                    "sameAs": p.get("owl:sameAs"),
                    "title": p.get("dc:title"),
                    "kana": p.get("odpt:kana"),
                    "operator": p.get("odpt:operator"),
                    "note": p.get("odpt:note"),
                }
            )
        result["busstop_poles"] = simplified
        return result
    except Exception as e:
        return {"stop_name": stop_name, "busstop_poles": [], "error": str(e)}


def get_bus_timetable(bus_stop_id: str, bus_route_id: str) -> list:
    """
    ODPT APIからバス時刻表を取得する関数
    
    Args:
        bus_stop_id: バス停ID
        bus_route_id: 路線ID
    
    Returns:
        時刻のリスト（HH:MM形式）
    """
    if not ODPT_API_KEY:
        return []
    
    try:
        data = odpt_fetch(
            "odpt:BusstopPoleTimetable",
            {
            "odpt:busstopPole": bus_stop_id,
            "odpt:busroutePattern": bus_route_id,
            "odpt:calendar": odpt_calendar_today(),
            },
        )
        
        # 時刻表から時刻を抽出
        times = []
        for timetable in data:
            timetable_obj = timetable.get("odpt:busstopPoleTimetableObject", [])
            for entry in timetable_obj:
                departure_time = entry.get("odpt:departureTime")
                if departure_time:
                    # HH:MM形式に変換
                    if ":" in departure_time:
                        times.append(departure_time[:5])  # HH:MM:SS -> HH:MM
        
        return sorted({t for t in times if _parse_hhmm(t) is not None})
    
    except Exception as e:
        print(f"ODPT APIエラー: {e}")
        return []


def get_realtime_bus(bus_stop_id: str, bus_route_id: str) -> str:
    """
    ODPT APIからリアルタイムバス情報を取得する関数
    
    Args:
        bus_stop_id: バス停ID
        bus_route_id: 路線ID
    
    Returns:
        次のバスの到着時刻（HH:MM形式）、取得できない場合は空文字列
    """
    if not ODPT_API_KEY:
        return ""
    
    try:
        data = odpt_fetch(
            "odpt:Bus",
            {
                "odpt:toBusstopPole": bus_stop_id,
                "odpt:busroutePattern": bus_route_id,
            },
        )
        
        if not data:
            return ""
        
        # 最も近いバスの到着時刻を取得
        now = datetime.datetime.now(datetime.timezone.utc)
        nearest_time = None
        min_diff = float('inf')
        
        for bus in data:
            arrival_time_str = bus.get("odpt:toBusstopPoleTime")
            if arrival_time_str:
                try:
                    # ISO 8601形式の時刻をパース
                    arrival_time = datetime.datetime.fromisoformat(
                        arrival_time_str.replace("Z", "+00:00")
                    )
                    diff = (arrival_time - now).total_seconds()
                    if diff > 0 and diff < min_diff:
                        min_diff = diff
                        nearest_time = arrival_time.astimezone().strftime("%H:%M")
                except:
                    continue
        
        return nearest_time if nearest_time else ""
    
    except Exception as e:
        print(f"リアルタイムAPIエラー: {e}")
        return ""


def get_next_bus(bus_stop_id: str, bus_route_id: str) -> str:
    """
    次のバス時刻を取得する関数（リアルタイム情報を優先、なければ時刻表から）
    
    Args:
        bus_stop_id: バス停ID
        bus_route_id: 路線ID
    
    Returns:
        次のバス時刻（HH:MM形式）またはメッセージ
    """
    # まずリアルタイム情報を試す
    realtime = get_realtime_bus(bus_stop_id, bus_route_id)
    if realtime:
        return realtime
    
    # リアルタイム情報が取得できない場合は時刻表から取得
    timetable = get_bus_timetable(bus_stop_id, bus_route_id)
    if not timetable:
        return "情報取得中..."
    
    now_hhmm = datetime.datetime.now().strftime("%H:%M")
    for bus_time in timetable:
        if bus_time > now_hhmm:
            return bus_time
    
    return "本日の運行終了"


def get_next_bus_info(
    *,
    label: str,
    timetable: list[str],
    odpt_bus_stop_id: str,
    odpt_bus_route_id: str,
    now: datetime.datetime,
) -> dict:
    """
    表示用の情報を返す。
    - remaining_min: 「あと〇分」用（切り上げ）
    - 残り10分以内の判定はフロント側でもできるように remaining_min を返す
    """
    mode = (BUS_BOARD_MODE or "auto").lower()
    use_odpt = mode in ("auto", "odpt") and bool(ODPT_API_KEY)

    # 1) ODPT（リアルタイム→ODPT時刻表）を試す
    if use_odpt:
        next_time = get_next_bus(odpt_bus_stop_id, odpt_bus_route_id)
        remain = _minutes_until(next_time, now)
        if remain is not None:
            return {"label": label, "next": next_time, "remaining_min": remain, "source": "odpt"}

        # ODPTで時刻文字列が取れなかったら、ローカル時刻表へフォールバック
        if mode == "auto":
            next_time, remain = _next_from_timetable(timetable, now)
            return {"label": label, "next": next_time, "remaining_min": remain, "source": "local_timetable"}

        # mode == 'odpt' の場合は、そのまま返す（残り分は不明）
        return {"label": label, "next": next_time, "remaining_min": None, "source": "odpt"}

    # 2) ローカル時刻表
    next_time, remain = _next_from_timetable(timetable, now)
    return {"label": label, "next": next_time, "remaining_min": remain, "source": "local_timetable"}


def get_status() -> dict:
    """現在のバス情報を取得する関数"""
    now = datetime.datetime.now()
    day_type = get_day_type(now.date())
    return {
        "current_time": now.strftime("%H:%M"),
        "board_stop_name": BOARD_STOP_NAME,
        "day_type": day_type,  # "weekday" / "holiday"
        "nagao": get_next_bus_info(
            label=LABEL_NAGAO,
            timetable=select_timetable("nagao", day_type),
            odpt_bus_stop_id=BUS_STOP_NAGAO,
            odpt_bus_route_id=BUS_ROUTE_NAGAO,
            now=now,
        ),
        "kuzuha": get_next_bus_info(
            label=LABEL_KUZUHA,
            timetable=select_timetable("kuzuha", day_type),
            odpt_bus_stop_id=BUS_STOP_KUZUHA,
            odpt_bus_route_id=BUS_ROUTE_KUZUHA,
            now=now,
        ),
    }


@app.route("/")
def index():
    """メインページ"""
    return render_template("index.html", status=get_status())


@app.route("/api/status")
def api_status():
    """APIエンドポイント（JSON形式でバス情報を返す）"""
    return jsonify(get_status())


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
