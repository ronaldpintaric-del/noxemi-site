#!/usr/bin/env python3
"""Generate SEO-safe static Noxemi locales from the Croatian published pages."""

from __future__ import annotations

import copy
import html as html_std
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from lxml import etree, html


ROOT = Path(__file__).resolve().parents[1]
BASE_LOCALE = "hr"
LOCALES = {
    "en": "English",
    "hr": "Hrvatski",
    "es": "Español",
    "de": "Deutsch",
    "fr": "Français",
    "bs": "Bosanski",
    "sr-Latn": "Srpski (latinica)",
    "sl": "Slovenščina",
    "it": "Italiano",
    "pt-BR": "Português (Brasil)",
    "pl": "Polski",
}
TRANSLATE_CODES = {"pt-BR": "pt", "sr-Latn": "bs"}
PAGES = [
    Path("index.html"),
    Path("privacy/index.html"),
    Path("cookies/index.html"),
    Path("terms/index.html"),
    Path("delete-account/index.html"),
    Path("security/index.html"),
    Path("accessibility/index.html"),
    Path("support/index.html"),
    Path("ai-transparency/index.html"),
    Path("account/reset-password/index.html"),
    Path("account/verify-email/index.html"),
    Path("404.html"),
]
APP_STORE = "https://apps.apple.com/app/noxemi/id6796007731"
PLAY_STORE = "https://play.google.com/store/apps/details?id=com.ronis.dreamcatcher"
TEXT_ATTRS = ("aria-label", "title", "placeholder", "alt")
META_ATTRS = (
    ("name", "description"),
    ("property", "og:title"),
    ("property", "og:description"),
    ("property", "og:image:alt"),
    ("name", "twitter:title"),
    ("name", "twitter:description"),
)
SKIP_TAGS = {"script", "style", "noscript", "code", "pre"}
PROTECTED = {
    "Noxemi", "Ronis", "Ronis d.o.o.", "App Store", "Google Play", "Jyotish", "AI",
    "OIB", "MBS", "HTTPS", "TLS", "DPIA", "DPA/TIA/SCC", "WCAG 2.2 AA",
    "VoiceOver/TalkBack", "Dynamic Type", "Cloudflare", "GDPR", "EU AI Act",
}
SERBIAN_LATIN_REPLACEMENTS = {
    "mjeseca": "meseca", "mjesecu": "mesecu", "mjeseci": "meseci", "mjesec": "mesec",
    "sljedeć": "sledeć", "uvijek": "uvek", "tjedna": "nedelje", "tjedan": "nedelja",
    "tjedno": "nedeljno", "siječnja": "januara", "siječanj": "januar",
    "veljače": "februara", "veljača": "februar", "ožujka": "marta", "ožujak": "mart",
    "travanj": "april", "svibanj": "maj", "lipanj": "jun", "srpanj": "jul",
    "kolovoz": "avgust", "rujan": "septembar", "listopad": "oktobar",
    "studeni": "novembar", "prosinac": "decembar",
}
POLISH_SECURITY = {
    "Preskoči na glavni sadržaj": "Przejdź do głównej treści", "Kako radi": "Jak to działa", "Planovi": "Plany", "Naš pristup": "Nasze podejście", "Podrška": "Wsparcie",
    "Sigurnost": "Bezpieczeństwo", "Privatno mora biti provjerljivo.": "Prywatność musi być weryfikowalna.",
    "Ova stranica opisuje sigurnosni cilj i uvjete za izdavanje. Ne tvrdi da je sustav prije lansiranja certificiran niti da je bilo koja tehnička zaštita apsolutna.": "Ta strona opisuje cel bezpieczeństwa oraz warunki publikacji. Nie twierdzi, że system został certyfikowany przed premierą ani że jakiekolwiek zabezpieczenie techniczne jest absolutne.",
    "Zadnja izmjena:": "Ostatnia aktualizacja:", "27. srpnja 2026.": "27 lipca 2026 r.", "Ukratko": "W skrócie",
    "Ovaj dokument koristi slojeviti prikaz: najvažnije informacije su na početku, a detalji u nastavku.": "Ten dokument ma warstwową strukturę: najważniejsze informacje znajdują się na początku, a szczegóły dalej.", "Idi na dokument": "Przejdź do dokumentu",
    "1. Načela": "1. Zasady", "minimalan pristup i odvojena razvojna, testna i produkcijska okruženja;": "minimalny dostęp oraz oddzielone środowiska programistyczne, testowe i produkcyjne;", "HTTPS u prijenosu i enkripcija osjetljivih tajni;": "HTTPS w transmisji i szyfrowanie wrażliwych sekretów;", "sigurna pohrana mobilnih autentikacijskih tokena;": "bezpieczne przechowywanie tokenów uwierzytelniających aplikacji mobilnej;", "zaštita računa, uređaja i IP adrese od zlouporabe;": "ochrona konta, urządzenia i adresu IP przed nadużyciami;", "verzionirana AI pravila, upute modelu i korpus;": "wersjonowane zasady AI, instrukcje modelu i korpus;", "sigurnosni odgovor koji ne ovisi o uspjehu interpretacijskog AI-ja;": "odpowiedź bezpieczeństwa niezależna od powodzenia interpretacyjnej AI;", "sigurnosna kopija, obnova i brisanje testirani kao jedan životni ciklus.": "kopia zapasowa, odtwarzanie i usuwanie przetestowane jako jeden cykl życia.",
    "2. Sigurno brisanje": "2. Bezpieczne usuwanie", "Brisanje nije samo uklanjanje retka iz baze. Projektirani postupak označava zapis kao obrisan, zaustavlja aktivne workere, uklanja analize i prolazi kroz ograničeni ciklus sigurnosnih kopija. Glasovni unos i objektna pohrana audija nisu aktivni u prvoj beta verziji.": "Usuwanie to nie tylko usunięcie wiersza z bazy danych. Zaprojektowany proces oznacza rekord jako usunięty, zatrzymuje aktywne workery, usuwa analizy i przechodzi przez ograniczony cykl kopii zapasowych. Wprowadzanie głosowe i przechowywanie obiektowe audio nie są aktywne w pierwszej wersji beta.",
    "3. Kontrola AI troška": "3. Kontrola kosztów AI", "Svaki AI run dobiva atomski rezerviran usage događaj, idempotency ključ, čvrsti limit ulaza i izlaza te stvarno evidentirane tokene ili procijenjeni trošak. Brisanje sna ne vraća potrošeni kredit, a neuspjela obrada vanjskog pružatelja vraća ga.": "Każde uruchomienie AI otrzymuje atomowo zarezerwowane zdarzenie użycia, klucz idempotencji, twardy limit wejścia i wyjścia oraz faktycznie zarejestrowane tokeny lub szacowany koszt. Usunięcie snu nie zwraca wykorzystanego kredytu, a nieudane przetwarzanie przez zewnętrznego dostawcę go zwraca.",
    "4. Prijava ranjivosti": "4. Zgłaszanie podatności", "Prije javnog lansiranja objavit ćemo zaseban security kontakt i coordinated disclosure pravila. Do tada koristi": "Przed publiczną premierą opublikujemy osobny kontakt ds. bezpieczeństwa i zasady coordinated disclosure. Do tego czasu skorzystaj z", "službeni Ronis kontakt": "oficjalnego kontaktu Ronis", "i u naslovu navedi “Noxemi security”. Ne šalji stvarne sadržaje snova, lozinke ni tuđe osobne podatke.": "i w temacie wpisz „Noxemi security”. Nie wysyłaj rzeczywistych treści snów, haseł ani danych osobowych innych osób.",
    "5. Release gate": "5. Warunki wydania", "Javna aplikacija neće biti odobrena dok nisu potvrđeni:": "Publiczna aplikacja nie zostanie zatwierdzona, dopóki nie zostaną potwierdzone:", "izolirana baza/Redis i produkcijski TLS;": "odizolowana baza danych/Redis i produkcyjny TLS;", "migracije i DB/Redis integracijski testovi u izoliranom okruženju;": "migracje oraz testy integracyjne DB/Redis w odizolowanym środowisku;", "stvarni OpenAI tekstualni sigurnosni i troškovni testovi;": "rzeczywiste testy bezpieczeństwa i kosztów tekstowej usługi OpenAI;", "dokaz da su kupnja, voice UI, audio dozvole i transkripcija isključeni;": "dowód, że zakupy, interfejs głosowy, uprawnienia audio i transkrypcja są wyłączone;", "biometrijski E2E testovi na fizičkim uređajima;": "biometryczne testy E2E na fizycznych urządzeniach;", "DPIA, DPA/TIA/SCC i pravni pregled.": "DPIA, DPA/TIA/SCC oraz przegląd prawny.",
    "Privatni dnevnik snova i refleksija.": "Prywatny dziennik snów i refleksji.", "Nije medicinski ni terapijski proizvod.": "Nie jest produktem medycznym ani terapeutycznym.", "Proizvod": "Produkt", "AI transparentnost": "Transparentność AI", "Pravno": "Informacje prawne", "Privatnost": "Prywatność", "Kolačići": "Pliki cookie", "Uvjeti korištenja": "Warunki korzystania", "Brisanje računa": "Usuwanie konta", "Pristupačnost": "Dostępność", "Izdavač weba · planirani pružatelj": "Wydawca strony · planowany usługodawca", "40000 Čakovec, Hrvatska": "40000 Čakovec, Chorwacja", "Kontakt Ronis": "Kontakt Ronis", "© 2026 Ronis d.o.o. Sva prava pridržana.": "© 2026 Ronis d.o.o. Wszelkie prawa zastrzeżone.", "noxemi.com · Web obavijesti vrijede od 2026-07-27 · App uvjeti su nacrt prije lansiranja": "noxemi.com · Informacje na stronie obowiązują od 2026-07-27 · warunki aplikacji są wersją roboczą przed premierą",
}

