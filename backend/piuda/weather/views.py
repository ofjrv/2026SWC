from rest_framework import permissions, status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    DailyWeatherQuerySerializer,
    DailyWeatherSerializer,
    WeatherSyncSerializer,
)
from .services import (
    WeatherProviderError,
    force_refresh_weather_range,
    get_or_fetch_daily_weather,
    get_or_fetch_weather_range,
)


class WeatherServiceUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "외부 날씨 API 호출에 실패했습니다."
    default_code = "weather_service_unavailable"


class DailyWeatherView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, *args, **kwargs):
        query = DailyWeatherQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        try:
            if params.get("date"):
                weather = get_or_fetch_daily_weather(params["date"])
                data = DailyWeatherSerializer(weather).data
            else:
                weathers = get_or_fetch_weather_range(
                    params["start_date"], params["end_date"]
                )
                data = DailyWeatherSerializer(weathers, many=True).data
        except WeatherProviderError as exc:
            raise WeatherServiceUnavailable(str(exc))

        return Response(data)


class WeatherSyncView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, *args, **kwargs):
        serializer = WeatherSyncSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            weathers = force_refresh_weather_range(
                serializer.validated_data["start_date"],
                serializer.validated_data["end_date"],
            )
        except WeatherProviderError as exc:
            raise WeatherServiceUnavailable(str(exc))

        return Response(DailyWeatherSerializer(weathers, many=True).data)
