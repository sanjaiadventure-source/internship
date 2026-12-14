import json
from datetime import date, datetime

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Avg, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .analytics import build_survey_analytics
from .exports import export_survey_csv, export_survey_excel, export_survey_pdf
from .forms import QuestionForm, SurveyForm, UserRegisterForm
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


def _get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class SurveyOwnerMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restrict access to the creator of a Survey (or staff)."""

    def test_func(self):
        obj = self.get_object()
        survey = obj.survey if hasattr(obj, 'survey') else obj
        return survey.created_by == self.request.user or self.request.user.is_staff


class RegisterView(CreateView):
    form_class = UserRegisterForm
    template_name = 'polls/register.html'
    success_url = reverse_lazy('polls:survey_list')

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        messages.success(self.request, f'Welcome, {user.username}! Your account has been created.')
        return redirect(self.success_url)


class UserLoginView(LoginView):
    template_name = 'polls/login.html'
    redirect_authenticated_user = True


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('polls:survey_list')


class SurveyListView(ListView):
    model = Survey
    template_name = 'polls/survey_list.html'
    context_object_name = 'surveys'
    paginate_by = 9

    def get_queryset(self):
        qs = Survey.objects.select_related('created_by')
        if self.request.user.is_authenticated:
            qs = qs.filter(Q(status='published') | Q(created_by=self.request.user))
        else:
            qs = qs.filter(status='published')

        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))

        status_filter = self.request.GET.get('status', '').strip()
        if status_filter:
            qs = qs.filter(status=status_filter)

        return qs.distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['search_query'] = self.request.GET.get('q', '').strip()
        ctx['status_filter'] = self.request.GET.get('status', '').strip()
        ctx['total_published'] = Survey.objects.filter(status='published').count()
        ctx['total_responses_all'] = Response.objects.filter(completed=True).count()
        return ctx


class MySurveysView(LoginRequiredMixin, ListView):
    model = Survey
    template_name = 'polls/my_surveys.html'
    context_object_name = 'surveys'

    def get_queryset(self):
        return Survey.objects.filter(created_by=self.request.user).prefetch_related('questions')


class SurveyDetailView(DetailView):
    model = Survey
    template_name = 'polls/survey_detail.html'
    context_object_name = 'survey'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        survey = self.object
        analytics, _ = SurveyAnalytics.objects.get_or_create(survey=survey)
        ctx['analytics'] = analytics
        ctx['questions'] = survey.questions.prefetch_related('choices').all()
        ctx['shares'] = survey.shares.all()
        ctx['is_owner'] = self.request.user.is_authenticated and (
            survey.created_by == self.request.user or self.request.user.is_staff
        )
        return ctx


class SurveyCreateView(LoginRequiredMixin, CreateView):
    model = Survey
    form_class = SurveyForm
    template_name = 'polls/survey_create.html'

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        SurveyAnalytics.objects.get_or_create(survey=self.object)
        SurveyShare.objects.get_or_create(survey=self.object, defaults={'is_public': True})
        messages.success(self.request, 'Survey created! Now add questions in the Survey Builder.')
        return response

    def get_success_url(self):
        return reverse('polls:survey_builder', kwargs={'slug': self.object.slug})


class SurveyUpdateView(SurveyOwnerMixin, UpdateView):
    model = Survey
    form_class = SurveyForm
    template_name = 'polls/survey_create.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def form_valid(self, form):
        messages.success(self.request, 'Survey updated successfully.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('polls:survey_detail', kwargs={'slug': self.object.slug})


class SurveyDeleteView(SurveyOwnerMixin, DeleteView):
    model = Survey
    template_name = 'polls/survey_confirm_delete.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('polls:my_surveys')


@login_required
def survey_builder_view(request, slug):
    """Manage questions, choices, ordering, and preview for a Survey."""
    survey = get_object_or_404(Survey, slug=slug)
    if survey.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'You do not have permission to edit this survey.')
        return redirect('polls:survey_detail', slug=survey.slug)

    if request.method == 'POST':
        action = request.POST.get('action', 'add_question')

        if action == 'add_question':
            form = QuestionForm(request.POST)
            if form.is_valid():
                question = form.save(commit=False)
                question.survey = survey
                if question.order == 0:
                    question.order = survey.questions.count() + 1
                question.save()
                form.save_choices(question)
                messages.success(request, 'Question added.')
                return redirect('polls:survey_builder', slug=survey.slug)
        elif action == 'delete_question':
            q_id = request.POST.get('question_id')
            Question.objects.filter(id=q_id, survey=survey).delete()
            messages.info(request, 'Question removed.')
            return redirect('polls:survey_builder', slug=survey.slug)
        elif action == 'move_question':
            q_id = request.POST.get('question_id')
            direction = request.POST.get('direction')
            questions = list(survey.questions.order_by('order', 'id'))
            idx = next((i for i, q in enumerate(questions) if str(q.id) == str(q_id)), None)
            if idx is not None:
                if direction == 'up' and idx > 0:
                    questions[idx - 1], questions[idx] = questions[idx], questions[idx - 1]
                elif direction == 'down' and idx < len(questions) - 1:
                    questions[idx + 1], questions[idx] = questions[idx], questions[idx + 1]
                for new_order, q in enumerate(questions, start=1):
                    if q.order != new_order:
                        q.order = new_order
                        q.save(update_fields=['order'])
            return redirect('polls:survey_builder', slug=survey.slug)
        elif action == 'publish_survey':
            survey.status = 'published'
            survey.save(update_fields=['status', 'updated_at'])
            messages.success(request, 'Survey is now published and accepting responses!')
            return redirect('polls:survey_detail', slug=survey.slug)
        else:
            form = QuestionForm()
    else:
        form = QuestionForm(initial={'order': survey.questions.count() + 1})

    questions = survey.questions.prefetch_related('choices').order_by('order', 'id')
    return render(
        request,
        'polls/survey_builder.html',
        {
            'survey': survey,
            'form': form,
            'questions': questions,
        },
    )


@method_decorator(xframe_options_exempt, name='dispatch')
class SurveyTakeView(View):
    """Render and process a survey submission (supports direct slug, share token, and iframe embed)."""

    template_name = 'polls/survey_take.html'

    def _resolve_survey(self, slug=None, token=None):
        if token:
            share = get_object_or_404(SurveyShare, share_token=token)
            if not share.is_valid:
                return share.survey, share, 'This share link is inactive or has expired.'
            return share.survey, share, None
        survey = get_object_or_404(Survey, slug=slug)
        return survey, None, None

    def _has_already_submitted(self, request, survey):
        if survey.allow_multiple:
            return False
        submitted_ids = request.session.get('submitted_surveys', [])
        if survey.id in submitted_ids:
            return True
        if request.user.is_authenticated and Response.objects.filter(survey=survey, user=request.user, completed=True).exists():
            return True
        return False

    def get(self, request, slug=None, token=None):
        survey, share, share_error = self._resolve_survey(slug=slug, token=token)
        is_preview = request.GET.get('preview') == '1' and request.user.is_authenticated and (
            survey.created_by == request.user or request.user.is_staff
        )
        is_embed = request.GET.get('embed') == '1'

        if share_error and not is_preview:
            return render(request, 'polls/survey_closed.html', {'survey': survey, 'reason': share_error, 'is_embed': is_embed})

        if not survey.is_accepting_responses and not is_preview:
            return render(
                request,
                'polls/survey_closed.html',
                {'survey': survey, 'reason': f'This survey is currently {survey.get_status_display().lower()}.', 'is_embed': is_embed},
            )

        if self._has_already_submitted(request, survey) and not is_preview:
            return render(
                request,
                'polls/survey_closed.html',
                {'survey': survey, 'reason': 'You have already submitted a response to this survey.', 'is_embed': is_embed},
            )

        # Increment view counter & record start timestamp in session
        if not is_preview:
            analytics, _ = SurveyAnalytics.objects.get_or_create(survey=survey)
            analytics.total_views += 1
            analytics.save(update_fields=['total_views', 'updated_at'])
            analytics.recalculate()
            request.session[f'survey_start_{survey.id}'] = timezone.now().isoformat()

        questions = survey.questions.prefetch_related('choices').order_by('order', 'id')
        return render(
            request,
            self.template_name,
            {
                'survey': survey,
                'questions': questions,
                'is_preview': is_preview,
                'is_embed': is_embed,
                'share': share,
                'errors': {},
                'submitted_data': {},
            },
        )

    def post(self, request, slug=None, token=None):
        survey, share, share_error = self._resolve_survey(slug=slug, token=token)
        is_embed = request.GET.get('embed') == '1'

        if share_error or not survey.is_accepting_responses:
            return render(
                request,
                'polls/survey_closed.html',
                {'survey': survey, 'reason': share_error or 'This survey is not accepting responses.', 'is_embed': is_embed},
            )

        if self._has_already_submitted(request, survey):
            return render(
                request,
                'polls/survey_closed.html',
                {'survey': survey, 'reason': 'Duplicate submissions are not allowed for this survey.', 'is_embed': is_embed},
            )

        questions = list(survey.questions.prefetch_related('choices').order_by('order', 'id'))
        errors = {}
        parsed_answers = []

        respondent_email = request.POST.get('respondent_email', '').strip()
        if not survey.is_anonymous and respondent_email:
            try:
                validate_email(respondent_email)
            except ValidationError:
                errors['respondent_email'] = 'Please enter a valid email address.'

        for q in questions:
            field_name = f'question_{q.id}'
            q_type = q.question_type

            if q_type == 'checkbox':
                values = request.POST.getlist(field_name)
                if q.is_required and not values:
                    errors[q.id] = 'Please select at least one option.'
                else:
                    valid_choices = Choice.objects.filter(question=q, id__in=values)
                    for c in valid_choices:
                        parsed_answers.append((q, {'choice': c}))

            elif q_type == 'mcq':
                val = request.POST.get(field_name, '').strip()
                if q.is_required and not val:
                    errors[q.id] = 'Please select an option.'
                elif val:
                    choice = Choice.objects.filter(question=q, id=val).first()
                    if not choice:
                        errors[q.id] = 'Invalid choice selected.'
                    else:
                        parsed_answers.append((q, {'choice': choice}))

            elif q_type in ('rating', 'scale'):
                val = request.POST.get(field_name, '').strip()
                if q.is_required and not val:
                    errors[q.id] = 'Please provide a value.'
                elif val:
                    try:
                        num = int(val)
                        if num < q.effective_min or num > q.effective_max:
                            errors[q.id] = f'Value must be between {q.effective_min} and {q.effective_max}.'
                        else:
                            key = 'rating_answer' if q_type == 'rating' else 'scale_answer'
                            parsed_answers.append((q, {key: num}))
                    except ValueError:
                        errors[q.id] = 'Please enter a valid integer.'

            elif q_type == 'date':
                val = request.POST.get(field_name, '').strip()
                if q.is_required and not val:
                    errors[q.id] = 'Please select a date.'
                elif val:
                    try:
                        d_val = date.fromisoformat(val)
                        parsed_answers.append((q, {'date_answer': d_val}))
                    except ValueError:
                        errors[q.id] = 'Please enter a valid date (YYYY-MM-DD).'

            elif q_type == 'email':
                val = request.POST.get(field_name, '').strip()
                if q.is_required and not val:
                    errors[q.id] = 'Please enter an email address.'
                elif val:
                    try:
                        validate_email(val)
                        parsed_answers.append((q, {'text_answer': val}))
                    except ValidationError:
                        errors[q.id] = 'Please enter a valid email address.'

            else:  # text
                val = request.POST.get(field_name, '').strip()
                if q.is_required and not val:
                    errors[q.id] = 'This question is required.'
                elif val:
                    parsed_answers.append((q, {'text_answer': val}))

        if errors:
            return render(
                request,
                self.template_name,
                {
                    'survey': survey,
                    'questions': questions,
                    'is_preview': False,
                    'is_embed': is_embed,
                    'share': share,
                    'errors': errors,
                    'submitted_data': request.POST,
                },
            )

        started_raw = request.session.pop(f'survey_start_{survey.id}', None)
        started_at = timezone.now()
        if started_raw:
            try:
                started_at = datetime.fromisoformat(started_raw)
                if timezone.is_naive(started_at):
                    started_at = timezone.make_aware(started_at)
            except ValueError:
                started_at = timezone.now()

        resp = Response.objects.create(
            survey=survey,
            user=None if survey.is_anonymous or not request.user.is_authenticated else request.user,
            respondent_ip=None if survey.is_anonymous else _get_client_ip(request),
            respondent_email='' if survey.is_anonymous else respondent_email,
            completed=True,
            started_at=started_at,
        )

        for question, kwargs in parsed_answers:
            Answer.objects.create(response=resp, question=question, **kwargs)

        analytics, _ = SurveyAnalytics.objects.get_or_create(survey=survey)
        analytics.recalculate()

        SurveyNotification.objects.create(
            survey=survey,
            message=f'New response #{resp.id} received for "{survey.title}".',
            is_sent=True,
            sent_at=timezone.now(),
        )

        submitted_ids = request.session.get('submitted_surveys', [])
        if survey.id not in submitted_ids:
            submitted_ids.append(survey.id)
            request.session['submitted_surveys'] = submitted_ids

        thank_you_url = reverse('polls:survey_thank_you', kwargs={'slug': survey.slug})
        if is_embed:
            thank_you_url += '?embed=1'
        return redirect(thank_you_url)


@xframe_options_exempt
def survey_thank_you_view(request, slug):
    survey = get_object_or_404(Survey, slug=slug)
    is_embed = request.GET.get('embed') == '1'
    return render(request, 'polls/thank_you.html', {'survey': survey, 'is_embed': is_embed})


def survey_results_view(request, slug):
    """Display real-time survey results with Chart.js visualizations."""
    survey = get_object_or_404(Survey, slug=slug)
    stats = build_survey_analytics(survey)
    return render(
        request,
        'polls/results.html',
        {
            'survey': survey,
            'stats': stats,
            'stats_json': json.dumps(stats),
        },
    )


@login_required
def analytics_dashboard_view(request):
    """Overall analytics dashboard across the user's surveys."""
    user_surveys = Survey.objects.filter(created_by=request.user).select_related('analytics')
    total_surveys = user_surveys.count()
    published_count = user_surveys.filter(status='published').count()
    total_responses = user_surveys.aggregate(total=Sum('total_responses'))['total'] or 0
    total_views = SurveyAnalytics.objects.filter(survey__in=user_surveys).aggregate(v=Sum('total_views'))['v'] or 0
    avg_completion = SurveyAnalytics.objects.filter(survey__in=user_surveys).aggregate(a=Avg('completion_rate'))['a'] or 0

    chart_labels = [s.title[:28] for s in user_surveys[:10]]
    chart_counts = [s.total_responses for s in user_surveys[:10]]

    return render(
        request,
        'polls/analytics_dashboard.html',
        {
            'surveys': user_surveys,
            'total_surveys': total_surveys,
            'published_count': published_count,
            'total_responses': total_responses,
            'total_views': total_views,
            'avg_completion': round(float(avg_completion), 2),
            'chart_labels_json': json.dumps(chart_labels),
            'chart_counts_json': json.dumps(chart_counts),
        },
    )


