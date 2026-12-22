# Agent guidance

## Repository attribution and branch preferences

Omit optional AI attribution from new commit messages and pull request descriptions, including AI Co-Authored-By, Generated-by text, and Claude session links or trailers.

Name new branches for the task without agent or model names, subject to system or harness naming requirements.

Preserve actual authorship, required provenance, license notices, security and audit records, and attribution required by higher-priority policies or system instructions.

## The company name is Suede

Owner direction, 2026-11-21: the company is "Suede". Sub-brands drop the old words: "Suede SEO", "Suede GEO", "Suede Agency", "Suede Agent Studio". "Suede AI" and "Suede Labs" are current names, never "formerly", "former name" or "previously" (owner naming rules, 2026-12-21). They appear in public copy only as the Organization's schema `alternateName` (exactly `["Suede AI", "Suede Labs"]`; "Suede Labs AI" is not an alternate name) and in one "Suede is also known as Suede AI and Suede Labs." line per page or discovery file (`llms.txt` and `llms-full.txt` each carry it exactly once). The search practice is "Suede SEO", never "Suede AI SEO". Domains, URLs and the GitHub org (`suedeai.ai`, `Suede-AI`) are unchanged. Owner naming rule 2, 2026-12-21: "Suede AI is a current name. Use it in page titles, the first FAQ and repeated lines such as footers." Suede still goes first, in one of two exact forms and no other spelling: the label form "Suede (Suede AI)" in titles and short credit labels, and the sentence form "Suede (also known as Suede AI)" where Suede is the subject of a sentence. Here that is the footer credit on every page ("is the Founder and CEO of Suede (Suede AI)", with "Suede (Suede AI)" as the link text) and the first home FAQ answer that names the company ("Who writes Claude Code Field Notes?": "Jason Colapietro, founder and CEO of Suede (Suede AI), ..."), visible text and FAQPage JSON-LD alike. The home title names no company and stays as it is. `llms-full.txt` picks both up from the home page when regenerated. Schema `name` fields stay "Suede", and rule 2 never adds "Suede Labs". `BrandNameTests` in `tests/test_notes.py` fails any other use, a different alternateName list, "formerly" wording next to either name, and "Suede AI SEO", and checks the footer and FAQ placements; fix the copy, and fix `scripts/build_llms.py` rather than editing `llms.txt` or `llms-full.txt` by hand.
