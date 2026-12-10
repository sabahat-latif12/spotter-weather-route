from django.urls import path

from planner.views import PlacesView, PlanView

urlpatterns = [
    path("api/plan/", PlanView.as_view()),
    path("api/places/", PlacesView.as_view()),
]
