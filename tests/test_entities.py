from hinglish_voice_eval.entities import (
    extract_amount,
    extract_date,
    extract_entities,
    extract_name,
    extract_phone,
)


def test_phone_plain():
    assert extract_phone("mera number 9876543210 hai") == "9876543210"


def test_phone_with_country_code_and_spaces():
    assert extract_phone("call me on +91 98765 43210") == "9876543210"


def test_phone_missing():
    assert extract_phone("mujhe callback chahiye") is None


def test_amount_rupees():
    assert extract_amount("4999 rupees kat gaye") == 4999
    assert extract_amount("Rs 4,999 lagega") == 4999
    assert extract_amount("₹2500 ka plan hai") == 2500


def test_amount_hindi_units():
    assert extract_amount("50 hazaar ka loan chahiye") == 50000
    assert extract_amount("2 lakh tak ka budget hai") == 200000
    assert extract_amount("5k mein ho jayega kya") == 5000


def test_amount_missing():
    assert extract_amount("price kitna hai") is None


def test_date_explicit():
    assert extract_date("15 January 2027 ko demo chahiye") == "2027-01-15"
    assert extract_date("demo on 2027-01-15") == "2027-01-15"
    assert extract_date("15/01/2027 ko call karo") == "2027-01-15"


def test_date_relative_words():
    assert extract_date("mujhe kal callback kar do") == "tomorrow"
    assert extract_date("aaj hi chahiye") == "today"
    assert extract_date("परसों कॉल करना") == "day_after_tomorrow"


def test_name_patterns():
    assert extract_name("mera naam Rohit Sharma hai") == "Rohit Sharma"
    assert extract_name("my name is Priya Singh") == "Priya Singh"
    assert extract_name("main Priya bol rahi hoon") == "Priya"
    assert extract_name("मेरा नाम अर्जुन है") == "अर्जुन"


def test_extract_entities_skips_missing():
    result = extract_entities("mera naam Rohit hai, number 9876543210 hai")
    assert result == {"phone": "9876543210", "name": "Rohit"}
