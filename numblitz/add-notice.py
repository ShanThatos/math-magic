"""Puts the NumBlitz notice (notice.html) on every page of the site.

    python3 numblitz/add-notice.py            add it, or update it after a change
    python3 numblitz/add-notice.py --remove   take it off again

Pages in topics.tsv link to the same topic on numblitz.app, and all others to
its home page. "members" there means that only members can practice the topic,
so the notice doesn't promise practice to everyone.

It only adds its own lines right after <body>. Nothing else of a page changes:
--remove gives back the original files, byte for byte. Pages are read and
written as bytes, because they are in old encodings.
"""

import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
START = b"<!-- NumBlitz notice: start -->"
END = b"<!-- NumBlitz notice: end -->"
OLD = re.compile(re.escape(START) + b".*?" + re.escape(END), re.DOTALL)
BODY = re.compile(rb"<body[^>]*>", re.IGNORECASE)

GENERAL = {
    "link": "https://numblitz.app",
    "title": "Practice tricks like these on NumBlitz",
    "text": "Competition math for grades 3 to 8: step-by-step explanations, quizzes, "
    "practice tests, weekly competitions and an AI tutor",
    "button": "Try NumBlitz",
}


def topic(address, name, who):
    free = who == "everyone"
    return {
        "link": f"https://numblitz.app/practice/{address}",
        "title": f"{'Practice' if free else 'See'} this on NumBlitz: {name}",
        "text": "Free step-by-step explanation, with unlimited practice and quizzes"
        if free
        else "Free step-by-step explanation. Unlimited practice and quizzes come with a membership.",
        "button": "Practice This" if free else "See This Topic",
    }


def notice(words):
    text = (HERE / "notice.html").read_text("ascii").strip()
    for key, value in words.items():
        text = text.replace("{" + key + "}", html.escape(value))
    return text.encode("ascii", "xmlcharrefreplace")


lines = (HERE / "topics.tsv").read_text("utf-8").splitlines()
topics = {page: topic(*rest) for page, *rest in (line.split("\t") for line in lines[1:])}
missing = [page for page in topics if not (SITE / page).is_file()]
assert not missing, f"No such pages: {missing}"

pages = [
    page
    for page in sorted(SITE.rglob("*.htm*"))
    if page.suffix in (".htm", ".html") and HERE not in page.parents
]
for page in pages:
    content = OLD.sub(b"", page.read_bytes())
    if "--remove" not in sys.argv:
        bodies = BODY.findall(content)
        assert len(bodies) == 1, f"{page} has {len(bodies)} <body> tags"
        words = topics.get(page.relative_to(SITE).as_posix(), GENERAL)
        added = START + b"\n" + notice(words) + b"\n" + END
        content = BODY.sub(lambda body: body[0] + added, content)
    page.write_bytes(content)
print(f"{len(pages)} pages, {len(topics)} with a topic of their own")
