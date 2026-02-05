import re
import logging

import extruct
import phonenumbers

from bs4 import BeautifulSoup
from lxml import html as lxml_html


MAX_HTML_SIZE = 5 * 2**20  # 5 MiB


def parse_html(raw_html: str) -> BeautifulSoup:
    if len(raw_html) > MAX_HTML_SIZE:
        log = logging.getLogger(__name__)
        log.warning(
            "HTML size %d exceeds limit → skip parsing",
            len(raw_html)
        )

        return BeautifulSoup("", "html.parser")

    try:
        doc = lxml_html.fromstring(raw_html)

        return BeautifulSoup(lxml_html.tostring(doc), "lxml")

    except Exception as exc:
        log.waring(
            'Can\'t parse html with lxml because "%s". '
            'Trying html5lib',
            exc
        )

        # fallback – более «мягкий», но можем потерять часть документа
        return BeautifulSoup(raw_html, "html5lib")


def _safe_extract(
    extractor: callable[[BeautifulSoup], tuple[set[str], set[str]]],
    soup: BeautifulSoup,
) -> tuple[set[str], set[str]]:
    """Выполняет extractor, в случае ошибки возвращает пустые множества."""
    try:
        return extractor(soup)

    except Exception as exc:  # noqa: BLE001
        log = logging.getLogger(__name__)
        log.debug(
            "Extractor %s raised %s. Exception ignored",
            extractor.__name__, exc
        )

        return set(), set()


def extract_emails(text: str) -> set[str]:
    email_regexp = re.compile(
        r"""(?i)([a-z0-9._%+-]+)@([a-z0-9.-]+\.[a-z]{2,})"""
    )

    return {m[0] + "@" + m[1] for m in email_regexp.findall(text)}


def extract_phones(
    text: str,
    default_region: str = "RU"
) -> set[str]:
    phones = set()

    phone_number_fallback_regexp = re.compile(
        r'^(?:\+)?'                     # опциональный '+'
        r'(?:\d{1,3})?'                 # код страны
        r'[ \-.()]*'                    # разделитель
        r'(?:\(?\d{1,4}\)?[ \-.()]*)?'  # код страны/региона
        r'(?:\d[ \-.()]*){6,14}\d'      # основная часть номера: 7‑15 цифр
        r'(?:[ \-]*'                    # optional separator before ext
        r'(?:ext\.?|x|#|;)\s*'          # ext marker
        r'\d{1,6})?'                    # extension up to 6 digits
        r'$',
        re.IGNORECASE
    )

    for match in phonenumbers.PhoneNumberMatcher(text, default_region):
        phones.add(phonenumbers.format_number(
            match.number,
            phonenumbers.PhoneNumberFormat.E164
        ))

    for raw in phone_number_fallback_regexp.findall(text):
        cleaned = re.sub(r"[^\d+]", "", raw)
        if cleaned:
            phones.add(cleaned)

    return phones


def _extract_contacts_from_robots(txt: str) -> tuple[set[str], set[str]]:
    emails, phones = set(), set()
    for line in txt.splitlines():
        line = line.strip()
        if line.lower().startswith('contact:'):
            # Формат может быть "Contact: email@example.com"
            emails.update(extract_emails(line))
            phones.update(extract_phones(line))
    return emails, phones


def _extract_from_meta(soup: BeautifulSoup) -> tuple[set[str], set[str]]:
    """Ищет e‑mail/телефон в <meta> (content, name, property)."""
    emails, phones = set(), set()
    for tag in soup.find_all('meta'):
        content = tag.get('content', '')
        if not content:
            continue
        emails.update(extract_emails(content))
        phones.update(extract_phones(content))
    return emails, phones


