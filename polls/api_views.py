from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.response import Response as DRFResponse
from rest_framework.views import APIView

from .analytics import build_survey_analytics
from .models import Survey
from .serializers import SurveySerializer


class SurveyListAPIView(generics.ListAPIView):
    """List published surveys via DRF."""

    serializer_class = SurveySerializer

    def get_queryset(self):
        return Survey.objects.filter(status='published').prefetch_related('questions__choices')


class SurveyDetailAPIView(generics.RetrieveAPIView):
    """Retrieve a single survey and its questions/choices."""

    serializer_class = SurveySerializer
    lookup_field = 'slug'

    def get_queryset(self):
        return Survey.objects.prefetch_related('questions__choices')


class SurveyAnalyticsAPIView(APIView):
    """Return real-time JSON analytics for Chart.js polling."""

    def get(self, request, slug):
        survey = get_object_or_404(Survey, slug=slug)
        data = build_survey_analytics(survey)
        return DRFResponse(data)
