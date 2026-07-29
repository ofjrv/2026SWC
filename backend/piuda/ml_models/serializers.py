from decimal import Decimal

from rest_framework import serializers

from .models import ModelState


class ModelStateSerializer(serializers.ModelSerializer):
    cold_ratio = serializers.SerializerMethodField()
    warm_ratio = serializers.SerializerMethodField()

    class Meta:
        model = ModelState
        fields = [
            "last_trained_at",
            "checkins_used_count",
            "blend_weight",
            "cold_ratio",
            "warm_ratio",
        ]
        read_only_fields = fields

    def get_cold_ratio(self, obj):
        return Decimal("1") - obj.blend_weight

    def get_warm_ratio(self, obj):
        return obj.blend_weight