def _extract_from_jsonld(soup: BeautifulSoup) -> tuple[set[str], set[str]]:
    """Ищет JSON‑LD (schema.org) внутри <script type="application/ld+json">.
    Поддерживает вложенные структуры.
    """
    emails, phones = set(), set()
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            import json

            data = json.loads(script.string)

        except Exception:
            continue

        stack = [data]
        while stack:
            obj = stack.pop()

            if isinstance(obj, dict):
                for key, val in obj.items():
                    if isinstance(val, (dict, list)):
                        stack.append(val)

                    elif isinstance(val, str):
                        if 'email' in key.lower():
                            emails.update(extract_emails(val))

                        if (
                            'phone' in key.lower()
                            or
                            'telephone' in key.lower()
                        ):
                            phones.update(extract_phones(val))

            elif isinstance(obj, list):
                stack.extend(obj)

    return emails, phones


def _extract_from_microdata(soup: BeautifulSoup) -> tuple[set[str], set[str]]:
    """Использует библиотеку extruct для microdata / rdfa.
    Возвращает найденные контакты.
    """
    emails, phones = set(), set()

    data = extruct.extract(
        str(soup),
        base_url='',
        syntaxes=['microdata', 'rdfa'],
        errors='ignore'
    )

    for syntax in ('microdata', 'rdfa'):
        for item in data.get(syntax, []):
            # item – dict, обычно содержит свойства вроде "email", "telephone"
            for key, val in item.items():
                if isinstance(val, str):
                    if 'email' in key.lower():
                        emails.update(extract_emails(val))

                    if (
                        'phone' in key.lower()
                        or
                        'telephone' in key.lower()
                    ):
                        phones.update(extract_phones(val))

                elif isinstance(val, list):
                    for elem in val:
                        if isinstance(elem, str):
                            if 'email' in key.lower():
                                emails.update(extract_emails(elem))

                            if (
                                'phone' in key.lower()
                                or
                                'telephone' in key.lower()
                            ):
                                phones.update(extract_phones(elem))

    return emails, phones


def _extract_from_mailto_tel(soup: BeautifulSoup) -> tuple[set[str], set[str]]:
    """Обрабатывает <a href="mailto:…"> и <a href="tel:…">."""
    emails, phones = set(), set()
    for a in soup.find_all('a', href=True):
        href = a['href'].strip()
        if href.lower().startswith('mailto:'):
            # исключаем параметры query-string
            mail = href[7:].split('?')[0]
            emails.update(extract_emails(mail))
        elif href.lower().startswith('tel:'):
            tel = href[4:]
            phones.update(extract_phones(tel))
    return emails, phones


def _extract_from_hidden_inputs(
    soup: BeautifulSoup
) -> tuple[set[str], set[str]]:
    """Скрытые <input> могут хранить e‑mail/телефон \
        (например, в формах обратной связи)."""
    emails, phones = set(), set()
    for inp in soup.find_all('input', {'type': 'hidden', 'value': True}):
        val = inp['value']
        emails.update(extract_emails(val))
        phones.update(extract_phones(val))
    return emails, phones


def _extract_from_text_blocks(
    soup: BeautifulSoup
) -> tuple[set[str], set[str]]:
    """Обычный поиск в «видимом» тексте + в заголовках + в <address>."""
    visible = soup.get_text(separator=' ', strip=True)
    # Можно добавить поиск в <title>, <h1..h6>, <address>
    for tag in soup.find_all(
        ['title', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'address']
    ):
        visible += ' ' + tag.get_text(separator=' ', strip=True)

    emails = extract_emails(visible)
    phones = extract_phones(visible)
    return emails, phones


def extract_contacts(soup: BeautifulSoup) -> tuple[set[str], set[str]]:
    """Объединяет все источники контактов.
    Returns:
        tuple(set[str], set[str]): (emails, phones)
    """
    emails: set[str] = set()
    phones: set[str] = set()

    for src in [
        _extract_from_meta,
        _extract_from_jsonld,
        _extract_from_microdata,
        _extract_from_mailto_tel,
        _extract_from_hidden_inputs,
        _extract_from_text_blocks,
    ]:
        email, phone = _safe_extract(src, soup)

        emails.update(email)
        phones.update(phone)

    return emails, phones
