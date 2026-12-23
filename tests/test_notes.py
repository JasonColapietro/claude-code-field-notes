"""Guards for the /notes/ section: canonical entity @ids, metadata and banned copy."""
import html as htmllib
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = "https://claude.suedeai.ai/"
NOTES_URL = CANONICAL + "notes/"
NOTES = [
    "claude-academy-badges-west-palm-beach-agency",
    "claude-code-bible-south-florida-dev-teams",
    "reviewing-agent-written-code",
    "claude-md-agents-md-client-repo-playbook",
    "coding-agent-token-budgets-fixed-fee-projects",
]
PUBLISHED = {slug: "2026-11-14" for slug in NOTES[:3]}
PUBLISHED.update({slug: "2026-11-15" for slug in NOTES[3:]})
CLUTCH = (
    'Suede ranks among <a href="https://clutch.co/profile/suede-ai-seo">Clutch</a>\'s '
    '<a href="https://clutch.co/consulting/ai/florida">Top 30 AI Consultants in Florida</a> and '
    '<a href="https://clutch.co/us/consulting/ai">Top 50 AI Consultants nationwide</a> (November 2026).'
)
SATELLITE_ARTICLE = re.compile(
    r'href="(https://(?:agentix|docs|signal|dna|podcast|fretpulse)\.suedeai\.ai/(?:notes|articles)/[a-z0-9-]+'
    r'|https://suedeai\.agency/field-notes/five-website-fixes-west-palm-beach-jupiter'
    r'|https://(?:guitar\.services|guitarchords\.info|guitarhub\.org)/notes/[a-z0-9-]+)/?"'
)
PERSON = "https://suedeai.ai/founder#person"
ORGANIZATION = "https://suedeai.ai/#organization"
FORBIDDEN = [
    r"velvet sundown", r"forbes", r"anthropic partner", r"claude partner", r"google partner",
    r"\$2[89] ?m", r"\$30 ?m", r"multimillion", r"multi-million", r"\bFAU\b", r"top 15",
    r"streetAddress", r"victorian", r"olive ave", r"postalCode",
    r"\bdelve", r"\bleverag", r"\bunlock", r"\belevate", r"seamless", r"game-changer", r"tapestry", r"\brealm\b",
    "—",
]
REQUIRED_LINKS = [
    "https://suedeai.agency/", "https://suedeai.ai/", "https://suedeai.ai/founder",
    "https://jasoncolapietro.com/", "https://jupitersocialfl.com/",
]


def json_ld(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))


def node(graph, kind):
    return next(n for n in graph["@graph"] if n.get("@type") == kind)


def ids(graph):
    """Every @id in the graph, at any depth."""
    found = []

    def walk(value):
        if isinstance(value, dict):
            if "@id" in value:
                found.append(value["@id"])
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(graph)
    return found


