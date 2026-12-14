from collections import Counter
from django.db.models import Count
from django.db.models.functions import TruncDate

from .models import Answer, SurveyAnalytics


def build_question_stats(question):
    """Return structured chart and summary stats for a single Question."""
    answers = Answer.objects.filter(question=question, response__completed=True).select_related('choice')
    total = answers.count()

    data = {
        'id': question.id,
        'question_text': question.question_text,
        'question_type': question.question_type,
        'question_type_display': question.get_question_type_display(),
        'total_answers': total,
        'labels': [],
        'counts': [],
        'average': None,
        'text_samples': [],
    }

    if question.question_type in ('mcq', 'checkbox'):
        choices = list(question.choices.all())
        counts_map = Counter(a.choice_id for a in answers if a.choice_id is not None)
        data['labels'] = [c.choice_text for c in choices]
        data['counts'] = [counts_map.get(c.id, 0) for c in choices]
        data['chart_type'] = 'doughnut' if question.question_type == 'mcq' else 'bar'

    elif question.question_type in ('rating', 'scale'):
        min_v = question.effective_min
        max_v = question.effective_max
        values = [
            a.rating_answer if question.question_type == 'rating' else a.scale_answer
            for a in answers
        ]
        values = [v for v in values if v is not None]
        counts_map = Counter(values)
        data['labels'] = [str(v) for v in range(min_v, max_v + 1)]
        data['counts'] = [counts_map.get(v, 0) for v in range(min_v, max_v + 1)]
        data['average'] = round(sum(values) / len(values), 2) if values else 0
        data['chart_type'] = 'bar'

    elif question.question_type == 'date':
        dates = [a.date_answer.isoformat() for a in answers if a.date_answer is not None]
        counts_map = Counter(dates)
        sorted_dates = sorted(counts_map.keys())
        data['labels'] = sorted_dates
        data['counts'] = [counts_map[d] for d in sorted_dates]
        data['chart_type'] = 'bar'

    else:  # text or email
        samples = [a.text_answer for a in answers if a.text_answer][:20]
        data['text_samples'] = samples
        data['chart_type'] = 'text'

    return data


def build_survey_analytics(survey):
    """Return full real-time analytics payload for a Survey."""
    analytics, _ = SurveyAnalytics.objects.get_or_create(survey=survey)
    analytics.recalculate()

    questions_stats = [build_question_stats(q) for q in survey.questions.prefetch_related('choices').all()]

    timeline_qs = (
        survey.responses.filter(completed=True)
        .annotate(day=TruncDate('completed_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    timeline_labels = [entry['day'].isoformat() for entry in timeline_qs if entry['day']]
    timeline_counts = [entry['count'] for entry in timeline_qs if entry['day']]

    return {
        'survey_id': survey.id,
        'title': survey.title,
        'status': survey.status,
        'total_views': analytics.total_views,
        'total_responses': survey.total_responses,
        'completion_rate': float(analytics.completion_rate),
        'average_time': float(analytics.average_time),
        'questions': questions_stats,
        'timeline': {
            'labels': timeline_labels,
            'counts': timeline_counts,
        },
    }
