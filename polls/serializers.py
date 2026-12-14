from rest_framework import serializers

from .models import Choice, Question, Survey


class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ('id', 'choice_text', 'order')


class QuestionSerializer(serializers.ModelSerializer):
    choices = ChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = (
            'id',
            'question_text',
            'question_type',
            'is_required',
            'order',
            'help_text',
            'min_value',
            'max_value',
            'choices',
        )


class SurveySerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, read_only=True)
    created_by = serializers.ReadOnlyField(source='created_by.username')

    class Meta:
        model = Survey
        fields = (
            'id',
            'title',
            'slug',
            'description',
            'status',
            'is_anonymous',
            'allow_multiple',
            'start_date',
            'end_date',
            'created_by',
            'total_responses',
            'created_at',
            'questions',
        )
