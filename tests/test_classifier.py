from unittest.mock import patch

import requests

from classifier import ClassifierError, JobDescriptionClassifier

parse = JobDescriptionClassifier._parse_yes_no


def test_parses_plain_answers():
    assert parse("YES") is True
    assert parse(" no. ") is False


def test_parses_answers_that_ignore_the_prompt():
    assert parse("Job Opening") is True
    assert parse("Newsletter") is False


def test_unclear_answer_is_not_a_job():
    assert parse("") is False
    assert parse("I am not sure") is False


def test_ollama_failure_raises_classifier_error():
    with patch("classifier.requests.post", side_effect=requests.ConnectionError):
        try:
            JobDescriptionClassifier().is_job_description("s", "b")
        except ClassifierError:
            return
    raise AssertionError("expected ClassifierError")


def test_word_starting_with_no_is_not_read_as_no():
    assert parse("Note: this is a job opening") is True


def test_punctuation_around_the_answer_is_ignored():
    assert parse("**Yes**") is True
    assert parse("No, this is about hiring.") is False


def test_answers_starting_with_not_stay_no():
    assert parse("Not a hiring email") is False
    assert parse("Nope, not recruiting") is False
