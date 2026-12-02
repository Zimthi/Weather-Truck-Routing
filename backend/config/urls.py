from django.urls import path
from routing.views import plan_trip, health

urlpatterns = [path("api/health", health), path("api/plan", plan_trip)]
