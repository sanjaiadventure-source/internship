from django.urls import path

from . import api_views, views

app_name = 'polls'

urlpatterns = [
    # Public & Dashboard Views
    path('', views.SurveyListView.as_view(), name='survey_list'),
    path('my-surveys/', views.MySurveysView.as_view(), name='my_surveys'),
    path('analytics/', views.analytics_dashboard_view, name='analytics_dashboard'),

    # Authentication
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),

    # Survey CRUD & Builder
    path('surveys/create/', views.SurveyCreateView.as_view(), name='survey_create'),
    path('surveys/<slug:slug>/', views.SurveyDetailView.as_view(), name='survey_detail'),
    path('surveys/<slug:slug>/edit/', views.SurveyUpdateView.as_view(), name='survey_update'),
    path('surveys/<slug:slug>/delete/', views.SurveyDeleteView.as_view(), name='survey_delete'),
    path('surveys/<slug:slug>/builder/', views.survey_builder_view, name='survey_builder'),

    # Survey Taking, Sharing & Thank You
    path('surveys/<slug:slug>/take/', views.SurveyTakeView.as_view(), name='survey_take'),
    path('surveys/<slug:slug>/thank-you/', views.survey_thank_you_view, name='survey_thank_you'),
    path('surveys/<slug:slug>/share/', views.survey_share_manage_view, name='survey_share'),
    path('s/<str:token>/', views.SurveyTakeView.as_view(), name='survey_share_take'),

    # Results & Exports
    path('surveys/<slug:slug>/results/', views.survey_results_view, name='survey_results'),
    path('surveys/<slug:slug>/export/csv/', views.export_csv_view, name='export_csv'),
    path('surveys/<slug:slug>/export/excel/', views.export_excel_view, name='export_excel'),
    path('surveys/<slug:slug>/export/pdf/', views.export_pdf_view, name='export_pdf'),

    # DRF REST API
    path('api/surveys/', api_views.SurveyListAPIView.as_view(), name='api_survey_list'),
    path('api/surveys/<slug:slug>/', api_views.SurveyDetailAPIView.as_view(), name='api_survey_detail'),
    path('api/surveys/<slug:slug>/analytics/', api_views.SurveyAnalyticsAPIView.as_view(), name='api_survey_analytics'),
]
