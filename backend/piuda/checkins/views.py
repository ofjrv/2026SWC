from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CheckIn
from .serializers import CheckinSerializer, CheckinWriteSerializer, DateRangeQuerySerializer
from .services import CheckinAlreadyExistsError, create_checkin, update_checkin


class CheckinListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = DateRangeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        checkins = CheckIn.objects.filter(
            user=request.user, date__range=(params["start_date"], params["end_date"])
        )
        return Response(CheckinSerializer(checkins, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = CheckinWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            checkin = create_checkin(
                user=request.user,
                date=timezone.localdate(),
                mood_level=serializer.validated_data["mood_level"],
                energy_level=serializer.validated_data["energy_level"],
                sleep_hours=serializer.validated_data["sleep_hours"],
            )
        except CheckinAlreadyExistsError as exc:
            raise ValidationError(str(exc))

        return Response(CheckinSerializer(checkin).data, status=status.HTTP_201_CREATED)


class CheckinDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _get_checkin(self, request, date_str):
        target_date = parse_date(date_str)
        if target_date is None:
            raise ValidationError("date는 YYYY-MM-DD 형식이어야 합니다.")
        return get_object_or_404(CheckIn, user=request.user, date=target_date)

    def get(self, request, date, *args, **kwargs):
        checkin = self._get_checkin(request, date)
        return Response(CheckinSerializer(checkin).data)

    def patch(self, request, date, *args, **kwargs):
        checkin = self._get_checkin(request, date)
        serializer = CheckinWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated = update_checkin(
            checkin,
            mood_level=serializer.validated_data["mood_level"],
            energy_level=serializer.validated_data["energy_level"],
            sleep_hours=serializer.validated_data["sleep_hours"],
        )
        return Response(CheckinSerializer(updated).data)