CSS = """
.noxemi-language { position: relative; z-index: 6; margin-left: auto; }
.noxemi-language summary { list-style: none; display: inline-flex; min-height: 42px; align-items: center; gap: .48rem; padding: .55rem .72rem; border: 1px solid rgba(255,255,255,.17); border-radius: 999px; color: inherit; cursor: pointer; font: inherit; }
.noxemi-language summary::-webkit-details-marker { display: none; }
.noxemi-language summary::after { content: "⌄"; color: #b6b3d4; font-size: .95rem; }
.noxemi-language[open] summary { border-color: rgba(184,155,255,.7); background: rgba(255,255,255,.06); }
.noxemi-language-menu { position: absolute; right: 0; top: calc(100% + .55rem); width: min(19rem, calc(100vw - 2rem)); max-height: min(27rem, 70vh); overflow: auto; margin: 0; padding: .45rem; list-style: none; border: 1px solid rgba(255,255,255,.14); border-radius: 1rem; background: #111124; box-shadow: 0 1.4rem 4rem rgba(0,0,0,.42); }
.noxemi-language-menu a { display: flex; align-items: baseline; gap: .65rem; padding: .68rem .72rem; border-radius: .68rem; color: #f5f3ff; text-decoration: none; }
.noxemi-language-menu a:hover, .noxemi-language-menu a:focus-visible, .noxemi-language-menu a[aria-current="true"] { background: rgba(184,155,255,.18); outline: none; }
.noxemi-language-code { min-width: 3.5rem; color: #bcb7dc; font-size: .82rem; font-weight: 700; letter-spacing: .06em; }
.noxemi-language-floating { position: fixed; top: 1rem; right: 1rem; margin: 0; }
@media (max-width: 720px) { .header-inner { flex-wrap: wrap; } .noxemi-language { order: 3; width: 100%; margin: .15rem 0 0; } .noxemi-language summary { width: 100%; justify-content: space-between; } .noxemi-language-menu { left: 0; right: auto; width: 100%; } }
""".strip() + "\n"

