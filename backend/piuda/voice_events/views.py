from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .analysis import AudioProcessingError
from .models import VoiceEvent
from .serializers import (
    DateRangeQuerySerializer,
    VoiceEventDetailSerializer,
    VoiceEventListSerializer,
    VoiceEventUploadSerializer,
)
from .services import create_voice_event


class VoiceEventListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        query = DateRangeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        events = VoiceEvent.objects.filter(
            user=request.user, event_date__range=(params["start_date"], params["end_date"])
        )
        return Response(VoiceEventListSerializer(events, many=True).data)

    def post(self, request, *args, **kwargs):
        upload_serializer = VoiceEventUploadSerializer(data=request.data)
        upload_serializer.is_valid(raise_exception=True)

        try:
            event = create_voice_event(
                user=request.user, audio_file=upload_serializer.validated_data["audio_file"]
            )
        except AudioProcessingError as exc:
            raise ValidationError(str(exc))

        return Response(VoiceEventDetailSerializer(event).data, status=status.HTTP_201_CREATED)


class VoiceEventDetailView(generics.RetrieveAPIView):
    serializer_class = VoiceEventDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return VoiceEvent.objects.filter(user=self.request.user)
