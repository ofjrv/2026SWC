import django.dispatch

# ml_models 앱이 구독하는 연결점: 새 체크인이 "생성"될 때만 발생(수정 시엔 발생 안 함)
checkin_created = django.dispatch.Signal()
