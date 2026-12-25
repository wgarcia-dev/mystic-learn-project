from django.urls import path

from apps.education.reviews.views import ReviewCreateView, ReviewDeleteView

app_name = "reviews"

urlpatterns = [
    path("course/<slug:slug>/create/", ReviewCreateView.as_view(), name="create"),
    path("delete/<uuid:public_id>/", ReviewDeleteView.as_view(), name="delete"),
]