JS = """
(() => {
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || link.target || link.hasAttribute('download') || event.defaultPrevented) return;
    const target = new URL(link.href, location.href);
    if (target.origin !== location.origin || !target.pathname.startsWith('/')) return;
    event.preventDefault();
    location.assign(target.href);
  }, true);
})();
""".strip() + "\n"


def route_for(page: Path) -> str:
    if page.name == "404.html":
        return "/404.html"
    value = page.as_posix()
    return "/" if value == "index.html" else "/" + value.removesuffix("index.html")


def localized_path(page: Path, locale: str) -> Path:
    if locale == BASE_LOCALE:
        return page
    if page.name == "404.html":
        return Path(locale) / page
    return Path(locale) / page


def locale_route(route: str, locale: str) -> str:
    if locale == BASE_LOCALE:
        return route
    return f"/{locale}{route}"


def page_url(page: Path, locale: str) -> str:
    return f"https://noxemi.com{locale_route(route_for(page), locale)}"


def is_skippable(value: str) -> bool:
    stripped = value.strip()
    if not stripped or stripped in PROTECTED:
        return True
    if stripped.startswith(("http://", "https://", "mailto:", "tel:")):
        return True
    if not re.search(r"[A-Za-zÀ-ž]", stripped):
        return True
    return False


