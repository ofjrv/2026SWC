from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ModelState
from .serializers import ModelStateSerializer
from .services import retrain_user_model


class ModelStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        state, _created = ModelState.objects.get_or_create(user=request.user)
        return Response(ModelStateSerializer(state).data)


class ModelRetrainView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        # 야간 배치(retrain_model management command)와 반드시 동일한 함수를 호출한다.
        state = retrain_user_model(request.user)
        return Response(ModelStateSerializer(state).data)
