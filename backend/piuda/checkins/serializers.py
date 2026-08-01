from rest_framework import serializers

from .models import CheckIn


class CheckinSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckIn
        fields = ["id", "date", "mood_level", "mood_score", "created_at", "updated_at"]
        read_only_fields = fields


class CheckinWriteSerializer(serializers.Serializer):
    mood_level = serializers.IntegerField(min_value=1, max_value=5)
    energy_level = serializers.IntegerField(min_value=1, max_value=5)
    sleep_hours = serializers.DecimalField(max_digits=3, decimal_places=1, min_value=0, max_value=24)


class DateRangeQuerySerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError("start_date는 end_date보다 늦을 수 없습니다.")
        return attrs
