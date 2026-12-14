import secrets
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

# Question Type Choices
QUESTION_TYPES = [
    ('mcq', 'Multiple Choice'),
    ('checkbox', 'Checkbox'),
    ('rating', 'Rating'),
    ('text', 'Text'),
    ('scale', 'Scale'),
    ('date', 'Date'),
    ('email', 'Email'),
]


class Survey(models.Model):
    """Represents a poll or survey with lifecycle status and response settings."""

    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('closed', 'Closed'),
        ('archived', 'Archived'),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_anonymous = models.BooleanField(default=True)
    allow_multiple = models.BooleanField(default=False)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='surveys')
    total_responses = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)[:180] or 'survey'
            slug = base_slug
            counter = 1
            while Survey.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_accepting_responses(self):
        """Return True if the survey is published and within its active date window."""
        if self.status != 'published':
            return False
        now = timezone.now()
        if self.start_date and now < self.start_date:
            return False
        if self.end_date and now > self.end_date:
            return False
        return True


class Question(models.Model):
    """A single question belonging to a Survey."""

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='questions')
    question_text = models.TextField()
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPES, default='mcq')
    is_required = models.BooleanField(default=True)
    order = models.IntegerField(default=0)
    help_text = models.CharField(max_length=200, blank=True)
    min_value = models.IntegerField(null=True, blank=True)
    max_value = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.survey.title} - {self.question_text[:50]}'

    @property
    def effective_min(self):
        if self.min_value is not None:
            return self.min_value
        return 1

    @property
    def effective_max(self):
        if self.max_value is not None:
            return self.max_value
        return 5 if self.question_type == 'rating' else 10


class Choice(models.Model):
    """Answer option for MCQ and Checkbox questions."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    choice_text = models.CharField(max_length=200)
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.choice_text


class Response(models.Model):
    """A respondent's submission for a Survey."""

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='responses')
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='survey_responses',
    )
    respondent_ip = models.GenericIPAddressField(null=True, blank=True)
    respondent_email = models.EmailField(blank=True)
    completed = models.BooleanField(default=True)
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-completed_at']

    def __str__(self):
        return f'Response to {self.survey.title}'

    @property
    def duration_seconds(self):
        if self.started_at and self.completed_at:
            delta = (self.completed_at - self.started_at).total_seconds()
            return max(0.0, delta)
        return 0.0


class Answer(models.Model):
    """An individual answer to a Question within a Response."""

    response = models.ForeignKey(Response, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    choice = models.ForeignKey(
        Choice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='answers',
    )
    text_answer = models.TextField(blank=True)
    rating_answer = models.IntegerField(null=True, blank=True)
    scale_answer = models.IntegerField(null=True, blank=True)
    date_answer = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Answer for {self.question.question_text[:50]}'

    @property
    def display_value(self):
        if self.choice:
            return self.choice.choice_text
        if self.rating_answer is not None:
            return str(self.rating_answer)
        if self.scale_answer is not None:
            return str(self.scale_answer)
        if self.date_answer is not None:
            return self.date_answer.isoformat()
        return self.text_answer


class SurveyAnalytics(models.Model):
    """Aggregated analytics metrics for a Survey."""

    survey = models.OneToOneField(Survey, on_delete=models.CASCADE, related_name='analytics')
    total_views = models.IntegerField(default=0)
    completion_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    average_time = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Survey analytics'

    def __str__(self):
        return f'Analytics for {self.survey.title}'

    def recalculate(self):
        """Recompute total_responses, completion_rate, and average_time from DB."""
        completed_responses = self.survey.responses.filter(completed=True)
        total_completed = completed_responses.count()
        self.survey.total_responses = total_completed
        self.survey.save(update_fields=['total_responses', 'updated_at'])

        if self.total_views > 0:
            rate = min(100.0, (total_completed / self.total_views) * 100.0)
            self.completion_rate = Decimal(f'{rate:.2f}')
        else:
            self.completion_rate = Decimal('100.00' if total_completed > 0 else '0.00')

        durations = [r.duration_seconds for r in completed_responses if r.started_at and r.completed_at]
        avg_sec = sum(durations) / len(durations) if durations else 0.0
        self.average_time = Decimal(f'{avg_sec:.2f}')
        self.save(update_fields=['completion_rate', 'average_time', 'updated_at'])


class SurveyShare(models.Model):
    """Shareable link/embed configuration for a Survey."""

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='shares')
    share_token = models.CharField(max_length=100, unique=True, blank=True)
    is_public = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Share for {self.survey.title}'

    def save(self, *args, **kwargs):
        if not self.share_token:
            token = secrets.token_urlsafe(12)
            while SurveyShare.objects.filter(share_token=token).exists():
                token = secrets.token_urlsafe(12)
            self.share_token = token
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        if not self.is_public:
            return False
        if self.expires_at and timezone.now() > self.expires_at:
            return False
        return True


class SurveyNotification(models.Model):
    """Notification log for survey events (e.g. new response, survey closed)."""

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    is_sent = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Notification for {self.survey.title}'
