from rest_framework import serializers

from .models import DailyPrediction


class MonthlyQuerySerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    month = serializers.IntegerField(min_value=1, max_value=12)


class DailyQuerySerializer(serializers.Serializer):
    date = serializers.DateField()


class MonthlyPredictionEntrySerializer(serializers.Serializer):
    date = serializers.DateField()
    mood_level = serializers.CharField()
    source = serializers.ChoiceField(choices=["checkin", "prediction"])
    final_score = serializers.DecimalField(
        max_digits=5, decimal_places=2, allow_null=True, required=False
    )


class DailyPredictionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyPrediction
        fields = [
            "date",
            "cold_score",
            "warm_score",
            "blend_weight",
            "voice_offset",
            "final_score",
            "contributions",
            "explanation",
            "calculated_at",
        ]
        read_only_fields = fields
