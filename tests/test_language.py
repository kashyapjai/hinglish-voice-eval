import pytest

from hinglish_voice_eval.language import detect_language, is_code_switched


def test_detect_english():
    assert detect_language("What is my order status?") == "english"


def test_detect_hinglish_roman():
    assert detect_language("Mujhe kal callback kar do") == "hinglish"


def test_detect_hindi_devanagari():
    assert detect_language("इस प्लान की कीमत कितनी है?") == "hindi"


def test_detect_mixed_script_is_hinglish():
    assert detect_language("मुझे EMI पर phone लेना है") == "hinglish"


def test_code_switch_roman_mix():
    assert is_code_switched("Mera refund kab aayega, amount bank mein bhejo")


def test_code_switch_mixed_script():
    assert is_code_switched("मुझे EMI पर phone लेना है")


def test_not_code_switched():
    assert not is_code_switched("What is my order status?")
    assert not is_code_switched("इस प्लान की कीमत कितनी है?")


@pytest.mark.parametrize("text", [
    "Please send it to me",
    "I want to do this today",
    "Price per month?",
    "The main problem is delivery",
])
def test_english_with_hindi_look_alike_words_stays_english(text):
    assert detect_language(text) == "english"
    assert not is_code_switched(text)


def test_look_alike_words_still_count_next_to_real_hindi():
    assert detect_language("Main kal call karunga") == "hinglish"
    assert detect_language("Mujhe ye do") == "hinglish"
