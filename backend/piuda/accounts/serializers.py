from decimal import Decimal

from django.contrib.auth import password_validation
from rest_framework import serializers

from .models import User


def validate_sleep_hours_baseline(value):
    if value is None:
        return value
    if value < Decimal("0") or value > Decimal("24"):
        raise serializers.ValidationError("sleep_hours_baseline은 0~24 사이여야 합니다.")
    if (value * 2) % 1 != 0:
        raise serializers.ValidationError("sleep_hours_baseline은 0.5 단위여야 합니다.")
    return value


class SignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["email", "password", "nickname"]

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)


class SelfDiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "weight_schedule",
            "weight_stranger",
            "weight_weather",
            "sleep_hours_baseline",
        ]
        extra_kwargs = {
            "weight_schedule": {"required": True},
            "weight_stranger": {"required": True},
            "weight_weather": {"required": True},
            "sleep_hours_baseline": {"required": True},
        }

    def validate_sleep_hours_baseline(self, value):
        return validate_sleep_hours_baseline(value)

    def save(self, **kwargs):
        self.instance.self_diagnosis_completed = True
        return super().save(**kwargs)


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "email",
            "nickname",
            "weight_schedule",
            "weight_stranger",
            "weight_weather",
            "sleep_hours_baseline",
        ]
        read_only_fields = ["email"]

    def validate_sleep_hours_baseline(self, value):
        return validate_sleep_hours_baseline(value)
