"""매일 밤 재학습 배치 command.

cron 등록 예시 (매일 새벽 3시 실행, Linux/macOS):
    0 3 * * * cd /path/to/piuda/backend/piuda && /path/to/piuda/backend/venv/bin/python manage.py retrain_model >> /var/log/piuda/retrain.log 2>&1

Windows 작업 스케줄러(schtasks)로 등록하는 예시:
    schtasks /create /tn "piuda-retrain" /sc daily /st 03:00 /tr "C:\\piuda\\backend\\venv\\Scripts\\python.exe C:\\piuda\\backend\\piuda\\manage.py retrain_model"
"""

from django.core.management.base import BaseCommand

from ml_models.services import run_nightly_retrain


class Command(BaseCommand):
    help = "오늘 새로 생긴 체크인이 1개라도 있는 유저의 모델 상태를 재학습(갱신)한다."

    def handle(self, *args, **options):
        updated_states = run_nightly_retrain()
        self.stdout.write(
            self.style.SUCCESS(f"{len(updated_states)}명의 유저 모델 상태를 재학습했습니다.")
        )