def update_published_copy(doc: etree._Element) -> None:
    replacements = {
        "Besplatna 18+ beta u pripremi": "Noxemi je dostupan sada",
        "Uskoro u zatvorenoj beti": "Dostupno sada",
        "App Store i Google Play poveznice aktivirat ćemo tek kada završe sigurnosni, stručni i produkcijski testovi.": "Preuzmi Noxemi na App Storeu ili Google Playu.",
        "Kada stižu App Store i Google Play?": "Gdje mogu preuzeti Noxemi?",
        "Tek nakon zatvorene bete, stručne sigurnosne provjere i dovršetka produkcijske infrastrukture. Ne želimo požuriti proizvod kojem povjeravaš intiman sadržaj.": "Noxemi je dostupan na App Storeu i Google Playu.",
        "Uskoro na": "Preuzmi na",
    }
    for node in doc.xpath("//body//text()[normalize-space()]"):
        if node.strip() in replacements:
            parent = node.getparent()
            if parent is not None:
                if parent.text == node:
                    parent.text = node.replace(node.strip(), replacements[node.strip()])
                else:
                    parent.tail = node.replace(node.strip(), replacements[node.strip()])
    for badge in doc.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), ' store-badge ')]"):
        text = " ".join(badge.itertext())
        if "App Store" in text:
            badge.tag = "a"
            badge.set("href", APP_STORE)
            badge.attrib.pop("aria-disabled", None)
        elif "Google Play" in text:
            badge.tag = "a"
            badge.set("href", PLAY_STORE)
            badge.attrib.pop("aria-disabled", None)


def text_slots(doc: etree._Element) -> list[tuple[etree._Element, str, str]]:
    slots: list[tuple[etree._Element, str, str]] = []
    for el in doc.iter():
        if not isinstance(el.tag, str) or el.tag.lower() in SKIP_TAGS:
            continue
        if el.text and not is_skippable(el.text):
            slots.append((el, "text", el.text))
        for attr in TEXT_ATTRS:
            if el.get(attr) and not is_skippable(el.get(attr)):
                slots.append((el, attr, el.get(attr)))
        if el.tail and el.getparent() is not None and isinstance(el.getparent().tag, str) and el.getparent().tag.lower() not in SKIP_TAGS and not is_skippable(el.tail):
            slots.append((el, "tail", el.tail))
    for attr_name, attr_value in META_ATTRS:
        for meta in doc.xpath(f"//meta[@{attr_name}='{attr_value}']"):
            content = meta.get("content")
            if content and not is_skippable(content):
                slots.append((meta, "content", content))
    title = doc.find(".//title")
    if title is not None and title.text and not is_skippable(title.text):
        slots.append((title, "text", title.text))
    return slots


