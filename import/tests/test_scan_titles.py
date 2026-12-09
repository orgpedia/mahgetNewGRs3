from mahgetgrs_import.onetime.scan_titles import language


def test_language():
    assert language("शासन निर्णय क्रमांक") == "mr"
    assert language("Regarding the promotion of 1 post") == "en"
    assert language("संवकणण-2023/प्र.क्र.52 GR") == "mr"
    assert language("2026") == ""
