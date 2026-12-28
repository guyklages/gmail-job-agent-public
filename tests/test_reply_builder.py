from reply_builder import ReplyConfig, build_reply, has_job_id, has_numerical_pay_range

CONFIG = ReplyConfig(legal_name="Test User", birth_month_day="0101")


def test_asks_for_job_id_and_pay_range_when_both_missing():
    reply = build_reply("Writer role", "Are you interested?", CONFIG)
    assert CONFIG.job_id_request in reply
    assert CONFIG.pay_range_request in reply


def test_skips_both_requests_when_email_has_them():
    reply = build_reply("Job ID 123", "Pay is $50 - $60 per hour", CONFIG)
    assert CONFIG.job_id_request not in reply
    assert CONFIG.pay_range_request not in reply


def test_job_id_is_case_insensitive():
    assert has_job_id("JOB ID: 42", "")


def test_recognizes_common_pay_formats():
    for text in ["$120,000 - $140,000", "$140k-$160k", "$65/hr", "Salary: $90,000"]:
        assert has_numerical_pay_range(text), text


def test_text_without_pay_is_not_a_pay_range():
    assert not has_numerical_pay_range("We offer competitive pay.")


def test_closing_fills_in_placeholders():
    config = ReplyConfig(legal_name="Test User", closing="I am {legal_name}.")
    assert "I am Test User." in build_reply("Hi", "Hello", config)


def test_empty_setting_leaves_paragraph_out():
    config = ReplyConfig(job_id_request="")
    assert "JOB ID" not in build_reply("Hi", "Hello", config)