def call_translate(source_html: str, target: str) -> str:
    params = urllib.parse.urlencode({"client": "gtx", "sl": "hr", "tl": target, "dt": "t", "q": source_html})
    request = urllib.request.Request(
        f"https://translate.googleapis.com/translate_a/single?{params}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return "".join(piece[0] for piece in payload[0] if piece and piece[0])
        except Exception as error:  # fail-fast after three bounded attempts
            last_error = error
            time.sleep(1 + attempt)
    raise RuntimeError(f"Translation request failed after 3 attempts: {last_error}")


def translate_slots(slots: list[tuple[etree._Element, str, str]], locale: str, workers: int = 3) -> None:
    target = TRANSLATE_CODES.get(locale, locale)
    groups: list[list[tuple[int, tuple[etree._Element, str, str]]]] = []
    group: list[tuple[int, tuple[etree._Element, str, str]]] = []
    size = 0
    for index, slot in enumerate(slots):
        length = len(slot[2]) + 36
        if group and size + length > 1200:
            groups.append(group)
            group, size = [], 0
        group.append((index, slot))
        size += length
    if group:
        groups.append(group)

    def translate_group(entries: list[tuple[int, tuple[etree._Element, str, str]]]) -> dict[int, str]:
        whitespace: dict[int, tuple[str, str]] = {}
        parts: list[str] = []
        for index, (_, _, value) in entries:
            leading = value[: len(value) - len(value.lstrip())]
            trailing = value[len(value.rstrip()) :]
            whitespace[index] = (leading, trailing)
            parts.append(f"[[[NX{index}]]]{html_std.escape(value.strip(), quote=False)}")
        source = "\n".join(parts)
        translated = call_translate(source, target)
        matches = list(re.finditer(r"\[\[\[NX(\d+)\]\]\](.*?)(?=\[\[\[NX\d+\]\]\]|\Z)", translated, flags=re.S))
        values = {
            int(match.group(1)): whitespace[int(match.group(1))][0] + html_std.unescape(match.group(2).strip()) + whitespace[int(match.group(1))][1]
            for match in matches
        }
        expected = {index for index, _ in entries}
        if values.keys() != expected:
            raise RuntimeError(f"Translation response lost protected markup for {locale}.")
        return values

    translated_values: dict[int, str] = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(translate_group, group): group for group in groups}
        for future in as_completed(futures):
            translated_values.update(future.result())
    for index, (el, field, _) in enumerate(slots):
        value = translated_values[index]
        if locale == "sr-Latn":
            for croatian, serbian in SERBIAN_LATIN_REPLACEMENTS.items():
                value = value.replace(croatian, serbian)
        setattr(el, field, value)


def apply_manual_polish_security(doc: etree._Element) -> None:
    for node in doc.xpath("//body//text()[normalize-space()]"):
        source = node.strip()
        if source not in POLISH_SECURITY:
            continue
        parent = node.getparent()
        replacement = node.replace(source, POLISH_SECURITY[source])
        if parent.text == node:
            parent.text = replacement
        else:
            parent.tail = replacement
    title = doc.find(".//title")
    if title is not None:
        title.text = "Bezpieczeństwo · Noxemi"
    descriptions = "Jak Noxemi chroni dane, dostęp, usuwanie i bezpieczeństwo AI."
    for node in doc.xpath("//meta[@name='description'] | //meta[@property='og:description'] | //meta[@name='twitter:description']"):
        node.set("content", descriptions)
    for node in doc.xpath("//meta[@property='og:title'] | //meta[@name='twitter:title']"):
        node.set("content", "Bezpieczeństwo")


def rewrite_internal_links(doc: etree._Element, locale: str) -> None:
    for element in doc.xpath("//*[@href]"):
        href = element.get("href")
        if not href or not href.startswith("/") or href.startswith("//"):
            continue
        anchor = ""
        if "#" in href:
            href, anchor = href.split("#", 1)
            anchor = "#" + anchor
        normalized = href.rstrip("/")
        if normalized == "":
            route = "/"
        elif normalized in {"/privacy", "/cookies", "/terms", "/delete-account", "/security", "/accessibility", "/support", "/ai-transparency", "/account/reset-password", "/account/verify-email"}:
            route = normalized + "/"
        else:
            continue
        element.set("href", locale_route(route, locale) + anchor)


def add_head_metadata(doc: etree._Element, page: Path, locale: str) -> None:
    head = doc.find(".//head")
    for node in head.xpath("./link[@rel='alternate' and @hreflang]"):
        head.remove(node)
    for key in LOCALES:
        link = etree.Element("link", rel="alternate", hreflang=key, href=page_url(page, key))
        head.append(link)
    head.append(etree.Element("link", rel="alternate", hreflang="x-default", href=page_url(page, "en")))
    canonical = head.xpath("./link[@rel='canonical']")
    if canonical:
        canonical[0].set("href", page_url(page, locale))
    else:
        head.append(etree.Element("link", rel="canonical", href=page_url(page, locale)))
    for node in head.xpath("./link[@href='/assets/noxemi-locales.css'] | ./script[@src='/assets/noxemi-locales.js']"):
        head.remove(node)
    head.append(etree.Element("link", rel="stylesheet", href="/assets/noxemi-locales.css"))
    head.append(etree.Element("script", src="/assets/noxemi-locales.js"))


