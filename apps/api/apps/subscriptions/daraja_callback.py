import json

from django.core.exceptions import RequestDataTooBig
from django.http import Http404, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .daraja import sandbox_enabled
from .models import DarajaSandboxPayment


@csrf_exempt
@require_POST
def daraja_sandbox_callback(request, payment_id):
    if not sandbox_enabled():
        raise Http404
    try:
        payload = json.loads(request.read(16385))
        callback = payload["Body"]["stkCallback"]
        checkout, merchant = callback["CheckoutRequestID"], callback["MerchantRequestID"]
    except (KeyError, ValueError, TypeError, RequestDataTooBig):
        return JsonResponse({"error": "Invalid callback"}, status=400)
    if not isinstance(checkout, str) or not isinstance(merchant, str):
        return JsonResponse({"error": "Invalid callback"}, status=400)
    DarajaSandboxPayment.objects.filter(
        pk=payment_id, checkout_id=checkout, merchant_request_id=merchant,
        status=DarajaSandboxPayment.Status.PENDING,
    ).update(next_check_at=timezone.now())
    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
