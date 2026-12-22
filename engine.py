"""만세력 엔진: 양력 생년월일시 -> 사주팔자. 표준 라이브러리만 사용.

절기 시각은 Meeus 저정밀 태양황경식으로 계산한다(오차 약 15분 이내).
절입 시각에 가까운 출생은 warnings 로 알린다.
"""
import math
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

STEMS = "甲乙丙丁戊己庚辛壬癸"
STEMS_KO = "갑을병정무기경신임계"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
BRANCHES_KO = "자축인묘진사오미신유술해"
ELEMENTS = "목화토금수"
STEM_ELEMENT = [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
BRANCH_ELEMENT = [4, 2, 0, 0, 2, 1, 1, 2, 3, 3, 2, 4]

MIN_YEAR, MAX_YEAR = 1900, 2100
SEOUL_LONGITUDE = 126.978
TERM_WARNING_MINUTES = 20


def _delta_t_seconds(year: float) -> float:
    """지구시 - 세계시 근사값(초). 일주/절기 판정에는 충분한 정밀도."""
    u = (year - 1820) / 100
    if 2005 <= year <= 2050:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    if 1961 <= year < 2005:
        return 33 + (year - 1961) * 0.72
    if 1900 <= year < 1961:
        return -3 + (year - 1900) * 0.59
    return -20 + 32 * u * u - 0.5628 * (2150 - year)


def sun_longitude(utc: datetime) -> float:
    """태양의 겉보기 황경(도)."""
    jd = utc.timestamp() / 86400 + 2440587.5
    jde = jd + _delta_t_seconds(utc.year + (utc.month - 0.5) / 12) / 86400
    t = (jde - 2451545.0) / 36525
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = math.radians(357.52911 + 35999.05029 * t - 0.0001537 * t * t)
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
         + (0.019993 - 0.000101 * t) * math.sin(2 * m)
         + 0.000289 * math.sin(3 * m))
    omega = math.radians(125.04 - 1934.136 * t)
    return (l0 + c - 0.00569 - 0.00478 * math.sin(omega)) % 360


def _pillar(stem: int, branch: int) -> dict:
    return {
        "hanja": STEMS[stem] + BRANCHES[branch],
        "korean": STEMS_KO[stem] + BRANCHES_KO[branch],
        "stem": STEMS[stem],
        "branch": BRANCHES[branch],
        "stem_element": ELEMENTS[STEM_ELEMENT[stem]],
        "branch_element": ELEMENTS[BRANCH_ELEMENT[branch]],
    }


def _day_index(d: date) -> int:
    """60갑자 일진 번호(0=甲子). toordinal + 1721425 = 율리우스일."""
    return (d.toordinal() + 1721425 + 49) % 60


def _solar_year_month(utc: datetime) -> tuple[int, int]:
    """(입춘 기준 연도, 절기월 0=寅월)."""
    month = int(((sun_longitude(utc) - 315) % 360) // 30)
    year = utc.year
    # 1~2월인데 子/丑월(또는 그 이전)이면 전년도
    if utc.month <= 2 and month >= 10:
        year -= 1
    return year, month


def _minutes_to_term(utc: datetime) -> float:
    """가장 가까운 절입(황경 15+30k도)까지의 대략적인 분."""
    offset = (sun_longitude(utc) - 15) % 30
    return min(offset, 30 - offset) / 0.98565 * 1440


def get_chart(
    year: int,
    month: int,
    day: int,
    hour: int | None = None,
    minute: int = 0,
    timezone_name: str = "Asia/Seoul",
    longitude: float = SEOUL_LONGITUDE,
    solar_time: bool = True,
    zi_rule: str = "next_day",
) -> dict:
    """양력 생년월일시의 사주팔자. 잘못된 입력은 ValueError.

    solar_time: 경도 기준 지방평균태양시로 일주/시주를 정한다(서울 약 -32분).
    zi_rule: "next_day"=23시부터 다음날 일주, "same_day"=야자시(일주 유지).
    """
    for name, value in (("year", year), ("month", month), ("day", day), ("minute", minute)):
        if type(value) is not int:
            raise ValueError(f"{name} 는 정수여야 합니다")
    if hour is not None and type(hour) is not int:
        raise ValueError("hour 는 정수여야 합니다")
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError(f"year 는 {MIN_YEAR}~{MAX_YEAR} 범위여야 합니다")
    if zi_rule not in ("next_day", "same_day"):
        raise ValueError("zi_rule 은 next_day 또는 same_day 입니다")
    if not isinstance(longitude, (int, float)) or not -180 <= longitude <= 180:
        raise ValueError("longitude 는 -180~180 범위여야 합니다")
    try:
        tz = ZoneInfo(timezone_name)
    except Exception as exc:
        raise ValueError(f"알 수 없는 timezone: {timezone_name}") from exc

    time_known = hour is not None
    # 시각 미상이면 정오 기준
    local = datetime(year, month, day, hour if time_known else 12,
                     minute if time_known else 0, tzinfo=tz)
    utc = local.astimezone(timezone.utc)
    warnings = []

    if time_known:
        if utc.astimezone(tz).replace(tzinfo=None) != local.replace(tzinfo=None):
            warnings.append("해당 시각은 서머타임/표준시 변경으로 존재하지 않습니다. 시각을 확인하세요.")
        elif local.utcoffset() != local.replace(fold=1).utcoffset():
            warnings.append("해당 시각은 표준시 변경으로 두 번 존재합니다. 앞선 시각으로 계산했습니다.")

    if time_known and solar_time:
        clock = utc.replace(tzinfo=None) + timedelta(hours=longitude / 15)
    else:
        clock = local.replace(tzinfo=None)

    solar_year, solar_month = _solar_year_month(utc)
    year_index = (solar_year - 4) % 60
    month_stem = (year_index % 10 * 2 + 2 + solar_month) % 10
    month_branch = (solar_month + 2) % 12

    day_date = clock.date()
    late_zi = time_known and clock.hour == 23
    if late_zi and zi_rule == "next_day":
        day_date += timedelta(days=1)
    day_index = _day_index(day_date)

    hour_pillar = None
    if time_known:
        hour_branch = (clock.hour + 1) // 2 % 12
        # 야자시의 시간(時干)은 다음날 일간 기준
        base = _day_index(clock.date() + timedelta(days=1)) if late_zi else day_index
        hour_pillar = _pillar((base % 10 * 2 + hour_branch) % 10, hour_branch)
    else:
        warnings.append("출생 시각이 없어 시주를 생략했습니다.")

    window = TERM_WARNING_MINUTES if time_known else 12 * 60 + TERM_WARNING_MINUTES
    if _minutes_to_term(utc) <= window:
        warnings.append("절입 시각에 가깝습니다. 연주/월주가 달라질 수 있으니 확인하세요.")

    pillars = {
        "year": _pillar(year_index % 10, year_index % 12),
        "month": _pillar(month_stem, month_branch),
        "day": _pillar(day_index % 10, day_index % 12),
        "hour": hour_pillar,
    }
    elements = dict.fromkeys(ELEMENTS, 0)
    for p in pillars.values():
        if p:
            elements[p["stem_element"]] += 1
            elements[p["branch_element"]] += 1

    return {
        "input": {
            "year": year, "month": month, "day": day, "hour": hour,
            "minute": minute if time_known else None, "timezone": timezone_name,
            "longitude": longitude, "solar_time": solar_time, "zi_rule": zi_rule,
        },
        "calculation_time": clock.isoformat(timespec="minutes") if time_known else None,
        "pillars": pillars,
        "day_master": pillars["day"]["stem"],
        "elements": elements,
        "warnings": warnings,
    }
