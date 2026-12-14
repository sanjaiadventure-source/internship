from datetime import date, timedelta
import random

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from polls.models import (
    Answer,
    Choice,
    Question,
    Response,
    Survey,
    SurveyAnalytics,
    SurveyNotification,
    SurveyShare,
)


class Command(BaseCommand):
    help = 'Seed sample surveys, questions, choices, and responses for testing and demo.'

    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@example.com', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            admin_user.set_password('admin1234')
            admin_user.save()

        demo_user, created = User.objects.get_or_create(
            username='demo',
            defaults={'email': 'demo@example.com'},
        )
        if created:
            demo_user.set_password('demo1234')
            demo_user.save()

        if Survey.objects.filter(slug='developer-experience-survey').exists():
            self.stdout.write(self.style.WARNING('Sample data already seeded.'))
            return

        survey1 = Survey.objects.create(
            title='Developer Experience & Tech Stack Survey',
            slug='developer-experience-survey',
            description='Help us understand your favorite backend frameworks, databases, and tooling preferences.',
            status='published',
            is_anonymous=True,
            allow_multiple=True,
            created_by=demo_user,
        )

        q1 = Question.objects.create(
            survey=survey1,
            question_text='Which Python web framework do you use most?',
            question_type='mcq',
            order=1,
        )
        q1_choices = [
            Choice.objects.create(question=q1, choice_text='Django', order=1),
            Choice.objects.create(question=q1, choice_text='FastAPI', order=2),
            Choice.objects.create(question=q1, choice_text='Flask', order=3),
            Choice.objects.create(question=q1, choice_text='Other', order=4),
        ]

        q2 = Question.objects.create(
            survey=survey1,
            question_text='Which databases have you used in production?',
            question_type='checkbox',
            order=2,
        )
        q2_choices = [
            Choice.objects.create(question=q2, choice_text='MySQL', order=1),
            Choice.objects.create(question=q2, choice_text='PostgreSQL', order=2),
            Choice.objects.create(question=q2, choice_text='SQLite', order=3),
            Choice.objects.create(question=q2, choice_text='Redis', order=4),
        ]

        q3 = Question.objects.create(
            survey=survey1,
            question_text='Rate your overall satisfaction with Django ORM (1-5)',
            question_type='rating',
            min_value=1,
            max_value=5,
            order=3,
        )

        q4 = Question.objects.create(
            survey=survey1,
            question_text='How likely are you to recommend this stack (1-10)?',
            question_type='scale',
            min_value=1,
            max_value=10,
            order=4,
        )

        q5 = Question.objects.create(
            survey=survey1,
            question_text='Any additional feedback or feature requests?',
            question_type='text',
            is_required=False,
            order=5,
        )

        q6 = Question.objects.create(
            survey=survey1,
            question_text='When did you start using Python?',
            question_type='date',
            is_required=False,
            order=6,
        )

        feedback_samples = [
            'Love the admin interface and migrations!',
            'Great ecosystem and documentation.',
            'Real-time analytics charts are super clean.',
            'Easy to export reports to PDF and Excel.',
        ]

        analytics1 = SurveyAnalytics.objects.create(survey=survey1, total_views=25)
        for i in range(12):
            started = timezone.now() - timedelta(seconds=random.randint(35, 180))
            resp = Response.objects.create(
                survey=survey1,
                completed=True,
                started_at=started,
            )
            Answer.objects.create(response=resp, question=q1, choice=random.choice(q1_choices))
            for ch in random.sample(q2_choices, k=random.randint(1, 3)):
                Answer.objects.create(response=resp, question=q2, choice=ch)
            Answer.objects.create(response=resp, question=q3, rating_answer=random.randint(3, 5))
            Answer.objects.create(response=resp, question=q4, scale_answer=random.randint(6, 10))
            Answer.objects.create(response=resp, question=q5, text_answer=feedback_samples[i % len(feedback_samples)])
            Answer.objects.create(response=resp, question=q6, date_answer=date(2022 + (i % 3), 1 + (i % 11), 10))

        analytics1.recalculate()
        SurveyShare.objects.create(survey=survey1, is_public=True)
        SurveyNotification.objects.create(
            survey=survey1,
            message='Sample survey seeded with 12 responses.',
            is_sent=True,
            sent_at=timezone.now(),
        )

        # Second sample poll
        survey2 = Survey.objects.create(
            title='Quick Team Poll: Preferred Sprint Demo Day',
            slug='preferred-sprint-demo-day',
            description='Vote for the best day of the week for our weekly sprint demo.',
            status='published',
            is_anonymous=False,
            allow_multiple=False,
            created_by=demo_user,
        )
        p1 = Question.objects.create(
            survey=survey2,
            question_text='Which day works best for you?',
            question_type='mcq',
            order=1,
        )
        p_choices = [
            Choice.objects.create(question=p1, choice_text='Wednesday', order=1),
            Choice.objects.create(question=p1, choice_text='Thursday', order=2),
            Choice.objects.create(question=p1, choice_text='Friday', order=3),
        ]
        Question.objects.create(
            survey=survey2,
            question_text='Work email for calendar invite',
            question_type='email',
            is_required=False,
            order=2,
        )
        analytics2 = SurveyAnalytics.objects.create(survey=survey2, total_views=10)
        for _ in range(5):
            r = Response.objects.create(survey=survey2, completed=True, started_at=timezone.now() - timedelta(seconds=20))
            Answer.objects.create(response=r, question=p1, choice=random.choice(p_choices))
        analytics2.recalculate()
        SurveyShare.objects.create(survey=survey2, is_public=True)

        self.stdout.write(self.style.SUCCESS('Successfully seeded sample surveys, questions, and responses!'))
