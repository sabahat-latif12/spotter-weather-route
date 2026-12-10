from datetime import datetime

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from . import places
from .errors import TripError
from .trip import plan_trip

INTERVALS = (10, 25, 50)
MAX_LOAD_LB = 80_000  # the US legal limit for a loaded truck


class LocalDateTimeField(serializers.Field):
    """Like DateTimeField, but leaves out the time zone if the user didn't give one.

    The departure is local time at the origin, and we don't know that time zone yet.
    """

    default_error_messages = {"invalid": "Use a date and time like 2026-12-11T08:00."}

    def to_internal_value(self, value):
        try:
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            self.fail("invalid")


class TripRequest(serializers.Serializer):
    origin = serializers.CharField(max_length=120)
    destination = serializers.CharField(max_length=120)
    departure = LocalDateTimeField()
    load_lb = serializers.IntegerField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=INTERVALS, default=25)


class PlanView(APIView):
    """POST a trip, get three routes with their weather risk, best first."""

    def post(self, request):
        form = TripRequest(data=request.data)
        if not form.is_valid():
            field, messages = next(iter(form.errors.items()))
            return Response({"error": f"{field.replace('_', ' ').capitalize()}: {messages[0]}"}, status=400)
        try:
            return Response(plan_trip(**form.validated_data))
        except TripError as exc:
            return Response({"error": str(exc)}, status=exc.status)


class PlacesView(APIView):
    """GET ?q=dal, get matching US towns."""

    def get(self, request):
        return Response(places.suggest(request.query_params.get("q", "")))
