"""Puts the NumBlitz logo, address and QR code on top of each lesson's PDF.

    python3 numblitz/add-pdf-header.py            add it, or update it after a change
    python3 numblitz/add-pdf-header.py --remove   take it off again

It needs pypdf and reportlab, the font Liberation Serif, and the repo
numblitz-app beside this one for the font Lexend.

The PDFs are in pdfs.tsv. One whose page is in topics.tsv links to that topic
on numblitz.app, and all others to its home page. The original file stays whole
at the start of the new one, and only lines behind it are added: --remove cuts
them off again. The look is that of NumBlitz's own printed tests.
"""

import io
import re
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    TextStringObject,
)
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
NAME = "numblitz.app"
LEXEND = SITE.parent / "numblitz-app/assets/fonts/lexend/Lexend_700Bold.ttf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
LOGO = re.search(r' d="([^"]+)"', (HERE / "logo.svg").read_text())[1]
CODE = 44


def rows(name):
    lines = (HERE / name).read_text("utf-8").splitlines()
    return [line.split("\t") for line in lines[1:]]


def draw_logo(canvas, x, y, size):
    """`y` is its lower edge."""
    canvas.saveState()
    canvas.translate(x, y + size)
    canvas.scale(size / 44, -size / 44)
    path = canvas.beginPath()
    at = [0, 0]
    for command, numbers in re.findall(r"([MHVCLZ])([^MHVCLZ]*)", LOGO):
        values = [float(n) for n in re.findall(r"-?[\d.]+", numbers)]
        if command == "Z":
            path.close()
        elif command == "C":
            for i in range(0, len(values), 6):
                path.curveTo(*values[i : i + 6])
            at = values[-2:]
        else:
            at = {"H": [values[0], at[1]], "V": [at[0], values[0]]}.get(command, values)
            (path.moveTo if command == "M" else path.lineTo)(*at)
    canvas.drawPath(path, stroke=0, fill=1, fillMode=0)
    canvas.restoreState()


def draw_code(canvas, link, x, y):
    """`y` is its upper edge."""
    code = QRCode(None, QRErrorCorrectLevel.L)
    code.addData(link)
    code.make()
    count = code.getModuleCount()
    step = CODE / count
    path = canvas.beginPath()
    for row in range(count):
        for column in range(count):
            if code.isDark(row, column):
                path.rect(x + column * step, y - (row + 1) * step, step, step)
    canvas.drawPath(path, stroke=0, fill=1)


def header(width, height, link, topic, top, left, right):
    """A page with only the header, and the two boxes that open the link."""
    # In a few files the margin is too low for the code, so it stands in the corner.
    is_low = top < 70
    logo, big, small = (34, 17, 12) if not is_low else (24, 12.5, 9.5) if top >= 36 else (20, 11, 8.5)
    y = height - ((top - logo) / 2 - 1.5 if is_low else 39 - logo / 2) - logo
    code_x, code_y = (width - CODE - 18, height - 18) if is_low else (right - CODE, height - 17)
    x = left + logo * 1.29

    file = io.BytesIO()
    canvas = Canvas(file, pagesize=(width, height), initialFontName="Small")
    draw_logo(canvas, left, y, logo)
    canvas.setFont("Big", big)
    canvas.drawString(x, y + (logo * 0.57 if topic else logo / 2 - big * 0.3), NAME)
    if topic:
        canvas.setFont("Small", small)
        canvas.drawString(x, y + logo * 0.1, topic)
    draw_code(canvas, link, code_x, code_y)
    canvas.save()
    end = x + max(stringWidth(NAME, "Big", big), stringWidth(topic, "Small", small))
    boxes = [(left, y, end, y + logo), (code_x, code_y - CODE, code_x + CODE, code_y)]
    return PdfReader(file).pages[0], boxes


def numbers(values):
    return ArrayObject(FloatObject(round(value, 2)) for value in values)


def add(original, link, topic, *place):
    writer = PdfWriter(io.BytesIO(original), incremental=True)
    page = writer.pages[0]
    _, _, width, height = (float(value) for value in page.mediabox)
    drawn, boxes = header(width, height, link, topic, *place)

    def stream(data, **keys):
        result = DecodedStreamObject()
        result.set_data(data)
        for key, value in keys.items():
            result[NameObject(f"/{key}")] = value
        return writer._add_object(result.flate_encode() if keys else result)

    form = stream(
        drawn.get_contents().get_data(),
        Type=NameObject("/XObject"),
        Subtype=NameObject("/Form"),
        BBox=numbers((0, 0, width, height)),
        Resources=drawn["/Resources"].clone(writer),
    )
    resources = DictionaryObject(page["/Resources"].get_object())
    forms = DictionaryObject(resources.get("/XObject", DictionaryObject()).get_object())
    forms[NameObject("/NumBlitz")] = form
    resources[NameObject("/XObject")] = forms
    page[NameObject("/Resources")] = resources

    # The old files paint a white page first, so the header has to come last.
    contents = page.raw_get("/Contents")
    old = contents.get_object()
    parts = old if isinstance(old, ArrayObject) else [contents]
    page[NameObject("/Contents")] = ArrayObject(
        [stream(b"q\n"), *parts, stream(b"\nQ q /NumBlitz Do Q\n")]
    )
    assert "/Annots" not in page
    page[NameObject("/Annots")] = ArrayObject(
        writer._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject("/Link"),
                    NameObject("/Rect"): numbers((x0 - 3, y0 - 3, x1 + 3, y1 + 3)),
                    NameObject("/Border"): ArrayObject([NumberObject(0)] * 3),
                    NameObject("/A"): DictionaryObject(
                        {
                            NameObject("/S"): NameObject("/URI"),
                            NameObject("/URI"): TextStringObject(link),
                        }
                    ),
                }
            )
        )
        for x0, y0, x1, y1 in boxes
    )
    file = io.BytesIO()
    writer.write(file)
    result = file.getvalue()
    assert result.startswith(original)
    return result


def main():
    is_removing = "--remove" in sys.argv
    if not is_removing:
        registerFont(TTFont("Big", str(LEXEND)))
        registerFont(TTFont("Small", SERIF))
    topics = {page: (address, name) for page, address, name, _ in rows("topics.tsv")}
    pdfs = rows("pdfs.tsv")
    for pdf, page, size, *place in pdfs:
        path = SITE / pdf
        content = path.read_bytes()[: int(size)]
        assert content.rstrip().endswith(b"%%EOF"), f"{pdf} isn't the file in pdfs.tsv"
        if not is_removing:
            address, name = topics.get(page, ("", ""))
            link = f"https://{NAME}" + (f"/practice/{address}" if address else "")
            content = add(content, link, name, *map(float, place))
        path.write_bytes(content)
    print(f"{len(pdfs)} PDFs, {sum(page in topics for _, page, *_ in pdfs)} with a topic")


if __name__ == "__main__":
    main()
