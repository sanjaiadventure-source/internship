from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Choice, Question, Survey


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class SurveyForm(forms.ModelForm):
    class Meta:
        model = Survey
        fields = (
            'title',
            'description',
            'status',
            'is_anonymous',
            'allow_multiple',
            'start_date',
            'end_date',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Customer Satisfaction Survey'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe the purpose of your poll or survey...'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'is_anonymous': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'allow_multiple': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'start_date': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'end_date': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }


class QuestionForm(forms.ModelForm):
    choices_text = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'One choice per line (for Multiple Choice or Checkbox)',
            }
        ),
        help_text='Enter one option per line for MCQ or Checkbox questions.',
    )

    class Meta:
        model = Question
        fields = (
            'question_text',
            'question_type',
            'is_required',
            'order',
            'help_text',
            'min_value',
            'max_value',
        )
        widgets = {
            'question_text': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Enter your question...'}),
            'question_type': forms.Select(attrs={'class': 'form-select'}),
            'is_required': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'help_text': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional hint for respondents'}),
            'min_value': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Min (e.g. 1)'}),
            'max_value': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Max (e.g. 5 or 10)'}),
        }

    def save_choices(self, question):
        """Sync Choice objects from newline-separated choices_text."""
        if question.question_type not in ('mcq', 'checkbox'):
            return
        raw = self.cleaned_data.get('choices_text', '')
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        if not lines:
            return
        question.choices.all().delete()
        for idx, text in enumerate(lines, start=1):
            Choice.objects.create(question=question, choice_text=text, order=idx)
