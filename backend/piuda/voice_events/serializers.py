from django.utils import timezone
from rest_framework import serializers

from .analysis import calculate_impact
from .models import VoiceEvent


class VoiceEventListSerializer(serializers.ModelSerializer):
    class Meta:
        model = VoiceEvent
        fields = ["id", "event_date", "intensity", "created_at"]
        read_only_fields = fields


class VoiceEventDetailSerializer(serializers.ModelSerializer):
    remaining_offset = serializers.SerializerMethodField()

    class Meta:
        model = VoiceEvent
        fields = [
            "id",
            "event_date",
            "transcript",
            "pitch_mean",
            "speech_rate",
            "energy_mean",
            "intensity",
            "remaining_offset",
            "created_at",
        ]
        read_only_fields = fields

    def get_remaining_offset(self, obj):
        days_elapsed = (timezone.localdate() - obj.event_date).days
        return round(calculate_impact(float(obj.intensity), days_elapsed), 2)


class VoiceEventUploadSerializer(serializers.Serializer):
    audio_file = serializers.FileField()


class DateRangeQuerySerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError("start_date는 end_date보다 늦을 수 없습니다.")
        return attrs
