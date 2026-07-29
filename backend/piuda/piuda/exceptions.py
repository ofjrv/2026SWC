from rest_framework.views import exception_handler as drf_exception_handler


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return response

    detail = response.data
    fields = None

    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
    elif isinstance(detail, dict):
        fields = detail
        message = "요청 값을 확인해주세요."
    elif isinstance(detail, list):
        message = " ".join(str(item) for item in detail)
    else:
        message = str(detail)

    response.data = {
        "error": {
            "code": exc.__class__.__name__,
            "message": message,
            "fields": fields,
        }
    }
    return response
