from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date as date_type
from datetime import timedelta

import requests
from django.conf import settings

from .models import DailyWeather


class WeatherProviderError(Exception):
    pass


@dataclass
class WeatherFeatures:
    temperature_avg: float | None
    precipitation_mm: float | None
    cloud_cover_percent: float | None
    humidity_percent: float | None
    raw_payload: dict


class WeatherProvider(ABC):
    name: str

    @abstractmethod
    def fetch_range(
        self, start_date: date_type, end_date: date_type, region: str
    ) -> dict[date_type, WeatherFeatures]:
        raise NotImplementedError


class OpenMeteoProvider(WeatherProvider):
    """https://open-meteo.com/en/docs 기준. API 키/카드 등록 불필요.

    날짜 범위를 한 번의 요청으로 가져올 수 있어(daily 배열 응답), N일치를 매번 개별 호출하지 않는다.
    """

    name = "open-meteo"
    BASE_URL = "https://api.open-meteo.com/v1/forecast"
    DAILY_VARIABLES = (
        "temperature_2m_mean",
        "precipitation_sum",
        "cloud_cover_mean",
        "relative_humidity_2m_mean",
    )

    def __init__(self, lat=None, lon=None, timezone_name="Asia/Seoul", timeout=10):
        self.lat = lat or settings.WEATHER_DEFAULT_LAT
        self.lon = lon or settings.WEATHER_DEFAULT_LON
        self.timezone_name = timezone_name
        self.timeout = timeout

    def fetch_range(self, start_date, end_date, region=None) -> dict[date_type, WeatherFeatures]:
        params = {
            "latitude": self.lat,
            "longitude": self.lon,
            "daily": ",".join(self.DAILY_VARIABLES),
            "timezone": self.timezone_name,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }

        try:
            response = requests.get(self.BASE_URL, params=params, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise WeatherProviderError(f"Open-Meteo API 호출에 실패했습니다: {exc}") from exc

        payload = response.json()

        try:
            daily = payload["daily"]
            dates = daily["time"]

            results = {}
            for index, date_str in enumerate(dates):
                target_date = date_type.fromisoformat(date_str)
                day_payload = {
                    key: values[index] for key, values in daily.items() if key != "time"
                }
                results[target_date] = WeatherFeatures(
                    temperature_avg=day_payload.get("temperature_2m_mean"),
                    precipitation_mm=day_payload.get("precipitation_sum"),
                    cloud_cover_percent=day_payload.get("cloud_cover_mean"),
                    humidity_percent=day_payload.get("relative_humidity_2m_mean"),
                    raw_payload=day_payload,
                )
            return results
        except (KeyError, TypeError, IndexError, ValueError) as exc:
            raise WeatherProviderError(f"Open-Meteo 응답 형식을 해석할 수 없습니다: {exc}") from exc


def get_weather_provider() -> WeatherProvider:
    return OpenMeteoProvider()


def _to_daily_weather_fields(features: WeatherFeatures, provider: WeatherProvider) -> dict:
    return {
        "temperature_avg": features.temperature_avg,
        "precipitation_mm": features.precipitation_mm,
        "cloud_cover_percent": features.cloud_cover_percent,
        "humidity_percent": features.humidity_percent,
        "raw_payload": features.raw_payload,
        "source": provider.name,
    }


def get_or_fetch_daily_weather(
    target_date: date_type, region: str | None = None, provider: WeatherProvider | None = None
) -> DailyWeather:
    region = region or settings.WEATHER_DEFAULT_REGION

    cached = DailyWeather.objects.filter(date=target_date, region=region).first()
    if cached:
        return cached

    provider = provider or get_weather_provider()
    features_by_date = provider.fetch_range(target_date, target_date, region)
    features = features_by_date.get(target_date)
    if features is None:
        raise WeatherProviderError(f"{target_date} 날씨 데이터를 가져오지 못했습니다.")

    return DailyWeather.objects.create(
        date=target_date, region=region, **_to_daily_weather_fields(features, provider)
    )


def get_or_fetch_weather_range(
    start_date: date_type,
    end_date: date_type,
    region: str | None = None,
    provider: WeatherProvider | None = None,
) -> list[DailyWeather]:
    region = region or settings.WEATHER_DEFAULT_REGION

    all_dates = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]

    cached_by_date = {
        w.date: w
        for w in DailyWeather.objects.filter(date__range=(start_date, end_date), region=region)
    }

    missing_dates = [d for d in all_dates if d not in cached_by_date]
    if missing_dates:
        provider = provider or get_weather_provider()
        # 누락된 날짜를 개별 호출하지 않고, 그 구간 전체를 단 한 번의 요청으로 가져온다
        features_by_date = provider.fetch_range(min(missing_dates), max(missing_dates), region)
        for missing_date in missing_dates:
            features = features_by_date.get(missing_date)
            if features is None:
                raise WeatherProviderError(f"{missing_date} 날씨 데이터를 가져오지 못했습니다.")
            cached_by_date[missing_date] = DailyWeather.objects.create(
                date=missing_date, region=region, **_to_daily_weather_fields(features, provider)
            )

    return [cached_by_date[d] for d in all_dates]


def force_refresh_weather_range(
    start_date: date_type,
    end_date: date_type,
    region: str | None = None,
    provider: WeatherProvider | None = None,
) -> list[DailyWeather]:
    region = region or settings.WEATHER_DEFAULT_REGION
    provider = provider or get_weather_provider()

    all_dates = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]
    features_by_date = provider.fetch_range(start_date, end_date, region)

    results = []
    for target_date in all_dates:
        features = features_by_date.get(target_date)
        if features is None:
            raise WeatherProviderError(f"{target_date} 날씨 데이터를 가져오지 못했습니다.")
        weather, _ = DailyWeather.objects.update_or_create(
            date=target_date,
            region=region,
            defaults=_to_daily_weather_fields(features, provider),
        )
        results.append(weather)

    return results
