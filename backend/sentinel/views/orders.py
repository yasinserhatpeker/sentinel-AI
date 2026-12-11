"""Demo order endpoint that queues a report task."""

from django.core.cache import cache
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Order
from ..serializers.orders import OrderCreateSerializer, OrderSerializer
from ..tasks import generate_order_report
from ..common.instrumentation import record_report_task_enqueued
from .common import IsSuperUser


class OrderCreateView(APIView):
    permission_classes = [IsSuperUser]

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(status=Order.Status.REPORT_QUEUED)
        cache.set(f"demo-order:{order.id}", order.reference, timeout=300)
        task = generate_order_report.delay(str(order.id))
        record_report_task_enqueued()
        return Response(
            {"order": OrderSerializer(order).data, "report_task_id": task.id},
            status=status.HTTP_201_CREATED,
        )