def add_language_selector(doc: etree._Element, page: Path, locale: str) -> None:
    for existing in doc.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), ' noxemi-language ')]"):
        existing.getparent().remove(existing)
    headers = doc.xpath("//header//*[contains(concat(' ', normalize-space(@class), ' '), ' header-inner ')]")
    selector = etree.Element("details", {"class": "noxemi-language"})
    summary = etree.SubElement(selector, "summary", {"aria-label": "Language"})
    summary.text = f"{locale.upper()} · {LOCALES[locale]}"
    menu = etree.SubElement(selector, "ul", {"class": "noxemi-language-menu"})
    for code, label in LOCALES.items():
        item = etree.SubElement(menu, "li")
        link = etree.SubElement(item, "a", href=locale_route(route_for(page), code))
        if code == locale:
            link.set("aria-current", "true")
        code_span = etree.SubElement(link, "span", {"class": "noxemi-language-code"})
        code_span.text = code.upper()
        label_span = etree.SubElement(link, "span")
        label_span.text = label
    if headers:
        headers[0].append(selector)
    else:
        selector.set("class", "noxemi-language noxemi-language-floating")
        body = doc.find(".//body")
        if body is not None:
            body.insert(0, selector)


def strip_locale_ui(doc: etree._Element) -> None:
    for existing in doc.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), ' noxemi-language ')]"):
        existing.getparent().remove(existing)
    for node in doc.xpath("//link[@href='/assets/noxemi-locales.css'] | //script[@src='/assets/noxemi-locales.js']"):
        node.getparent().remove(node)


def write_document(doc: etree._Element, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    result = html.tostring(doc, encoding="unicode", method="html", doctype="<!DOCTYPE html>")
    output.write_text(result, encoding="utf-8")


def generate_sitemap() -> None:
    urls = [page_url(page, locale) for page in PAGES if page.name != "404.html" for locale in LOCALES]
    payload = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    payload.extend(f"  <url><loc>{url}</loc></url>" for url in urls)
    payload.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(payload) + "\n", encoding="utf-8")


def main() -> int:
    (ROOT / "assets/noxemi-locales.css").write_text(CSS, encoding="utf-8")
    (ROOT / "assets/noxemi-locales.js").write_text(JS, encoding="utf-8")
    force = "--force" in sys.argv[1:]
    ui_only = "--ui-only" in sys.argv[1:]
    requested_pages = [Path(argument) for argument in sys.argv[1:] if argument not in {"--force", "--ui-only"}]
    pages = requested_pages or PAGES
    unknown = [page for page in pages if page not in PAGES]
    if unknown:
        raise ValueError(f"Unknown page path: {', '.join(map(str, unknown))}")

    originals: dict[Path, etree._Element] = {}
    for page in pages:
        source = ROOT / page
        if not source.exists():
            raise FileNotFoundError(source)
        original = html.parse(str(source)).getroot()
        strip_locale_ui(original)
        update_published_copy(original)
        originals[page] = original
        base = copy.deepcopy(original)
        base.set("lang", BASE_LOCALE)
        rewrite_internal_links(base, BASE_LOCALE)
        add_head_metadata(base, page, BASE_LOCALE)
        add_language_selector(base, page, BASE_LOCALE)
        write_document(base, ROOT / localized_path(page, BASE_LOCALE))

    def build_locale(page: Path, locale: str) -> tuple[Path, str]:
        output = ROOT / localized_path(page, locale)
        if output.exists() and not force:
            return page, locale
        if ui_only and output.exists():
            doc = html.parse(str(output)).getroot()
            strip_locale_ui(doc)
            doc.set("lang", locale)
            add_head_metadata(doc, page, locale)
            add_language_selector(doc, page, locale)
            write_document(doc, output)
            return page, locale
        doc = copy.deepcopy(originals[page])
        doc.set("lang", locale)
        if locale == "pl" and page == Path("security/index.html"):
            apply_manual_polish_security(doc)
        else:
            translate_slots(text_slots(doc), locale)
        rewrite_internal_links(doc, locale)
        add_head_metadata(doc, page, locale)
        add_language_selector(doc, page, locale)
        write_document(doc, output)
        return page, locale

    tasks = [(page, locale) for page in pages for locale in LOCALES if locale != BASE_LOCALE]
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(build_locale, page, locale) for page, locale in tasks]
        for future in as_completed(futures):
            page, locale = future.result()
            print(f"generated {locale} {page}", flush=True)
    if not requested_pages:
        generate_sitemap()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
