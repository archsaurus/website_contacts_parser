import pytest # noqa

from scraper.parser import parse_html, extract_contacts

HTML_WITH_CONTACTS = """
<!doctype html>
<html lang="ru">
<head>
  <meta name="description" content="
    Связаться: info@example.com, +7 (495) 123‑45‑67
  ">
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Organization",
    "email": "contact@corp.ru",
    "telephone": "+7 495 765 43 21"
  }
  </script>
</head>
<body>
  <a href="mailto:sales@corp.ru">Write us</a>
  <a href="tel:+74951234567">Call</a>
  <address>+7 495 111‑22‑33</address>
</body>
</html>
"""


def test_extract_all_contacts():
    soup = parse_html(HTML_WITH_CONTACTS)
    emails, phones = extract_contacts(soup)

    # email из meta + JSON‑LD + mailto
    assert {
        "info@example.com",
        "contact@corp.ru",
        "sales@corp.ru"
    } <= emails

    # phone из meta, JSON‑LD, tel:, address
    expected = {
        "+74951234567",  # из meta (плюс в начале)
        "+74957654321",  # из JSON‑LD (приведено к E164)
        "+74951234567",  # из <a href="tel:">
        "+74951112233",  # из <address>
    }

    # phonenumbers.format_number возвращает E164,
    # но fallback‑регекс может оставлять пробелы – сравниваем по набору цифр

    norm = lambda p: "".join(filter(str.isdigit, p)) # noqa

    assert {norm(p) for p in phones} == {norm(p) for p in expected}