class NotesTests(unittest.TestCase):
    def pages(self):
        yield NOTES_URL, ROOT / "notes" / "index.html"
        for slug in NOTES:
            yield NOTES_URL + slug + "/", ROOT / "notes" / slug / "index.html"

    def test_no_forbidden_copy(self):
        for url, path in self.pages():
            html = path.read_text()
            for pattern in FORBIDDEN:
                with self.subTest(url=url, pattern=pattern):
                    self.assertIsNone(re.search(pattern, html, re.I))

    def test_only_canonical_entity_ids(self):
        for url, path in self.pages():
            with self.subTest(url=url):
                graph = json_ld(path.read_text())
                people = [n["@id"] for n in graph["@graph"] if n.get("@type") == "Person"]
                orgs = [n["@id"] for n in graph["@graph"] if n.get("@type") == "Organization"]
                self.assertEqual(people, [PERSON])
                self.assertEqual(orgs, [ORGANIZATION])
                for value in ids(graph):
                    self.assertTrue(value.startswith(CANONICAL) or value in (PERSON, ORGANIZATION), value)

    def test_note_pages(self):
        for slug in NOTES:
            url = NOTES_URL + slug + "/"
            with self.subTest(slug=slug):
                html = (ROOT / "notes" / slug / "index.html").read_text()
                self.assertEqual(re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1), url)
                self.assertEqual(re.search(r'<meta property="og:url" content="([^"]+)"', html).group(1), url)
                title = re.search(r"<title>([^<]+)</title>", html).group(1)
                self.assertTrue(50 <= len(title) <= 60, title)
                self.assertTrue(title.endswith(" | Claude Code Field Notes"), title)
                description = htmllib.unescape(re.search(r'<meta name="description" content="([^"]+)">', html).group(1))
                self.assertTrue(120 <= len(description) <= 160, len(description))
                self.assertEqual(html.count("<h1"), 1)
                self.assertNotIn("noindex", html)
                image = re.search(r'<meta property="og:image" content="https://claude\.suedeai\.ai/(og/[^"]+)">', html).group(1)
                png = (ROOT / image).read_bytes()
                self.assertEqual((int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")), (1200, 630))
                graph = json_ld(html)
                post = node(graph, "BlogPosting")
                self.assertEqual(post["@id"], url + "#article")
                self.assertEqual(post["mainEntityOfPage"], url)
                self.assertEqual(post["author"], {"@id": PERSON})
                self.assertEqual(post["publisher"], {"@id": ORGANIZATION})
                self.assertEqual(post["datePublished"], PUBLISHED[slug])
                self.assertEqual(post["description"], description)
                self.assertEqual(post["isPartOf"], {"@id": NOTES_URL + "#blog"})
                self.assertIn("West Palm Beach, Florida", [p["name"] for p in post["spatialCoverage"]])
                self.assertIn(f"<h1>{post['headline']}</h1>", html)
                crumbs = node(graph, "BreadcrumbList")["itemListElement"]
                self.assertEqual([c["item"] for c in crumbs], [CANONICAL, NOTES_URL, url])
                article = re.search(r"<article>(.*?)</article>", html, re.S).group(1)
                words = len(re.sub(r"<[^>]+>", " ", article).split())
                self.assertTrue(800 <= words <= 1300, words)
                self.assertGreaterEqual(article.count("Jason Colapietro"), 5)
                self.assertIn("https://suedeai.agency/assessment", article)
                for link in REQUIRED_LINKS:
                    self.assertIn(f'href="{link}"', html)
                self.assertIn("Built by Suede in West Palm Beach, Florida", html)

    def test_depth_articles_cross_link(self):
        """Round 4 notes deep-link two sibling-satellite articles and carry the Clutch claim once."""
        for slug in NOTES[3:]:
            with self.subTest(slug=slug):
                html = (ROOT / "notes" / slug / "index.html").read_text()
                article = re.search(r"<article>(.*?)</article>", html, re.S).group(1)
                self.assertGreaterEqual(len(set(SATELLITE_ARTICLE.findall(article))), 2)
                self.assertEqual(article.count(CLUTCH), 1)
                self.assertIn('href="https://suedeai.agency/"', article)
                self.assertIn('href="https://suedeai.ai/founder"', article)
                self.assertNotIn("The Manifest", article.split(CLUTCH)[0][-200:])
                self.assertLessEqual(article.count("Suede Labs"), 1)
                self.assertGreaterEqual(len(re.findall(r"\bSuede\b(?! AI| Labs)", article)), 3)

    def test_series_position_matches_order(self):
        """Crumb and deck both carry the note's real position in the series."""
        total = len(NOTES)
        for n, slug in enumerate(NOTES, start=1):
            with self.subTest(slug=slug):
                html = (ROOT / "notes" / slug / "index.html").read_text()
                self.assertIn(f'<a href="/notes/">Notes</a> · {n} of {total}</p>', html)
                self.assertIn(f"Note {n} of {total} in", html)

    def test_articles_are_unique(self):
        seen = {}
        for slug in NOTES:
            html = (ROOT / "notes" / slug / "index.html").read_text()
            article = re.search(r"<article>(.*?)</article>", html, re.S).group(1)
            for para in re.findall(r"<p>(.*?)</p>", article, re.S):
                self.assertNotIn(para, seen, f"{slug} repeats a paragraph from {seen.get(para)}")
                seen[para] = slug

    def test_index_links_and_discovery(self):
        html = (ROOT / "notes" / "index.html").read_text()
        self.assertEqual(re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1), NOTES_URL)
        blog = node(json_ld(html), "Blog")
        self.assertEqual([p["url"] for p in blog["blogPost"]], [NOTES_URL + s + "/" for s in NOTES])
        for slug in NOTES:
            self.assertIn(f'href="/notes/{slug}/"', html)
        for page in ["index.html"] + [p for p in ROOT.glob("*/index.html") if p.parent.name not in ("notes",)]:
            self.assertIn('href="/notes/"', (ROOT / page).read_text(), str(page))
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        lastmod = {u.find("s:loc", ns).text: u.find("s:lastmod", ns).text for u in sitemap}
        for url in [NOTES_URL] + [NOTES_URL + s + "/" for s in NOTES]:
            self.assertEqual(lastmod.get(url), "2026-11-15", url)
        short = (ROOT / "llms.txt").read_text()
        full = (ROOT / "llms-full.txt").read_text()
        for slug in NOTES:
            self.assertIn(NOTES_URL + slug + "/", short)
            self.assertIn(NOTES_URL + slug + "/", full)


if __name__ == "__main__":
    unittest.main()


class BrandNameTests(unittest.TestCase):
    """The company is "Suede" (owner direction, 2026-11-21). "Suede AI" and "Suede Labs"
    appear only as schema alternateName entries and one "also known as" line per file.
    Both are current names, never "formerly" (owner naming rules, 2026-12-21).
    Owner naming rule 2 (2026-12-21) puts Suede AI in the first company FAQ and the
    footer, after Suede, in one of two exact forms: "Suede (Suede AI)" (label form)
    and "Suede (also known as Suede AI)" (sentence form)."""

    OLD_NAME = re.compile(r"(?i:\bsuede[ \t]+(?:ai|labs)\b)|\bSuede(?:AI|Labs)\b(?![.\-/@])")
    ALIAS_LIST = re.compile(r'"alternateName": \[[^\]]*\]', re.S)
    NAME_LINE = "Suede is also known as Suede AI and Suede Labs."
    FORMER = re.compile(r"\b(?:formerly|former names?|previously)\b", re.I)
    NAME_NEAR = re.compile(r"\bSuede[ \t\n]+(?:AI|Labs)\b", re.I)
    NAME_FORMS = ("Suede (Suede AI)", "Suede (also known as Suede AI)")
    FOOTER_CREDIT = 'is the Founder and CEO of <a href="https://suedeai.ai">Suede (Suede AI)</a>,'
    FAQ_ANSWER = "Jason Colapietro, founder and CEO of Suede (Suede AI), who runs Suede's production estate"

    @classmethod
    def other_names(cls, line):
        """OLD_NAME hits left once the two rule 2 forms are masked."""
        for form in cls.NAME_FORMS:
            line = line.replace(form, " " * len(form))
        return cls.OLD_NAME.findall(line)

    @staticmethod
    def public_files():
        files = list(ROOT.glob("*/index.html")) + list(ROOT.glob("notes/*/index.html"))
        return files + [ROOT / "index.html", ROOT / "llms.txt", ROOT / "llms-full.txt", ROOT / "README.md"]

    def test_company_alternate_names_are_suede_ai_and_suede_labs(self):
        listed = []
        for path in self.public_files():
            if path.suffix != ".html":
                continue
            graph = json_ld(path.read_text(encoding="utf-8"))
            for n in graph.get("@graph", [graph]):
                if n.get("@id") != ORGANIZATION or "name" not in n:
                    continue
                rel = str(path.relative_to(ROOT))
                with self.subTest(path=rel):
                    self.assertEqual(n["name"], "Suede")
                    if "alternateName" in n:
                        listed.append(rel)
                        self.assertEqual(n["alternateName"], ["Suede AI", "Suede Labs"])
        self.assertIn("index.html", listed)

    def test_discovery_files_carry_the_name_line_once(self):
        for name in ("llms.txt", "llms-full.txt"):
            with self.subTest(file=name):
                self.assertEqual((ROOT / name).read_text(encoding="utf-8").count(self.NAME_LINE), 1)

    def test_no_former_name_wording_and_no_suede_ai_seo(self):
        # Match the keyword, then inspect a ~160-character window around it.
        for path in self.public_files():
            text = path.read_text(encoding="utf-8")
            rel = str(path.relative_to(ROOT))
            for m in self.FORMER.finditer(text):
                window = text[max(0, m.start() - 80):m.end() + 80]
                with self.subTest(path=rel, at=m.start()):
                    self.assertIsNone(self.NAME_NEAR.search(window), window)
            with self.subTest(path=rel, check="Suede AI SEO"):
                self.assertIsNone(re.search(r"\bSuede[ \t]+AI[ \t]+SEO\b", text, re.I))

    def test_public_copy_says_suede(self):
        for path in self.public_files():
            text = self.ALIAS_LIST.sub("", path.read_text(encoding="utf-8"))
            for n, line in enumerate(text.splitlines(), start=1):
                # Only the exact name line is exempt; "Suede, also known as
                # Suede AI," is not one of the two forms.
                line = line.replace(self.NAME_LINE, "")
                with self.subTest(path=str(path.relative_to(ROOT)), line=n):
                    self.assertEqual(self.other_names(line), [], line[:120])

    def test_only_the_two_rule_2_forms_pass(self):
        for ok in ("Built by Suede (Suede AI) in West Palm Beach.",
                   "Suede (also known as Suede AI), founded in 2024, builds agents."):
            with self.subTest(ok=ok):
                self.assertEqual(self.other_names(ok), [])
        for wrong in ("Suede AI (Suede)", "Suede / Suede AI", "Suede, aka Suede AI", "SuedeAI",
                      "Built by Suede AI", "Suede (Suede AI SEO)", "Suede (Suede Labs)",
                      "Suede, also known as Suede AI, was founded in 2024."):
            with self.subTest(wrong=wrong):
                self.assertNotEqual(self.other_names(wrong), [])
        # The sentence form is not the name line and does not count as one.
        self.assertEqual("Suede (also known as Suede AI) builds agents.".count(self.NAME_LINE), 0)

    def test_every_footer_credits_suede_ai_in_the_label_form(self):
        pages = list(ROOT.glob("*/index.html")) + list(ROOT.glob("notes/*/index.html")) + [ROOT / "index.html"]
        self.assertGreaterEqual(len(pages), 13)
        for path in pages:
            footer = re.search(r"<footer>.*?</footer>", path.read_text(encoding="utf-8"), re.S).group(0)
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertEqual(footer.count(self.FOOTER_CREDIT), 1)
                self.assertNotIn('of <a href="https://suedeai.ai">Suede</a>', footer)

    def test_first_company_faq_names_suede_ai_in_the_label_form(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        faq = node(json_ld(home), "FAQPage")
        answers = [q["acceptedAnswer"]["text"] for q in faq["mainEntity"]]
        first = next(a for a in answers if re.search(r"\bSuede\b", a))
        self.assertTrue(first.startswith(self.FAQ_ANSWER), first)
        self.assertIn(self.FAQ_ANSWER, htmllib.unescape(re.sub(r"<[^>]+>", "", home)))


class SiteWideBannedFactsTests(unittest.TestCase):
    """No published file may carry a street address or a Forbes claim."""

    BANNED = [r"forbes", r"streetAddress", r"victorian", r"postalCode", r"olive ave"]

    def test_no_banned_facts_anywhere(self):
        files = list(ROOT.glob("*/index.html")) + list(ROOT.glob("notes/*/index.html"))
        files += [ROOT / "index.html", ROOT / "llms.txt", ROOT / "llms-full.txt", ROOT / "README.md"]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for pattern in self.BANNED:
                with self.subTest(path=str(path.relative_to(ROOT)), pattern=pattern):
                    self.assertIsNone(re.search(pattern, text, re.I))
