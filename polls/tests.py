from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from polls.models import (
    Answer,
    Choice,
    Question,
    Response,
    Survey,
    SurveyAnalytics,
    SurveyShare,
)


class PollSurveySystemTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alice', password='password123', email='alice@example.com')
        self.other_user = User.objects.create_user(username='bob', password='password123', email='bob@example.com')

        self.survey = Survey.objects.create(
            title='Product Feedback Survey',
            description='Tell us what you think.',
            status='published',
            is_anonymous=True,
            allow_multiple=True,
            created_by=self.user,
        )
        self.q_mcq = Question.objects.create(survey=self.survey, question_text='Favorite feature?', question_type='mcq', order=1)
        self.c1 = Choice.objects.create(question=self.q_mcq, choice_text='Charts', order=1)
        self.c2 = Choice.objects.create(question=self.q_mcq, choice_text='Exports', order=2)

        self.q_cb = Question.objects.create(survey=self.survey, question_text='Platforms used?', question_type='checkbox', order=2)
        self.cb1 = Choice.objects.create(question=self.q_cb, choice_text='Web', order=1)
        self.cb2 = Choice.objects.create(question=self.q_cb, choice_text='Mobile', order=2)

        self.q_rating = Question.objects.create(survey=self.survey, question_text='Rate UI', question_type='rating', min_value=1, max_value=5, order=3)
        self.q_scale = Question.objects.create(survey=self.survey, question_text='NPS Score', question_type='scale', min_value=1, max_value=10, order=4)
        self.q_text = Question.objects.create(survey=self.survey, question_text='Comments', question_type='text', order=5)
        self.q_date = Question.objects.create(survey=self.survey, question_text='Visit Date', question_type='date', order=6)
        self.q_email = Question.objects.create(survey=self.survey, question_text='Contact Email', question_type='email', order=7)

        self.share = SurveyShare.objects.create(survey=self.survey, is_public=True)
        SurveyAnalytics.objects.create(survey=self.survey)

    def test_survey_slug_and_accepting_responses(self):
        self.assertEqual(self.survey.slug, 'product-feedback-survey')
        self.assertTrue(self.survey.is_accepting_responses)
        self.survey.status = 'closed'
        self.survey.save()
        self.assertFalse(self.survey.is_accepting_responses)

    def test_survey_list_and_detail_views(self):
        resp = self.client.get(reverse('polls:survey_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Product Feedback Survey')

        detail_resp = self.client.get(reverse('polls:survey_detail', kwargs={'slug': self.survey.slug}))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'Favorite feature?')

    def test_survey_creation_and_builder_flow(self):
        self.client.login(username='alice', password='password123')
        create_resp = self.client.post(
            reverse('polls:survey_create'),
            {'title': 'New Poll', 'description': 'Quick poll', 'status': 'draft', 'is_anonymous': True},
        )
        self.assertEqual(create_resp.status_code, 302)
        new_survey = Survey.objects.get(title='New Poll')

        builder_url = reverse('polls:survey_builder', kwargs={'slug': new_survey.slug})
        add_resp = self.client.post(
            builder_url,
            {
                'action': 'add_question',
                'question_text': 'Pick one',
                'question_type': 'mcq',
                'order': 1,
                'is_required': True,
                'choices_text': 'Yes\nNo',
            },
        )
        self.assertEqual(add_resp.status_code, 302)
        self.assertEqual(new_survey.questions.count(), 1)
        self.assertEqual(new_survey.questions.first().choices.count(), 2)

    def test_submit_all_question_types_and_analytics(self):
        take_url = reverse('polls:survey_take', kwargs={'slug': self.survey.slug})
        get_resp = self.client.get(take_url)
        self.assertEqual(get_resp.status_code, 200)

        post_resp = self.client.post(
            take_url,
            {
                f'question_{self.q_mcq.id}': str(self.c1.id),
                f'question_{self.q_cb.id}': [str(self.cb1.id), str(self.cb2.id)],
                f'question_{self.q_rating.id}': '5',
                f'question_{self.q_scale.id}': '9',
                f'question_{self.q_text.id}': 'Great experience!',
                f'question_{self.q_date.id}': date.today().isoformat(),
                f'question_{self.q_email.id}': 'tester@example.com',
            },
        )
        self.assertRedirects(post_resp, reverse('polls:survey_thank_you', kwargs={'slug': self.survey.slug}))

        self.survey.refresh_from_db()
        self.assertEqual(self.survey.total_responses, 1)
        self.assertEqual(Response.objects.filter(survey=self.survey).count(), 1)
        self.assertEqual(Answer.objects.filter(response__survey=self.survey).count(), 8)

    def test_duplicate_prevention_when_allow_multiple_false(self):
        self.survey.allow_multiple = False
        self.survey.save()

        take_url = reverse('polls:survey_take', kwargs={'slug': self.survey.slug})
        payload = {
            f'question_{self.q_mcq.id}': str(self.c2.id),
            f'question_{self.q_cb.id}': [str(self.cb1.id)],
            f'question_{self.q_rating.id}': '4',
            f'question_{self.q_scale.id}': '8',
            f'question_{self.q_text.id}': 'Nice',
            f'question_{self.q_date.id}': '2026-12-14',
            f'question_{self.q_email.id}': 'user@example.com',
        }
        first = self.client.post(take_url, payload)
        self.assertEqual(first.status_code, 302)

        second = self.client.get(take_url)
        self.assertEqual(second.status_code, 200)
        self.assertContains(second, 'already submitted')

    def test_share_link_and_embed_mode(self):
        share_url = reverse('polls:survey_share_take', kwargs={'token': self.share.share_token})
        resp = self.client.get(share_url + '?embed=1')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Product Feedback Survey')

    def test_results_and_drf_analytics_api(self):
        results_url = reverse('polls:survey_results', kwargs={'slug': self.survey.slug})
        resp = self.client.get(results_url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Real-Time Results')

        api_url = reverse('polls:api_survey_analytics', kwargs={'slug': self.survey.slug})
        api_resp = self.client.get(api_url)
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.json()
        self.assertEqual(data['survey_id'], self.survey.id)
        self.assertEqual(len(data['questions']), 7)

    def test_exports_csv_excel_pdf(self):
        self.client.login(username='alice', password='password123')

        csv_resp = self.client.get(reverse('polls:export_csv', kwargs={'slug': self.survey.slug}))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertEqual(csv_resp['Content-Type'], 'text/csv')

        xlsx_resp = self.client.get(reverse('polls:export_excel', kwargs={'slug': self.survey.slug}))
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertIn('spreadsheetml', xlsx_resp['Content-Type'])

        pdf_resp = self.client.get(reverse('polls:export_pdf', kwargs={'slug': self.survey.slug}))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF'))

    def test_non_owner_cannot_export(self):
        self.client.login(username='bob', password='password123')
        resp = self.client.get(reverse('polls:export_csv', kwargs={'slug': self.survey.slug}))
        self.assertEqual(resp.status_code, 302)
