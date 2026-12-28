import pytest

from reply_builder import has_numerical_pay_range


@pytest.mark.parametrize(
    "text",
    [
        "$140K",
        "$140K DOE",
        "$65/hr",
        "$65 / hr",
        "$65 DOE",
        "$120,000",
        "$120,000.00",
        "$140k-$160k",
        "$140-160K",
        "$60-$70/hr",
        "$120,000 - $140,000",
        "We raised $20M. This role pays $140K.",
    ],
)
def test_counts_as_pay(text):
    assert has_numerical_pay_range(text)


@pytest.mark.parametrize(
    "text",
    [
        "$20M",
        "$20 million",
        "$2B",
        "$1.5 billion",
        "$5M-$10M",
        "$10-20 million",
        "$10 - $20 million",
        "$20,000,000",
        "$5,000,000 - $10,000,000",
        "Salary: $1,000,000",
        "$65",
        "a $500 bonus",
        "We offer competitive pay.",
    ],
)
def test_does_not_count_as_pay(text):
    assert not has_numerical_pay_range(text)
