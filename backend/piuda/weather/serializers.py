from rest_framework import serializers

from .models import DailyWeather


class DailyWeatherSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyWeather
        fields = [
            "date",
            "region",
            "temperature_avg",
            "precipitation_mm",
            "cloud_cover_percent",
            "humidity_percent",
            "source",
            "fetched_at",
        ]


class DailyWeatherQuerySerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)

    def validate(self, attrs):
        target_date = attrs.get("date")
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")

        if target_date and (start_date or end_date):
            raise serializers.ValidationError(
                "date와 start_date/end_date는 함께 사용할 수 없습니다."
            )
        if not target_date and not (start_date and end_date):
            raise serializers.ValidationError(
                "date 하나 또는 start_date/end_date 조합이 필요합니다."
            )
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError("start_date는 end_date보다 늦을 수 없습니다.")

        return attrs


class WeatherSyncSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError("start_date는 end_date보다 늦을 수 없습니다.")
        return attrs
