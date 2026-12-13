"""Dependency-free crawler discovery checks; run with unittest discovery."""
import functools
import http.server
import json
from pathlib import Path
import re
import subprocess
import threading
import unittest
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = "https://claude.suedeai.ai/"
LESSONS = [
    "clean-build-is-not-proof",
    "empty-environment-variables",
    "money-path-defaults-fail-closed",
    "deploy-conventions-are-attack-surface",
    "registry-vs-process-table",
    "when-documentation-is-silent-measure",
]
LESSON_URLS = [CANONICAL + slug + "/" for slug in LESSONS]
NOTES = [
    "claude-academy-badges-west-palm-beach-agency",
    "claude-code-bible-south-florida-dev-teams",
    "reviewing-agent-written-code",
    "claude-md-agents-md-client-repo-playbook",
    "coding-agent-token-budgets-fixed-fee-projects",
]
NOTE_URLS = [CANONICAL + "notes/"] + [CANONICAL + "notes/" + slug + "/" for slug in NOTES]
PERSON = "https://suedeai.ai/founder#person"
ORGANIZATION = "https://suedeai.ai/#organization"


def json_ld(html):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))


def nodes_of_type(graph, kind):
    return [node for node in graph["@graph"] if node.get("@type") == kind]


class DiscoveryTests(unittest.TestCase):
    def test_marketing_links_match_their_destinations(self):
        for page in [ROOT / "index.html", *(ROOT / "notes").rglob("index.html")]:
            with self.subTest(page=page.relative_to(ROOT)):
                body = page.read_text()
                links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', body)
                self.assertIn(("https://podcast.suedeai.ai/notes", "Suede podcast notes"), links)
                self.assertIn(("https://suedeai.agency/field-notes", "Suede SEO field notes"), links)
                if page == ROOT / "index.html":
                    self.assertIn(("https://suedeai.agency/", "Suede SEO"), links)
                else:
                    self.assertIn(("https://suedeai.agency/audit", "Free GEO audit"), links)
                urls = re.findall(r'href="([^"]+)"', body)
                self.assertNotIn("https://suedeai.ai/seo", urls)
                self.assertNotIn("https://podcast.suedeai.ai/notes/", urls)
                self.assertFalse(any(url.startswith("https://optimize.suedeai.ai/") for url in urls))

    def test_related_resources_link_to_current_skills_and_services(self):
        code = "https://skills.suedeai.ai/skills/suede-code.html"
        workflow = "https://suedeai.agency/workspace/workflows"
        destinations = {
            "clean-build-is-not-proof": [code, "https://suedeai.agency/services/technical-seo"],
            "deploy-conventions-are-attack-surface": ["https://suedeai.agency/services/crawler-analytics"],
            "money-path-defaults-fail-closed": [code, workflow],
            "registry-vs-process-table": [workflow],
            "when-documentation-is-silent-measure": ["https://skills.suedeai.ai/skills/"],
        }
        for slug, urls in destinations.items():
            with self.subTest(slug=slug):
                page = (ROOT / slug / "index.html").read_text()
                related = re.search(r'<section class="related".*?</section>', page, re.S).group()
                hrefs = re.findall(r'href="([^"]+)"', related)
                for url in urls:
                    self.assertIn(url, hrefs)
                if code in urls:
                    self.assertIn(f'href="{code}">Suede Code</a>', related)
                if workflow in urls:
                    description = next(line for line in related.splitlines() if workflow in line)
                    self.assertIn("trigger", description.lower())
                    self.assertIn("review", description.lower())

    def test_machine_guides_keep_the_evidence_links_and_drop_old_marketing_urls(self):
        short = (ROOT / "llms.txt").read_text()
        full = (ROOT / "llms-full.txt").read_text()
        for guide in (short, full):
            self.assertIn("[Suede SEO](https://suedeai.agency/)", guide)
            self.assertIn("[Suede SEO field notes](https://suedeai.agency/field-notes)", guide)
            self.assertNotIn("https://optimize.suedeai.ai/", guide)
            self.assertNotIn("https://suedeai.ai/seo)", guide)
        self.assertIn("https://suedeai.agency/field-notes/five-website-fixes-west-palm-beach-jupiter", full)
        for fragment in ("claude-for-startups", "training-credentials"):
            self.assertIn(f"https://suedeai.ai/seo/evidence#{fragment}", full)

    def test_source_discovery(self):
        robots = (ROOT / "robots.txt").read_text()
        self.assertEqual(robots, "User-agent: *\nAllow: /\n\nSitemap: " + CANONICAL + "sitemap.xml\n")
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        self.assertEqual(sitemap.tag, "{" + ns["s"] + "}urlset")
        self.assertEqual([node.text for node in sitemap.findall("s:url/s:loc", ns)], [CANONICAL] + LESSON_URLS + NOTE_URLS)
        self.assertEqual(len(sitemap), 1 + len(LESSONS) + len(NOTE_URLS))
        for url in sitemap:
            self.assertEqual([child.tag.split("}")[1] for child in url], ["loc", "lastmod"])
            self.assertRegex(url.find("s:lastmod", ns).text, r"^\d{4}-\d{2}-\d{2}$")
        html = (ROOT / "index.html").read_text()
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)
        self.assertEqual(canonical.rstrip("/") + "/", CANONICAL)
        self.assertIn("<title>Claude Code in Production: Field Notes on AI Coding Agents</title>", html)
        self.assertEqual(canonical, CANONICAL)
        graph = json_ld(html)
        ids = {node.get("@id") for node in graph["@graph"]}
        self.assertIn(PERSON, ids)
        self.assertIn(ORGANIZATION, ids)
        overview = nodes_of_type(graph, "Article")[0]
        self.assertEqual(overview["@id"], CANONICAL + "#article")
        self.assertEqual([part["url"] for part in overview["hasPart"]], LESSON_URLS)
        for slug in LESSONS:
            self.assertIn(f'href="/{slug}/"', html)

    def test_lesson_pages(self):
        titles = set()
        for position, (slug, url) in enumerate(zip(LESSONS, LESSON_URLS)):
            with self.subTest(slug=slug):
                html = (ROOT / slug / "index.html").read_text()
                self.assertEqual(re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1), url)
                self.assertEqual(re.search(r'<meta property="og:url" content="([^"]+)"', html).group(1), url)
                title = re.search(r"<title>([^<]+)</title>", html).group(1)
                self.assertTrue(title.endswith(" | Claude Code Field Notes"), title)
                self.assertLessEqual(len(title), 65, title)
                image = re.search(r'<meta property="og:image" content="([^"]+)">', html).group(1)
                self.assertEqual(image, CANONICAL + "og/" + slug + ".png")
                self.assertTrue((ROOT / "og" / (slug + ".png")).exists())
                titles.add(title)
                description = re.search(r'<meta name="description" content="([^"]+)">', html).group(1)
                self.assertLessEqual(len(description), 160)
                self.assertNotIn("noindex", html)
                graph = json_ld(html)
                ids = {node.get("@id") for node in graph["@graph"]}
                self.assertIn(PERSON, ids)
                self.assertIn(ORGANIZATION, ids)
                article = nodes_of_type(graph, "Article")[0]
                self.assertEqual(article["@id"], url + "#article")
                self.assertEqual(article["mainEntityOfPage"], url)
                self.assertEqual(article["description"], description)
                self.assertEqual(article["author"], {"@id": PERSON})
                self.assertEqual(article["publisher"], {"@id": ORGANIZATION})
                self.assertEqual(article["isPartOf"], {"@id": CANONICAL + "#article"})
                self.assertIn(f"<h1>{article['headline']}</h1>", html)
                crumbs = nodes_of_type(graph, "BreadcrumbList")[0]["itemListElement"]
                self.assertEqual([crumb["item"] for crumb in crumbs], [CANONICAL, url])
                self.assertIn('href="/"', html)
                if position > 0:
                    self.assertIn(f'rel="prev" href="/{LESSONS[position - 1]}/"', html)
                if position < len(LESSONS) - 1:
                    self.assertIn(f'rel="next" href="/{LESSONS[position + 1]}/"', html)
                related = re.search(r'<section class="related".*?</section>', html, re.S).group(0)
                self.assertRegex(related, r'href="https://(skills|agents|seo)\.suedeai\.ai/')
        self.assertEqual(len(titles), len(LESSONS))

    def test_meta_lengths_and_social_cards(self):
        for path in [ROOT / "index.html"] + [ROOT / slug / "index.html" for slug in LESSONS]:
            with self.subTest(path=path.parent.name):
                html = path.read_text()
                title = re.search(r"<title>([^<]+)</title>", html).group(1)
                description = re.search(r'<meta name="description" content="([^"]+)">', html).group(1)
                self.assertLessEqual(len(title), 65, title)
                self.assertTrue(120 <= len(description) <= 160, len(description))
                self.assertEqual(html.count("<h1"), 1)
                for prop in ["og:title", "og:description", "og:url", "og:image"]:
                    self.assertIn(f'<meta property="{prop}" content="https://' if prop in ("og:url", "og:image") else f'<meta property="{prop}"', html)
                self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
                image = re.search(r'<meta property="og:image" content="https://claude\.suedeai\.ai/(og/[^"]+)">', html).group(1)
                png = (ROOT / image).read_bytes()
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual((int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")), (1200, 630))
                graph = json_ld(html)
                types = {node.get("@type") for node in graph["@graph"]}
                self.assertIn("WebPage", types)

    def test_llms_files_are_built_from_the_pages(self):
        result = subprocess.run(["python3", str(ROOT / "scripts" / "build_llms.py"), "--check"], check=False)
        self.assertEqual(result.returncode, 0, "run python3 scripts/build_llms.py")
        for name in ["llms.txt", "llms-full.txt"]:
            text = (ROOT / name).read_text()
            self.assertTrue(text.startswith("# "), name)
            self.assertNotIn("\u2014", text, name)
        self.assertIn(CANONICAL + "llms-full.txt", (ROOT / "llms.txt").read_text())
        full = (ROOT / "llms-full.txt").read_text()
        for url in LESSON_URLS:
            self.assertIn(url, full)

    def test_non_page_files_stay_out_of_the_deployment(self):
        ignored = (ROOT / ".vercelignore").read_text().split()
        for entry in [".claude/", "tests/", "scripts/", "*.md"]:
            self.assertIn(entry, ignored)
        self.assertEqual((ROOT / "4c265a375effa42521f5b88bb3c28501.txt").read_text(), "4c265a375effa42521f5b88bb3c28501")

    def test_vercel_headers_and_preview_cancellation(self):
        config = json.loads((ROOT / "vercel.json").read_text())
        headers = {rule["source"]: {h["key"].lower(): h["value"] for h in rule["headers"]} for rule in config["headers"]}
        self.assertEqual(headers["/robots.txt"]["content-type"], "text/plain; charset=utf-8")
        self.assertEqual(headers["/sitemap.xml"]["content-type"], "application/xml; charset=utf-8")
        for environment, expected in [("production", 1), ("preview", 0), ("development", 0), ("", 0)]:
            result = subprocess.run(["sh", "-c", config["ignoreCommand"]], env={"VERCEL_ENV": environment}, check=False)
            self.assertEqual(result.returncode, expected, environment)

    def test_static_http(self):
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for path, types in [("robots.txt", {"text/plain"}), ("sitemap.xml", {"application/xml", "text/xml"})]:
                    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/{path}") as response:
                        self.assertEqual(response.status, 200)
                        self.assertIn(response.headers.get_content_type(), types)
                        self.assertEqual(response.read(), (ROOT / path).read_bytes())
                for path in [""] + [slug + "/" for slug in LESSONS]:
                    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/{path}") as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.headers.get_content_type(), "text/html")
                        self.assertEqual(response.read(), (ROOT / path / "index.html").read_bytes())
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
