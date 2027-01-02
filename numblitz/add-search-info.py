"""Tells search engines about the web pages, so that they prefer them over the PDFs.

    python3 numblitz/add-search-info.py            add it, or update it after a change
    python3 numblitz/add-search-info.py --remove   take it off the pages again

Each page in descriptions.tsv gets its description and its own main address, in
lines right before </head> that visitors don't see. Nothing else of a page
changes: --remove gives back the page without them, byte for byte.

It also writes sitemap.xml: only web pages, because every lesson's PDF has one with the
same words. The dates are those of the last commit that changed the page, so
commit changed pages first and then run it again.
"""

import html
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
ADDRESS = "https://www.math-magic.org/"
START = b"<!-- Search: start -->"
END = b"<!-- Search: end -->\n"
OLD = re.compile(re.escape(START) + b".*?" + re.escape(END), re.DOTALL)
HEAD = re.compile(rb"</head>", re.IGNORECASE)


def address(page):
    return ADDRESS + ("" if page == "index.html" else page)


def changed(page):
    command = ["git", "log", "-1", "--format=%cs", "--", page]
    return subprocess.run(command, cwd=SITE, capture_output=True, text=True, check=True).stdout.strip()


lines = (HERE / "descriptions.tsv").read_text("ascii").splitlines()
pages = dict(line.split("\t") for line in lines[1:])
for page, description in pages.items():
    path = SITE / page
    content = OLD.sub(b"", path.read_bytes())
    if "--remove" not in sys.argv:
        assert len(HEAD.findall(content)) == 1, f"{page} needs one </head>"
        added = (
            f'\n<meta name="description" content="{html.escape(description)}">\n'
            f'<link rel="canonical" href="{address(page)}">\n'
        )
        info = START + added.encode("ascii") + END
        content = HEAD.sub(lambda head: info + head[0], content)
    path.write_bytes(content)

urls = "".join(
    f"<url><loc>{address(page)}</loc><lastmod>{changed(page)}</lastmod></url>\n"
    for page in sorted(pages, key=lambda page: (page != "index.html", "/" in page, page))
)
(SITE / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n"
)
print(f"{len(pages)} pages")