@login_required
def survey_share_manage_view(request, slug):
    """Create, toggle, or inspect share links and iframe embed code."""
    survey = get_object_or_404(Survey, slug=slug)
    if survey.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'You do not have permission to manage sharing for this survey.')
        return redirect('polls:survey_detail', slug=survey.slug)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_share':
            SurveyShare.objects.create(survey=survey, is_public=True)
            messages.success(request, 'New share link generated.')
        elif action == 'toggle_share':
            share_id = request.POST.get('share_id')
            share = get_object_or_404(SurveyShare, id=share_id, survey=survey)
            share.is_public = not share.is_public
            share.save(update_fields=['is_public', 'updated_at'])
            messages.info(request, 'Share link status updated.')
        return redirect('polls:survey_share', slug=survey.slug)

    shares = survey.shares.order_by('-created_at')
    if not shares.exists():
        SurveyShare.objects.create(survey=survey, is_public=True)
        shares = survey.shares.order_by('-created_at')

    return render(request, 'polls/survey_share.html', {'survey': survey, 'shares': shares})


@login_required
def export_csv_view(request, slug):
    survey = get_object_or_404(Survey, slug=slug)
    if survey.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'Permission denied.')
        return redirect('polls:survey_detail', slug=survey.slug)
    return export_survey_csv(survey)


@login_required
def export_excel_view(request, slug):
    survey = get_object_or_404(Survey, slug=slug)
    if survey.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'Permission denied.')
        return redirect('polls:survey_detail', slug=survey.slug)
    return export_survey_excel(survey)


@login_required
def export_pdf_view(request, slug):
    survey = get_object_or_404(Survey, slug=slug)
    if survey.created_by != request.user and not request.user.is_staff:
        messages.error(request, 'Permission denied.')
        return redirect('polls:survey_detail', slug=survey.slug)
    return export_survey_pdf(survey)
