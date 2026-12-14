from django.contrib import admin

from .models import (
    Answer,
    Choice,
    Question,
    Response,
    Survey,
    SurveyAnalytics,
    SurveyNotification,
    SurveyShare,
)


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2
    ordering = ('order',)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1
    ordering = ('order',)
    show_change_link = True


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ('question', 'choice', 'text_answer', 'rating_answer', 'scale_answer', 'date_answer')


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ('title', 'status', 'created_by', 'is_anonymous', 'allow_multiple', 'total_responses', 'created_at')
    list_filter = ('status', 'is_anonymous', 'allow_multiple', 'created_at')
    search_fields = ('title', 'description', 'slug')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question_text', 'survey', 'question_type', 'is_required', 'order')
    list_filter = ('question_type', 'is_required', 'survey')
    search_fields = ('question_text', 'survey__title')
    inlines = [ChoiceInline]


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ('choice_text', 'question', 'order')
    list_filter = ('question__survey',)
    search_fields = ('choice_text',)


@admin.register(Response)
class ResponseAdmin(admin.ModelAdmin):
    list_display = ('survey', 'user', 'respondent_email', 'respondent_ip', 'completed', 'started_at', 'completed_at')
    list_filter = ('completed', 'survey', 'completed_at')
    search_fields = ('respondent_email', 'survey__title', 'user__username')
    inlines = [AnswerInline]


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('response', 'question', 'choice', 'rating_answer', 'scale_answer', 'date_answer', 'created_at')
    list_filter = ('question__question_type', 'question__survey')


@admin.register(SurveyAnalytics)
class SurveyAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('survey', 'total_views', 'completion_rate', 'average_time', 'updated_at')
    search_fields = ('survey__title',)


@admin.register(SurveyShare)
class SurveyShareAdmin(admin.ModelAdmin):
    list_display = ('survey', 'share_token', 'is_public', 'expires_at', 'created_at')
    list_filter = ('is_public',)
    search_fields = ('survey__title', 'share_token')


@admin.register(SurveyNotification)
class SurveyNotificationAdmin(admin.ModelAdmin):
    list_display = ('survey', 'message', 'is_sent', 'sent_at', 'created_at')
    list_filter = ('is_sent',)
