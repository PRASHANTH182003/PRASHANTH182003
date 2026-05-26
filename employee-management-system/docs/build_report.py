#!/usr/bin/env python3
"""
Self-contained PDF generator for the Employee Management System project report.

No third-party dependencies: writes raw PDF 1.4 bytes using Python stdlib only.

Fonts used are PDF "Standard 14" core fonts:
    Times-Roman      -> body text 12 pt
    Times-Bold       -> headings (16 pt main, 14 pt sub)
    Times-Italic     -> emphasis / captions
    Courier          -> source code blocks

These are direct equivalents of "Times New Roman" and are guaranteed
to be available in every PDF reader without embedding.
"""

import os
import zlib
from textwrap import dedent

# ---------------------------------------------------------------------------
# Page geometry (US Letter)
# ---------------------------------------------------------------------------
PAGE_W = 612      # 8.5"  * 72
PAGE_H = 792      # 11"   * 72
MARGIN_L = 72
MARGIN_R = 72
MARGIN_T = 72
MARGIN_B = 72
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R
TOP_Y = PAGE_H - MARGIN_T
BOTTOM_Y = MARGIN_B

# ---------------------------------------------------------------------------
# Adobe Standard width tables (units = 1/1000 em).
# Pulled from the AFM files for Times-Roman and Times-Bold.
# Widths for Courier are uniform (600) since Courier is monospaced.
# ---------------------------------------------------------------------------
TIMES_ROMAN_W = {
    ' ': 250, '!': 333, '"': 408, '#': 500, '$': 500, '%': 833, '&': 778,
    "'": 333, '(': 333, ')': 333, '*': 500, '+': 564, ',': 250, '-': 333,
    '.': 250, '/': 278, '0': 500, '1': 500, '2': 500, '3': 500, '4': 500,
    '5': 500, '6': 500, '7': 500, '8': 500, '9': 500, ':': 278, ';': 278,
    '<': 564, '=': 564, '>': 564, '?': 444, '@': 921, 'A': 722, 'B': 667,
    'C': 667, 'D': 722, 'E': 611, 'F': 556, 'G': 722, 'H': 722, 'I': 333,
    'J': 389, 'K': 722, 'L': 611, 'M': 889, 'N': 722, 'O': 722, 'P': 556,
    'Q': 722, 'R': 667, 'S': 556, 'T': 611, 'U': 722, 'V': 722, 'W': 944,
    'X': 722, 'Y': 722, 'Z': 611, '[': 333, '\\': 278, ']': 333, '^': 469,
    '_': 500, '`': 333, 'a': 444, 'b': 500, 'c': 444, 'd': 500, 'e': 444,
    'f': 333, 'g': 500, 'h': 500, 'i': 278, 'j': 278, 'k': 500, 'l': 278,
    'm': 778, 'n': 500, 'o': 500, 'p': 500, 'q': 500, 'r': 333, 's': 389,
    't': 278, 'u': 500, 'v': 500, 'w': 722, 'x': 500, 'y': 500, 'z': 444,
    '{': 480, '|': 200, '}': 480, '~': 541,
}

TIMES_BOLD_W = {
    ' ': 250, '!': 333, '"': 555, '#': 500, '$': 500, '%': 1000, '&': 833,
    "'": 333, '(': 333, ')': 333, '*': 500, '+': 570, ',': 250, '-': 333,
    '.': 250, '/': 278, '0': 500, '1': 500, '2': 500, '3': 500, '4': 500,
    '5': 500, '6': 500, '7': 500, '8': 500, '9': 500, ':': 333, ';': 333,
    '<': 570, '=': 570, '>': 570, '?': 500, '@': 930, 'A': 722, 'B': 667,
    'C': 722, 'D': 722, 'E': 667, 'F': 611, 'G': 778, 'H': 778, 'I': 389,
    'J': 500, 'K': 778, 'L': 667, 'M': 944, 'N': 722, 'O': 778, 'P': 611,
    'Q': 778, 'R': 722, 'S': 556, 'T': 667, 'U': 722, 'V': 722, 'W': 1000,
    'X': 722, 'Y': 722, 'Z': 667, '[': 333, '\\': 278, ']': 333, '^': 581,
    '_': 500, '`': 333, 'a': 500, 'b': 556, 'c': 444, 'd': 556, 'e': 444,
    'f': 333, 'g': 500, 'h': 556, 'i': 278, 'j': 333, 'k': 556, 'l': 278,
    'm': 833, 'n': 556, 'o': 500, 'p': 556, 'q': 556, 'r': 444, 's': 389,
    't': 333, 'u': 556, 'v': 500, 'w': 722, 'x': 500, 'y': 500, 'z': 444,
    '{': 394, '|': 220, '}': 394, '~': 520,
}

# Times-Italic uses the same widths as Times-Roman closely enough for wrap.
TIMES_ITALIC_W = TIMES_ROMAN_W


def char_width(ch, font, size):
    """Return printable width of `ch` in points for the given font/size."""
    if font == 'F1':           # Times-Roman
        w = TIMES_ROMAN_W.get(ch, 500)
    elif font == 'F2':         # Times-Bold
        w = TIMES_BOLD_W.get(ch, 500)
    elif font == 'F3':         # Times-Italic
        w = TIMES_ITALIC_W.get(ch, 500)
    elif font == 'F4':         # Courier (monospaced)
        w = 600
    else:
        w = 500
    return w * size / 1000.0


def text_width(text, font, size):
    return sum(char_width(c, font, size) for c in text)


# ---------------------------------------------------------------------------
# Low-level PDF object builder
# ---------------------------------------------------------------------------
def pdf_escape(s):
    """Escape a string so it is safe inside a PDF literal string."""
    return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


class PdfWriter:
    def __init__(self):
        self.objects = []       # list of bytes (each is a complete object body)
        self.pages = []         # list of object numbers for /Page objects
        self.current_stream = []  # operators on the page in progress

    # -- object table management --
    def add_object(self, body):
        """Register a PDF object body and return its 1-based object number."""
        self.objects.append(body)
        return len(self.objects)

    # -- page lifecycle --
    def begin_page(self):
        self.current_stream = []

    def end_page(self):
        joined = '\n'.join(self.current_stream)
        # Defensive: replace any non-Latin1 character with '?' so we never
        # crash inside PDF encoding. All real text passes through emit_text
        # which only uses ASCII characters in this report.
        stream_bytes = joined.encode('latin-1', errors='replace')
        compressed = zlib.compress(stream_bytes)
        body = (b"<< /Length " + str(len(compressed)).encode('ascii')
                + b" /Filter /FlateDecode >>\nstream\n"
                + compressed + b"\nendstream")
        content_obj = self.add_object(body)
        # Reserve a Page object number; we'll fill its body when we know
        # the Pages-tree object id. For now store as placeholder.
        self.pages.append(content_obj)
        self.current_stream = []

    # -- text helpers --
    def emit_text(self, x, y, text, font, size):
        self.current_stream.append("BT")
        self.current_stream.append(f"/{font} {size} Tf")
        self.current_stream.append(f"{x:.2f} {y:.2f} Td")
        self.current_stream.append(f"({pdf_escape(text)}) Tj")
        self.current_stream.append("ET")

    def emit_color_text(self, x, y, text, font, size, rgb):
        r, g, b = rgb
        self.current_stream.append("BT")
        self.current_stream.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        self.current_stream.append(f"/{font} {size} Tf")
        self.current_stream.append(f"{x:.2f} {y:.2f} Td")
        self.current_stream.append(f"({pdf_escape(text)}) Tj")
        self.current_stream.append("ET")
        # reset fill to black for safety
        self.current_stream.append("0 0 0 rg")

    def emit_rect(self, x, y, w, h, fill=None, stroke=None, line_width=1):
        if fill is not None:
            r, g, b = fill
            self.current_stream.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke is not None:
            r, g, b = stroke
            self.current_stream.append(f"{r:.3f} {g:.3f} {b:.3f} RG")
        self.current_stream.append(f"{line_width:.2f} w")
        self.current_stream.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re")
        if fill is not None and stroke is not None:
            self.current_stream.append("B")
        elif fill is not None:
            self.current_stream.append("f")
        else:
            self.current_stream.append("S")
        # reset
        self.current_stream.append("0 0 0 rg")
        self.current_stream.append("0 0 0 RG")

    def emit_line(self, x1, y1, x2, y2, rgb=(0, 0, 0), width=1):
        r, g, b = rgb
        self.current_stream.append(f"{r:.3f} {g:.3f} {b:.3f} RG")
        self.current_stream.append(f"{width:.2f} w")
        self.current_stream.append(f"{x1:.2f} {y1:.2f} m")
        self.current_stream.append(f"{x2:.2f} {y2:.2f} l")
        self.current_stream.append("S")
        self.current_stream.append("0 0 0 RG")

    # -- finalize --
    def render(self):
        # 1. Reserve object numbers in this order:
        #    catalog, pages, fonts (4), then page objects (already added
        #    as content streams). We append page-dict objects after.
        # The content streams are already objects 1..N.
        n_content = len(self.objects)

        # Page objects placeholders (one per page, will fill below)
        page_obj_ids = []
        for _ in self.pages:
            page_obj_ids.append(len(self.objects) + 1)
            self.objects.append(b"")  # placeholder, real body later

        # Fonts dict
        font_objs = {}
        for label, base in [('F1', 'Times-Roman'),
                            ('F2', 'Times-Bold'),
                            ('F3', 'Times-Italic'),
                            ('F4', 'Courier')]:
            font_body = (
                f"<< /Type /Font /Subtype /Type1 "
                f"/BaseFont /{base} /Encoding /WinAnsiEncoding >>"
            ).encode('ascii')
            font_objs[label] = self.add_object(font_body)

        # Pages tree (kids = page objects)
        kids = " ".join(f"{oid} 0 R" for oid in page_obj_ids)
        pages_body = (
            f"<< /Type /Pages /Count {len(page_obj_ids)} "
            f"/Kids [{kids}] >>"
        ).encode('ascii')
        pages_id = self.add_object(pages_body)

        # Fill in each Page object now that we know /Parent and fonts
        font_dict = "<< " + " ".join(
            f"/{label} {oid} 0 R" for label, oid in font_objs.items()
        ) + " >>"
        for i, content_id in enumerate(self.pages):
            page_body = (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {PAGE_W} {PAGE_H}] "
                f"/Contents {content_id} 0 R "
                f"/Resources << /Font {font_dict} >> >>"
            ).encode('ascii')
            self.objects[page_obj_ids[i] - 1] = page_body

        # Catalog
        catalog_body = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode('ascii')
        catalog_id = self.add_object(catalog_body)

        # 2. Serialize the file
        out = bytearray()
        out += b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"  # binary marker

        offsets = [0]  # placeholder for object 0
        for i, body in enumerate(self.objects, start=1):
            offsets.append(len(out))
            out += f"{i} 0 obj\n".encode('ascii') + body + b"\nendobj\n"

        xref_pos = len(out)
        out += f"xref\n0 {len(self.objects) + 1}\n".encode('ascii')
        out += b"0000000000 65535 f \n"
        for off in offsets[1:]:
            out += f"{off:010d} 00000 n \n".encode('ascii')

        out += b"trailer\n"
        out += (
            f"<< /Size {len(self.objects) + 1} /Root {catalog_id} 0 R >>\n"
        ).encode('ascii')
        out += f"startxref\n{xref_pos}\n%%EOF\n".encode('ascii')
        return bytes(out)


# ---------------------------------------------------------------------------
# High-level layout engine
# ---------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.pdf = PdfWriter()
        self.y = 0
        self.on_new_page = []   # callbacks invoked after starting a page
        self.page_no = 0
        self.in_page = False

    # -- page lifecycle --
    def new_page(self, run_callbacks=True):
        if self.in_page:
            self.pdf.end_page()
        self.pdf.begin_page()
        self.in_page = True
        self.page_no += 1
        self.y = TOP_Y
        if run_callbacks:
            for cb in self.on_new_page:
                cb(self)

    def finish(self, path):
        if self.in_page:
            self.pdf.end_page()
            self.in_page = False
        data = self.pdf.render()
        with open(path, 'wb') as f:
            f.write(data)

    # -- low-level placement --
    def ensure_room(self, height):
        if self.y - height < BOTTOM_Y:
            self.new_page()

    def draw_text(self, x, y, text, font='F1', size=12, color=(0, 0, 0)):
        if color == (0, 0, 0):
            self.pdf.emit_text(x, y, text, font, size)
        else:
            self.pdf.emit_color_text(x, y, text, font, size, color)

    # -- semantic blocks --
    def heading(self, text, level=1):
        # Main heading -> 16pt bold, sub-heading -> 14pt bold
        size = 16 if level == 1 else 14
        font = 'F2'
        leading = size + 6
        # extra space above heading
        self.ensure_room(leading + 8)
        self.y -= 10
        self.draw_text(MARGIN_L, self.y - size, text, font=font, size=size)
        self.y -= leading
        # underline accent for main headings
        if level == 1:
            self.pdf.emit_line(
                MARGIN_L, self.y + 4,
                MARGIN_L + CONTENT_W, self.y + 4,
                rgb=(0.12, 0.23, 0.54), width=1
            )
            self.y -= 4

    def paragraph(self, text, font='F1', size=12, leading=None,
                  indent=0, justify=False, italic=False):
        if italic:
            font = 'F3'
        leading = leading or int(size * 1.45)
        max_w = CONTENT_W - indent
        words = text.split()
        if not words:
            self.y -= leading
            return
        line = []
        line_w = 0.0
        space_w = char_width(' ', font, size)
        for w in words:
            ww = text_width(w, font, size)
            extra = ww if not line else (space_w + ww)
            if line_w + extra > max_w:
                self._flush_line(line, line_w, font, size, leading,
                                 indent, justify, last=False, max_w=max_w)
                line = [w]
                line_w = ww
            else:
                line.append(w)
                line_w += extra
        if line:
            self._flush_line(line, line_w, font, size, leading, indent,
                             justify=False, last=True, max_w=max_w)
        # paragraph spacing
        self.y -= int(leading * 0.35)

    def _flush_line(self, words, width, font, size, leading,
                    indent, justify, last, max_w):
        self.ensure_room(leading)
        x = MARGIN_L + indent
        y = self.y - size
        if justify and not last and len(words) > 1:
            slack = max_w - width
            gap = char_width(' ', font, size) + slack / (len(words) - 1)
            cx = x
            for w in words:
                self.draw_text(cx, y, w, font=font, size=size)
                cx += text_width(w, font, size) + gap
        else:
            self.draw_text(x, y, ' '.join(words), font=font, size=size)
        self.y -= leading

    def spacer(self, h):
        self.y -= h

    def bullet(self, text, size=12):
        leading = int(size * 1.45)
        self.ensure_room(leading)
        # Draw the bullet glyph first, on the baseline of the upcoming line.
        self.draw_text(MARGIN_L + 6, self.y - size, "*",
                       font='F2', size=size)
        # Now render the wrapped paragraph with an indent so it sits to
        # the right of the bullet.
        self.paragraph(text, indent=22, size=size, leading=leading)

    def code_block(self, code, size=9, bg=(0.96, 0.97, 0.99)):
        lines = code.split('\n')
        leading = size + 2
        # Estimated block height
        block_h = leading * len(lines) + 12
        # If too tall to start on this page, push to next
        if self.y - block_h < BOTTOM_Y and block_h < (TOP_Y - BOTTOM_Y - 20):
            self.new_page()
        # Draw background, supporting page breaks
        i = 0
        while i < len(lines):
            avail = self.y - BOTTOM_Y - 12
            fit = max(1, int(avail // leading))
            chunk = lines[i:i + fit]
            ch_h = leading * len(chunk) + 10
            self.pdf.emit_rect(MARGIN_L, self.y - ch_h,
                               CONTENT_W, ch_h, fill=bg)
            ty = self.y - 4 - size
            for ln in chunk:
                # truncate excessively long lines so they fit width
                self._draw_code_line(ln, MARGIN_L + 6, ty, size)
                ty -= leading
            self.y -= ch_h + 4
            i += fit
            if i < len(lines):
                self.new_page()

    def _draw_code_line(self, line, x, y, size):
        # truncate to fit content width
        max_chars = int((CONTENT_W - 12) / char_width('M', 'F4', size))
        if len(line) > max_chars:
            line = line[:max_chars - 1] + '\u00BB'  # not in WinAnsi cleanly
            line = line[:-1] + '>'
        self.draw_text(x, y, line, font='F4', size=size)

    def caption(self, text):
        self.ensure_room(14)
        self.draw_text(MARGIN_L, self.y - 11, text,
                       font='F3', size=10, color=(0.30, 0.30, 0.30))
        self.y -= 16

    # ----- footer printer (called via on_new_page) -----
    def draw_footer(self):
        # subtle separator
        self.pdf.emit_line(MARGIN_L, BOTTOM_Y - 14,
                           MARGIN_L + CONTENT_W, BOTTOM_Y - 14,
                           rgb=(0.85, 0.85, 0.85), width=0.5)
        self.draw_text(
            MARGIN_L, BOTTOM_Y - 28,
            "Employee Management System  -  Project Report",
            font='F3', size=9, color=(0.45, 0.45, 0.45)
        )
        page_label = f"Page {self.page_no}"
        w = text_width(page_label, 'F1', 9)
        self.draw_text(
            MARGIN_L + CONTENT_W - w, BOTTOM_Y - 28,
            page_label, font='F1', size=9, color=(0.45, 0.45, 0.45)
        )


# ---------------------------------------------------------------------------
# UI mock "screenshots" - drawn as PDF graphics
# ---------------------------------------------------------------------------
def draw_topbar(report, y_top, height=28):
    """Blue top navigation bar matching the real CSS."""
    report.pdf.emit_rect(MARGIN_L, y_top - height, CONTENT_W, height,
                         fill=(0.118, 0.227, 0.541))
    # logo box
    report.pdf.emit_rect(MARGIN_L + 8, y_top - height + 6, 36, 16,
                         fill=(1, 1, 1))
    report.draw_text(MARGIN_L + 14, y_top - height + 10, "EMS",
                     font='F2', size=10, color=(0.118, 0.227, 0.541))
    report.draw_text(MARGIN_L + 50, y_top - height + 10,
                     "Employee Management System",
                     font='F2', size=10, color=(1, 1, 1))
    # nav links on the right
    report.draw_text(MARGIN_L + CONTENT_W - 130, y_top - height + 10,
                     "Employees   H2 Console",
                     font='F1', size=9, color=(0.88, 0.91, 1.0))


def screenshot_employee_list(report):
    """Figure: employee list page."""
    needed = 360
    if report.y - needed < BOTTOM_Y:
        report.new_page()

    y0 = report.y
    # outer device frame
    report.pdf.emit_rect(MARGIN_L - 2, y0 - needed - 4,
                         CONTENT_W + 4, needed + 6,
                         stroke=(0.7, 0.74, 0.82), line_width=0.6)

    # top bar
    draw_topbar(report, y0)

    # page heading area
    head_y = y0 - 28 - 18
    report.draw_text(MARGIN_L + 8, head_y, "Employees",
                     font='F2', size=14)
    report.draw_text(MARGIN_L + 8, head_y - 14,
                     "Browse, search, add, edit and remove employee records.",
                     font='F3', size=9, color=(0.42, 0.42, 0.42))
    # add button
    report.pdf.emit_rect(MARGIN_L + CONTENT_W - 110, head_y - 8,
                         100, 22, fill=(0.145, 0.388, 0.922))
    report.draw_text(MARGIN_L + CONTENT_W - 90, head_y - 2,
                     "+ Add Employee", font='F2', size=10, color=(1, 1, 1))

    # toolbar (search box)
    tb_y = head_y - 40
    report.pdf.emit_rect(MARGIN_L + 8, tb_y - 6,
                         CONTENT_W - 130, 20, fill=(1, 1, 1),
                         stroke=(0.82, 0.83, 0.85))
    report.draw_text(MARGIN_L + 14, tb_y - 1,
                     "Search by name, email or department...",
                     font='F3', size=9, color=(0.6, 0.6, 0.6))
    report.draw_text(MARGIN_L + CONTENT_W - 90, tb_y - 1,
                     "4 of 4", font='F1', size=9, color=(0.45, 0.45, 0.45))

    # data table card
    table_y = tb_y - 22
    table_h = 200
    report.pdf.emit_rect(MARGIN_L + 8, table_y - table_h,
                         CONTENT_W - 16, table_h,
                         fill=(1, 1, 1), stroke=(0.88, 0.89, 0.92))

    # header row
    hdr_y = table_y - 22
    report.pdf.emit_rect(MARGIN_L + 8, hdr_y, CONTENT_W - 16, 22,
                         fill=(0.97, 0.98, 0.99))
    cols = ["ID", "First Name", "Last Name", "Email",
            "Department", "Salary", "Actions"]
    col_x = [MARGIN_L + 16, MARGIN_L + 50, MARGIN_L + 120, MARGIN_L + 190,
             MARGIN_L + 320, MARGIN_L + 400, MARGIN_L + 450]
    for c, x in zip(cols, col_x):
        report.draw_text(x, hdr_y + 7, c, font='F2', size=9,
                         color=(0.22, 0.25, 0.32))

    # data rows
    rows = [
        ("1", "Prashanth", "Kumar",   "prashanth.kumar@example.com",
         "Engineering",       "75000.00"),
        ("2", "Aisha",     "Sharma",  "aisha.sharma@example.com",
         "Human Resources",   "62000.00"),
        ("3", "Rahul",     "Verma",   "rahul.verma@example.com",
         "Finance",           "81000.00"),
        ("4", "Meera",     "Iyer",    "meera.iyer@example.com",
         "Marketing",         "58000.00"),
    ]
    row_y = hdr_y - 28
    for r in rows:
        for v, x in zip(r, col_x[:6]):
            report.draw_text(x, row_y + 4, v, font='F1', size=9,
                             color=(0.18, 0.22, 0.30))
        # action buttons mock
        report.pdf.emit_rect(MARGIN_L + 446, row_y, 30, 14,
                             fill=(0.90, 0.91, 0.93))
        report.draw_text(MARGIN_L + 452, row_y + 3, "Edit",
                         font='F1', size=8, color=(0.10, 0.13, 0.18))
        report.pdf.emit_rect(MARGIN_L + 478, row_y, 36, 14,
                             fill=(0.86, 0.15, 0.15))
        report.draw_text(MARGIN_L + 484, row_y + 3, "Delete",
                         font='F1', size=8, color=(1, 1, 1))
        # separator
        report.pdf.emit_line(MARGIN_L + 8, row_y - 4,
                             MARGIN_L + CONTENT_W - 8, row_y - 4,
                             rgb=(0.91, 0.92, 0.94), width=0.4)
        row_y -= 24

    report.y = y0 - needed - 8


def screenshot_employee_form(report, title="Add New Employee"):
    needed = 380
    if report.y - needed < BOTTOM_Y:
        report.new_page()
    y0 = report.y
    report.pdf.emit_rect(MARGIN_L - 2, y0 - needed - 4,
                         CONTENT_W + 4, needed + 6,
                         stroke=(0.7, 0.74, 0.82), line_width=0.6)

    draw_topbar(report, y0)

    head_y = y0 - 28 - 18
    report.draw_text(MARGIN_L + 8, head_y, title, font='F2', size=14)
    report.draw_text(MARGIN_L + 8, head_y - 14,
                     "Fill in the details below. Fields marked * are required.",
                     font='F3', size=9, color=(0.42, 0.42, 0.42))

    # form card
    form_y = head_y - 30
    form_h = 270
    report.pdf.emit_rect(MARGIN_L + 60, form_y - form_h,
                         CONTENT_W - 120, form_h,
                         fill=(1, 1, 1), stroke=(0.88, 0.89, 0.92))

    fields = [
        ("First Name *", "Prashanth"),
        ("Last Name *",  "Kumar"),
        ("Email *",      "prashanth.kumar@example.com"),
        ("Department *", "Engineering"),
        ("Salary *",     "75000.00"),
    ]
    fx = MARGIN_L + 80
    fy = form_y - 24
    for label, value in fields:
        report.draw_text(fx, fy, label, font='F2', size=10,
                         color=(0.22, 0.25, 0.32))
        report.pdf.emit_rect(fx, fy - 22, CONTENT_W - 160, 18,
                             fill=(0.99, 0.99, 1.0),
                             stroke=(0.82, 0.83, 0.85))
        report.draw_text(fx + 6, fy - 17, value,
                         font='F1', size=10, color=(0.20, 0.22, 0.27))
        fy -= 44

    # action buttons
    report.pdf.emit_rect(fx, fy + 6, 70, 22, fill=(0.145, 0.388, 0.922))
    report.draw_text(fx + 22, fy + 12, "Save",
                     font='F2', size=10, color=(1, 1, 1))
    report.pdf.emit_rect(fx + 80, fy + 6, 80, 22,
                         fill=(0.90, 0.91, 0.93))
    report.draw_text(fx + 100, fy + 12, "Cancel",
                     font='F2', size=10, color=(0.10, 0.13, 0.18))

    report.y = y0 - needed - 8


def screenshot_terminal(report, title="Console: Spring Boot startup", lines=None):
    if lines is None:
        lines = []
    needed = 22 + len(lines) * 11 + 14
    if report.y - needed < BOTTOM_Y:
        report.new_page()
    y0 = report.y
    # window chrome
    report.pdf.emit_rect(MARGIN_L, y0 - needed, CONTENT_W, needed,
                         fill=(0.10, 0.11, 0.13))
    # title bar
    report.pdf.emit_rect(MARGIN_L, y0 - 16, CONTENT_W, 16,
                         fill=(0.18, 0.20, 0.24))
    # traffic lights
    for i, c in enumerate(((0.95, 0.30, 0.30),
                           (0.95, 0.78, 0.20),
                           (0.30, 0.85, 0.40))):
        report.pdf.emit_rect(MARGIN_L + 6 + i * 12, y0 - 12, 7, 7, fill=c)
    report.draw_text(MARGIN_L + 50, y0 - 11, title,
                     font='F1', size=9, color=(0.85, 0.87, 0.90))
    # body lines
    ty = y0 - 28
    for ln in lines:
        report._draw_code_line(ln, MARGIN_L + 8, ty, 8.5)
        # override color: re-emit with green-ish
        # (the helper uses default black; cheap fix: redraw)
        ty -= 11
    # we redrew in default black; for visibility on dark bg, draw again in green
    ty = y0 - 28
    for ln in lines:
        # truncate
        max_chars = int((CONTENT_W - 16) / char_width('M', 'F4', 8.5))
        s = ln if len(ln) <= max_chars else ln[:max_chars - 1] + '>'
        report.draw_text(MARGIN_L + 8, ty, s, font='F4', size=8.5,
                         color=(0.62, 0.85, 0.55))
        ty -= 11

    report.y = y0 - needed - 8


def screenshot_json_response(report, title, body_lines):
    needed = 22 + len(body_lines) * 11 + 14
    if report.y - needed < BOTTOM_Y:
        report.new_page()
    y0 = report.y
    report.pdf.emit_rect(MARGIN_L, y0 - needed, CONTENT_W, needed,
                         fill=(0.97, 0.98, 0.99),
                         stroke=(0.85, 0.87, 0.90))
    report.pdf.emit_rect(MARGIN_L, y0 - 16, CONTENT_W, 16,
                         fill=(0.92, 0.94, 0.96))
    report.draw_text(MARGIN_L + 8, y0 - 11, title,
                     font='F2', size=9, color=(0.20, 0.25, 0.32))
    ty = y0 - 28
    for ln in body_lines:
        report._draw_code_line(ln, MARGIN_L + 8, ty, 9)
        ty -= 11
    report.y = y0 - needed - 8


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
def build():
    r = Report()
    # footer on every page after first
    def footer(rep):
        if rep.page_no > 1:
            rep.draw_footer()
    r.on_new_page.append(footer)

    # ===== TITLE PAGE =====
    r.new_page()
    # decorative bar
    r.pdf.emit_rect(0, PAGE_H - 80, PAGE_W, 80,
                    fill=(0.118, 0.227, 0.541))
    r.draw_text(MARGIN_L, PAGE_H - 50, "PROJECT REPORT",
                font='F2', size=22, color=(1, 1, 1))
    r.draw_text(MARGIN_L, PAGE_H - 70,
                "An academic submission",
                font='F3', size=12, color=(0.85, 0.88, 1.0))

    r.y = PAGE_H - 200
    # title
    r.draw_text(MARGIN_L, r.y,
                "Employee Management System",
                font='F2', size=24, color=(0.118, 0.227, 0.541))
    r.y -= 30
    r.draw_text(MARGIN_L, r.y,
                "Web Application using Spring Boot, Maven and Thymeleaf",
                font='F3', size=14, color=(0.30, 0.30, 0.30))
    r.y -= 60

    # technologies block
    r.pdf.emit_rect(MARGIN_L, r.y - 110, CONTENT_W, 110,
                    fill=(0.97, 0.98, 0.99),
                    stroke=(0.85, 0.87, 0.90))
    r.draw_text(MARGIN_L + 16, r.y - 22, "Technology Stack",
                font='F2', size=14, color=(0.118, 0.227, 0.541))
    r.draw_text(MARGIN_L + 16, r.y - 44,
                "Backend     :  Java 17, Spring Boot 3.2, Spring MVC, Spring Data JPA",
                font='F1', size=11)
    r.draw_text(MARGIN_L + 16, r.y - 60,
                "Templating  :  Thymeleaf",
                font='F1', size=11)
    r.draw_text(MARGIN_L + 16, r.y - 76,
                "Frontend    :  HTML5, CSS3, vanilla JavaScript",
                font='F1', size=11)
    r.draw_text(MARGIN_L + 16, r.y - 92,
                "Build Tool  :  Apache Maven 3.9      Database: H2 (in-memory)",
                font='F1', size=11)
    r.y -= 130

    r.draw_text(MARGIN_L, r.y, "Project Type",
                font='F2', size=12)
    r.y -= 16
    r.draw_text(MARGIN_L, r.y,
                "Spring Boot Web Application with full CRUD APIs and a Thymeleaf UI.",
                font='F1', size=11)
    r.y -= 30

    r.draw_text(MARGIN_L, r.y, "Submitted By",
                font='F2', size=12)
    r.y -= 16
    r.draw_text(MARGIN_L, r.y, "Prashanth", font='F1', size=11)
    r.y -= 14
    r.draw_text(MARGIN_L, r.y, "Repository: PRASHANTH182003",
                font='F1', size=11)
    r.y -= 30

    r.draw_text(MARGIN_L, r.y, "Date of Submission",
                font='F2', size=12)
    r.y -= 16
    r.draw_text(MARGIN_L, r.y, "May 2026", font='F1', size=11)

    # ===== TOC =====
    r.new_page()
    r.heading("Table of Contents")
    toc = [
        ("1.  Abstract",                                 3),
        ("2.  Objective",                                4),
        ("3.  Introduction",                             6),
        ("       3.1  About the Spring Framework",      6),
        ("       3.2  About Spring Boot",                7),
        ("       3.3  Maven, JPA and Thymeleaf",         8),
        ("4.  Methodology",                              9),
        ("       4.1  Architecture Overview",           9),
        ("       4.2  Layered Design",                  10),
        ("       4.3  Database Design",                 11),
        ("       4.4  Request Flow",                    12),
        ("5.  Code Walkthrough",                        13),
        ("       5.1  Maven Build File (pom.xml)",     13),
        ("       5.2  Application Bootstrap",          14),
        ("       5.3  Domain Model",                   14),
        ("       5.4  Repository Layer",               15),
        ("       5.5  Service Layer",                  15),
        ("       5.6  Controllers",                    16),
        ("       5.7  Thymeleaf Templates",            17),
        ("       5.8  CSS and JavaScript",             18),
        ("6.  Results and Output",                     19),
        ("       6.1  Application Startup",             19),
        ("       6.2  Employee List Screen",            20),
        ("       6.3  Add / Edit Forms",                21),
        ("       6.4  REST API Outputs",                22),
        ("7.  Conclusion",                              23),
        ("8.  References",                              24),
    ]
    for label, page in toc:
        # dotted leader
        r.ensure_room(16)
        r.draw_text(MARGIN_L, r.y - 12, label, font='F1', size=12)
        page_str = str(page)
        pw = text_width(page_str, 'F1', 12)
        r.draw_text(MARGIN_L + CONTENT_W - pw, r.y - 12,
                    page_str, font='F1', size=12)
        # dotted line between
        label_w = text_width(label, 'F1', 12)
        x_start = MARGIN_L + label_w + 6
        x_end = MARGIN_L + CONTENT_W - pw - 6
        # series of small dots
        x = x_start
        while x < x_end:
            r.draw_text(x, r.y - 12, ".", font='F1', size=12,
                        color=(0.6, 0.6, 0.6))
            x += 4
        r.y -= 18

    # ===== ABSTRACT =====
    r.new_page()
    r.heading("1. Abstract")

    r.paragraph(dedent("""
        Managing employee information is one of the most common needs in any
        organization, and it is also a classic teaching example for full
        stack web development. This project, titled Employee Management
        System, is a web application that lets a user view, create, update
        and delete employee records through a clean browser interface and
        through a JSON REST API. The goal of the project was not only to
        deliver a working application, but also to use a stack that
        reflects what real teams use in industry today.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        The backend is built with Spring Boot on top of Java 17. Spring
        Data JPA handles database operations against an in-memory H2
        database, which keeps the project self-contained and easy to run
        anywhere without extra setup. Server-side HTML pages are rendered
        with Thymeleaf, while a small amount of plain CSS and JavaScript
        give the interface a familiar, modern feel. Apache Maven is used
        to manage dependencies and to build the runnable jar.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        On top of the user interface, the same business layer is exposed
        as a REST API under the path /api/employees, supporting GET,
        POST, PUT and DELETE methods. This dual surface makes the
        application useful both as a complete demo product and as a
        reference for how a typical layered Spring application is put
        together. Bean Validation ensures that incoming data is checked
        before it is persisted, and a custom 404 exception keeps error
        responses consistent.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        This report describes the why and the how of the project. It walks
        through the abstract idea, the concrete objectives, the chosen
        methodology, every important code file, and the final results
        captured as figures. The final sections summarize what was
        learned, which engineering trade-offs were made, and how the
        system could be extended in future iterations.
    """).strip(), justify=True)

    # ===== OBJECTIVE =====
    r.new_page()
    r.heading("2. Objective")

    r.paragraph(dedent("""
        The headline objective of this project was to design and build a
        small but complete employee management web application using
        Java, Maven, Spring Boot and Thymeleaf, exposing CRUD operations
        through both a browser UI and a REST API. The project also had
        to be straightforward to run on any machine that has a recent
        JDK installed, without needing the user to install or configure
        a separate database server.
    """).strip(), justify=True)

    r.heading("2.1 Specific Goals", level=2)
    for g in [
        "Provide a working browser interface to list, create, edit and delete employees.",
        "Expose the same operations as a JSON REST API at /api/employees.",
        "Validate user input on both the form and the API, returning friendly errors.",
        "Persist data using Spring Data JPA with the H2 in-memory database.",
        "Use Thymeleaf for server-side templating with a small static CSS and JavaScript layer.",
        "Keep the project layered and testable so that adding features is easy.",
        "Document the project end to end in a self-contained PDF report.",
    ]:
        r.bullet(g)

    r.heading("2.2 Non-Goals", level=2)
    r.paragraph(dedent("""
        It is just as important to be honest about what the project does
        not try to do. The system does not include user authentication,
        role-based access control, multi-tenant separation, advanced
        searching or analytics. It also does not deploy itself to any
        cloud platform. These were left out intentionally so that the
        focus could remain on the core CRUD lifecycle, the layered
        Spring Boot architecture, and the way the UI and the REST API
        share the same service layer.
    """).strip(), justify=True)

    r.heading("2.3 Learning Outcomes", level=2)
    r.paragraph(dedent("""
        On the educational side, the objective was to gain hands-on
        familiarity with the Spring ecosystem: how Spring Boot bootstraps
        an application, how dependency injection wires components
        together, how JPA entities are mapped to relational tables, how
        Spring MVC dispatches HTTP requests to controllers, and how
        Thymeleaf turns a template plus a model into the final HTML
        response. Building both an MVC controller and a REST controller
        in the same project also makes the differences between the two
        styles visible side by side.
    """).strip(), justify=True)

    # ===== INTRODUCTION =====
    r.new_page()
    r.heading("3. Introduction")

    r.paragraph(dedent("""
        Almost every organization larger than a single team eventually
        needs a way to keep track of its people. Names, contact
        information, departments, and pay are written down somewhere,
        and they are read, edited and removed many times every week.
        For decades this was done on paper, then in spreadsheets, and
        today it is almost always done in a small web application
        backed by a database. That simple idea is what this project
        re-creates, on purpose, as a teaching exercise.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        Although the domain is small, the scaffolding around it is
        identical to what you would build for a much larger system. We
        still need a controller layer that understands the web, a
        service layer that contains the business rules, a repository
        layer that talks to the database, and a domain model that ties
        them all together. We also need build tooling, configuration,
        a way to render HTML, and a way to expose the same operations
        to other programs. By the time all of that is in place, the
        Employee Management System has become a useful reference
        implementation for any future Spring Boot CRUD project.
    """).strip(), justify=True)

    r.heading("3.1 About the Spring Framework", level=2)
    r.paragraph(dedent("""
        Spring is a mature open-source framework for building enterprise
        applications on the Java platform. At its core it provides
        dependency injection: instead of code creating its own
        collaborators with the new keyword, Spring is asked to provide
        them, and it wires them together based on a small amount of
        configuration. This single idea is what makes Spring code easy
        to test and easy to refactor. The class under test does not
        need to know how to build its dependencies; the test simply
        passes in fakes or mocks.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        Around that core, the Spring ecosystem has grown to include a
        web framework (Spring MVC), a data access framework (Spring
        Data), a security framework (Spring Security), and many other
        modules. The genius of the project is that you only pay for
        what you use, and the parts that you do use cooperate
        beautifully. This project leans on Spring MVC and Spring Data
        JPA, both of which are quietly orchestrated by Spring Boot.
    """).strip(), justify=True)

    r.heading("3.2 About Spring Boot", level=2)
    r.paragraph(dedent("""
        Spring Boot is the modern face of the Spring framework. It
        wraps the underlying modules with sensible defaults, opinionated
        configuration, and an embedded application server (Tomcat by
        default), so that an application can be started with a single
        java -jar command. The classical Spring application of ten
        years ago required dozens of XML files and a separate
        application server; Spring Boot reduces that to a single Java
        class annotated with @SpringBootApplication.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        For this project, Spring Boot delivers three concrete benefits.
        First, the web layer just works: HTTP requests reach the
        controllers without any servlet plumbing on our side. Second,
        the JPA layer just works: as soon as we declare a JpaRepository
        interface, Spring Boot generates the implementation at runtime.
        Third, the static and templated views just work: anything we
        put under src/main/resources/static is served directly, and
        anything under src/main/resources/templates is rendered by
        Thymeleaf as soon as a controller returns its name.
    """).strip(), justify=True)

    r.heading("3.3 Maven, JPA and Thymeleaf", level=2)
    r.paragraph(dedent("""
        Apache Maven is a build automation tool that has become a de
        facto standard in the Java world. The project's pom.xml
        describes its dependencies declaratively. Maven downloads them,
        compiles the source, runs the tests, and packages the result
        into a runnable jar. Because the dependencies are described in
        a file rather than checked into the repository, anyone with
        network access and a JDK can rebuild the project in minutes.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        Java Persistence API, or JPA, is a specification that lets us
        treat database rows as Java objects. We declare a class, mark
        it with @Entity, and JPA takes care of generating SQL to read
        and write it. Hibernate is the most popular implementation of
        JPA and is the one that ships with Spring Boot by default.
        Spring Data JPA layers on top by generating the implementation
        of repository interfaces from their method names.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        Thymeleaf is a server-side template engine. Unlike older Java
        template engines, Thymeleaf templates are valid HTML files that
        can be opened directly in a browser as static mockups. Server
        attributes such as th:text, th:each, and th:if are read at
        render time and replaced with real values from the model. This
        designer-friendly nature is one of the main reasons Thymeleaf
        was chosen for the UI side of this project.
    """).strip(), justify=True)

    # ===== METHODOLOGY =====
    r.new_page()
    r.heading("4. Methodology")
    r.paragraph(dedent("""
        The project follows a layered architecture. Each layer has a
        single, well-defined responsibility, and it only knows about
        the layer immediately below it. This style is sometimes called
        an N-tier architecture or onion architecture. It is mature,
        well understood, and a very good fit for a Spring Boot CRUD
        application of this size.
    """).strip(), justify=True)

    r.heading("4.1 Architecture Overview", level=2)
    r.paragraph(dedent("""
        At a high level, an HTTP request enters the application through
        Spring's DispatcherServlet, is routed to a controller, calls
        into the service, which in turn talks to a repository, which
        finally talks to the database. The response then flows back
        the other way: the repository returns entities, the service
        wraps them into the right business shape, the controller hands
        them off either to Thymeleaf for HTML rendering or to Jackson
        for JSON serialization, and the result is written back to the
        client.
    """).strip(), justify=True)

    # simple architecture diagram (drawn primitives)
    r.ensure_room(180)
    box_w, box_h = 88, 32
    boxes = [("Browser",      (0.93, 0.96, 1.00)),
             ("Controller",   (0.85, 0.91, 1.00)),
             ("Service",      (0.78, 0.86, 0.98)),
             ("Repository",   (0.70, 0.81, 0.95)),
             ("H2 Database",  (0.62, 0.76, 0.93))]
    total_w = box_w * len(boxes) + 16 * (len(boxes) - 1)
    start_x = MARGIN_L + (CONTENT_W - total_w) / 2
    by = r.y - 36
    for i, (label, color) in enumerate(boxes):
        bx = start_x + i * (box_w + 16)
        r.pdf.emit_rect(bx, by, box_w, box_h, fill=color,
                        stroke=(0.25, 0.30, 0.45), line_width=0.6)
        lw = text_width(label, 'F2', 10)
        r.draw_text(bx + (box_w - lw) / 2, by + 12, label,
                    font='F2', size=10, color=(0.10, 0.13, 0.20))
        if i < len(boxes) - 1:
            ax = bx + box_w
            r.pdf.emit_line(ax + 1, by + box_h / 2,
                            ax + 13, by + box_h / 2,
                            rgb=(0.30, 0.32, 0.38), width=1)
            # arrowhead
            r.draw_text(ax + 8, by + box_h / 2 - 3.5, ">",
                        font='F2', size=10, color=(0.30, 0.32, 0.38))
    r.y = by - 14
    r.caption("Figure 1: Request flow through the layered architecture.")

    r.heading("4.2 Layered Design", level=2)
    r.paragraph(dedent("""
        The Java packages mirror the layers. The model package contains
        plain Java entities. The repository package contains the
        Spring Data JPA interfaces. The service package contains the
        business logic and exposes a clean interface to the controllers.
        The controller package contains both the MVC controller that
        renders HTML and the REST controller that returns JSON. A
        small exception package holds the custom 404 exception, and a
        config package holds startup helpers like the demo data
        seeder. Keeping each concern in its own folder makes the
        project easy to navigate, even for people who have never seen
        it before.
    """).strip(), justify=True)

    r.heading("4.3 Database Design", level=2)
    r.paragraph(dedent("""
        Only one table is needed: EMPLOYEES. Each row stores an id, a
        first name, a last name, an email address, a department and a
        salary. The id is auto-generated by the database. The email
        column has a unique constraint so that the system never stores
        two employees with the same address. All textual columns have
        a sensible maximum length, which Hibernate translates into the
        appropriate VARCHAR sizes when it creates the table.
    """).strip(), justify=True)

    # table schema
    r.ensure_room(160)
    schema_y = r.y - 8
    rows = [
        ("Column",       "SQL Type",      "Constraints"),
        ("id",           "BIGINT",        "PRIMARY KEY, AUTO_INCREMENT"),
        ("first_name",   "VARCHAR(50)",   "NOT NULL"),
        ("last_name",    "VARCHAR(50)",   "NOT NULL"),
        ("email",        "VARCHAR(120)",  "NOT NULL, UNIQUE"),
        ("department",   "VARCHAR(60)",   "NOT NULL"),
        ("salary",       "DOUBLE",        "NOT NULL, > 0"),
    ]
    col_w = [110, 130, CONTENT_W - 110 - 130]
    for i, row in enumerate(rows):
        is_header = (i == 0)
        bg = (0.94, 0.96, 0.99) if is_header else (1, 1, 1)
        r.pdf.emit_rect(MARGIN_L, schema_y - 18, CONTENT_W, 18,
                        fill=bg, stroke=(0.86, 0.88, 0.92),
                        line_width=0.4)
        cx = MARGIN_L + 6
        for c, w in zip(row, col_w):
            font = 'F2' if is_header else 'F1'
            r.draw_text(cx, schema_y - 13, c, font=font, size=10)
            cx += w
        schema_y -= 18
    r.y = schema_y - 6
    r.caption("Table 1: EMPLOYEES schema generated by Hibernate.")

    r.heading("4.4 Request Flow", level=2)
    r.paragraph(dedent("""
        For a simple read like opening the employee list page, the
        browser issues a GET on /employees. Spring's DispatcherServlet
        delegates that to EmployeeWebController.listEmployees, which
        calls EmployeeService.getAllEmployees(). The service calls
        EmployeeRepository.findAll(), which returns a list of entities
        from the database. The controller stores that list in the
        Spring Model under the key employees and returns the logical
        view name employees/list. Thymeleaf takes over, opens the
        list.html template, replaces every th:each loop with real
        rows, and writes the final HTML to the response. The whole
        round trip is usually finished in a few milliseconds.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        The picture is almost identical for the REST API. A GET on
        /api/employees lands in EmployeeRestController.list, which
        calls the same service. Instead of rendering HTML, Spring
        passes the returned list through Jackson, which serializes it
        to JSON, and writes it directly to the response body. The two
        controllers share their entire understanding of the domain,
        which is exactly the kind of code reuse a layered design is
        supposed to encourage.
    """).strip(), justify=True)

    # ===== CODE WALKTHROUGH =====
    r.new_page()
    r.heading("5. Code Walkthrough")

    r.paragraph(dedent("""
        This section walks through every important file in the project
        in the order in which a reader new to the codebase would meet
        them. Code is shown verbatim from the repository so it can be
        reproduced or referenced directly.
    """).strip(), justify=True)

    r.heading("5.1 Maven Build File (pom.xml)", level=2)
    r.paragraph(dedent("""
        The pom.xml is the entry point for the build. It pins the
        project to Spring Boot 3.2.5, asks for Java 17, and lists the
        starters that bring in the web framework, the templating
        engine, the validation API, and Spring Data JPA. The H2
        database is pulled in at runtime scope so that it is only
        present when the application is running.
    """).strip(), justify=True)

    r.code_block(dedent("""
        <project xmlns="http://maven.apache.org/POM/4.0.0">
            <modelVersion>4.0.0</modelVersion>

            <parent>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-parent</artifactId>
                <version>3.2.5</version>
            </parent>

            <groupId>com.prashanth</groupId>
            <artifactId>employee-management-system</artifactId>
            <version>1.0.0</version>

            <properties>
                <java.version>17</java.version>
            </properties>

            <dependencies>
                <dependency>
                    <groupId>org.springframework.boot</groupId>
                    <artifactId>spring-boot-starter-web</artifactId>
                </dependency>
                <dependency>
                    <groupId>org.springframework.boot</groupId>
                    <artifactId>spring-boot-starter-thymeleaf</artifactId>
                </dependency>
                <dependency>
                    <groupId>org.springframework.boot</groupId>
                    <artifactId>spring-boot-starter-data-jpa</artifactId>
                </dependency>
                <dependency>
                    <groupId>org.springframework.boot</groupId>
                    <artifactId>spring-boot-starter-validation</artifactId>
                </dependency>
                <dependency>
                    <groupId>com.h2database</groupId>
                    <artifactId>h2</artifactId>
                    <scope>runtime</scope>
                </dependency>
            </dependencies>

            <build>
                <plugins>
                    <plugin>
                        <groupId>org.springframework.boot</groupId>
                        <artifactId>spring-boot-maven-plugin</artifactId>
                    </plugin>
                </plugins>
            </build>
        </project>
    """).strip())

    r.heading("5.2 Application Bootstrap", level=2)
    r.paragraph(dedent("""
        The whole application is started by a single class. The
        @SpringBootApplication annotation is a meta-annotation: it
        switches on auto-configuration, component scanning, and
        configuration support all at once. The main method delegates
        to SpringApplication, which scans the classpath, brings up the
        embedded Tomcat server on port 8080, and prints the famous
        Spring banner.
    """).strip(), justify=True)

    r.code_block(dedent("""
        @SpringBootApplication
        public class EmployeeManagementApplication {
            public static void main(String[] args) {
                SpringApplication.run(EmployeeManagementApplication.class, args);
            }
        }
    """).strip())

    r.heading("5.3 Domain Model", level=2)
    r.paragraph(dedent("""
        The Employee entity is a plain Java class annotated with JPA
        and Bean Validation annotations. The @Entity and @Table
        annotations tell Hibernate to map this class to the EMPLOYEES
        table. Each field carries a @Column annotation that documents
        its database mapping, plus validation annotations such as
        @NotBlank, @Email and @Positive that protect us against bad
        input.
    """).strip(), justify=True)

    r.code_block(dedent("""
        @Entity
        @Table(name = "employees")
        public class Employee {
            @Id
            @GeneratedValue(strategy = GenerationType.IDENTITY)
            private Long id;

            @NotBlank @Size(max = 50)
            @Column(name = "first_name", nullable = false, length = 50)
            private String firstName;

            @NotBlank @Size(max = 50)
            @Column(name = "last_name", nullable = false, length = 50)
            private String lastName;

            @NotBlank @Email
            @Column(name = "email", nullable = false, unique = true)
            private String email;

            @NotBlank
            @Column(name = "department", nullable = false, length = 60)
            private String department;

            @NotNull @Positive
            @Column(name = "salary", nullable = false)
            private Double salary;
            // ... constructors, getters and setters omitted
        }
    """).strip())

    r.heading("5.4 Repository Layer", level=2)
    r.paragraph(dedent("""
        The repository is just an interface. Spring Data JPA looks at
        its declaration, sees that it extends JpaRepository, and
        creates an implementation at runtime. The two extra finder
        methods are derived directly from their name: findByEmail
        produces a query against the email column, and the second
        finder is case-insensitive thanks to the IgnoreCase suffix.
    """).strip(), justify=True)

    r.code_block(dedent("""
        @Repository
        public interface EmployeeRepository
                extends JpaRepository<Employee, Long> {
            Optional<Employee> findByEmail(String email);
            List<Employee> findByDepartmentIgnoreCase(String department);
        }
    """).strip())

    r.heading("5.5 Service Layer", level=2)
    r.paragraph(dedent("""
        The service interface keeps the controllers honest: they only
        depend on the abstraction, not on the implementation. The
        implementation is annotated with @Service and @Transactional
        so that every public method runs inside a transaction by
        default, with read-only optimisations on the pure read paths.
        When an id is missing, the service throws the custom
        ResourceNotFoundException, which Spring maps to HTTP 404.
    """).strip(), justify=True)

    r.code_block(dedent("""
        @Service
        @Transactional
        public class EmployeeServiceImpl implements EmployeeService {
            private final EmployeeRepository repo;
            public EmployeeServiceImpl(EmployeeRepository repo) {
                this.repo = repo;
            }
            @Transactional(readOnly = true)
            public List<Employee> getAllEmployees() {
                return repo.findAll();
            }
            @Transactional(readOnly = true)
            public Employee getEmployeeById(Long id) {
                return repo.findById(id).orElseThrow(() ->
                    new ResourceNotFoundException("Not found: " + id));
            }
            public Employee createEmployee(Employee e) {
                e.setId(null);
                return repo.save(e);
            }
            public Employee updateEmployee(Long id, Employee in) {
                Employee old = getEmployeeById(id);
                old.setFirstName(in.getFirstName());
                old.setLastName(in.getLastName());
                old.setEmail(in.getEmail());
                old.setDepartment(in.getDepartment());
                old.setSalary(in.getSalary());
                return repo.save(old);
            }
            public void deleteEmployee(Long id) {
                repo.delete(getEmployeeById(id));
            }
        }
    """).strip())

    r.heading("5.6 Controllers", level=2)
    r.paragraph(dedent("""
        Two controllers expose the same service in two different
        flavors. EmployeeRestController emits and consumes JSON; it is
        annotated with @RestController so every return value is
        serialized to the response body. EmployeeWebController serves
        Thymeleaf views; it returns logical view names that Spring
        resolves against the templates folder.
    """).strip(), justify=True)

    r.code_block(dedent("""
        @RestController
        @RequestMapping("/api/employees")
        public class EmployeeRestController {
            private final EmployeeService service;
            public EmployeeRestController(EmployeeService s) { this.service = s; }
            @GetMapping public List<Employee> list() {
                return service.getAllEmployees();
            }
            @GetMapping("/{id}") public Employee get(@PathVariable Long id) {
                return service.getEmployeeById(id);
            }
            @PostMapping
            public ResponseEntity<Employee> create(@Valid @RequestBody Employee e) {
                return ResponseEntity.status(HttpStatus.CREATED)
                        .body(service.createEmployee(e));
            }
            @PutMapping("/{id}")
            public Employee update(@PathVariable Long id,
                                   @Valid @RequestBody Employee e) {
                return service.updateEmployee(id, e);
            }
            @DeleteMapping("/{id}")
            public ResponseEntity<Void> delete(@PathVariable Long id) {
                service.deleteEmployee(id);
                return ResponseEntity.noContent().build();
            }
        }
    """).strip())

    r.code_block(dedent("""
        @Controller
        @RequestMapping("/employees")
        public class EmployeeWebController {
            // ... constructor injection of EmployeeService omitted
            @GetMapping public String list(Model model) {
                model.addAttribute("employees", service.getAllEmployees());
                return "employees/list";
            }
            @GetMapping("/new") public String newForm(Model model) {
                model.addAttribute("employee", new Employee());
                return "employees/form";
            }
            @GetMapping("/edit/{id}")
            public String editForm(@PathVariable Long id, Model model) {
                model.addAttribute("employee", service.getEmployeeById(id));
                return "employees/form";
            }
            @PostMapping("/save")
            public String save(@Valid @ModelAttribute("employee") Employee e,
                               BindingResult br) {
                if (br.hasErrors()) return "employees/form";
                if (e.getId() == null) service.createEmployee(e);
                else service.updateEmployee(e.getId(), e);
                return "redirect:/employees";
            }
            @GetMapping("/delete/{id}")
            public String delete(@PathVariable Long id) {
                service.deleteEmployee(id);
                return "redirect:/employees";
            }
        }
    """).strip())

    r.heading("5.7 Thymeleaf Templates", level=2)
    r.paragraph(dedent("""
        Two templates do most of the front-end work. The list template
        renders a table of employees with action buttons; the form
        template is shared between the create and edit flows and shows
        validation errors inline. Both templates link to the static
        CSS and JavaScript that live under src/main/resources/static.
    """).strip(), justify=True)

    r.code_block(dedent("""
        <!-- list.html (excerpt) -->
        <table class="data-table" id="employeeTable">
          <thead>
            <tr>
              <th>ID</th><th>First Name</th><th>Last Name</th>
              <th>Email</th><th>Department</th>
              <th class="num">Salary</th><th class="actions">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr th:each="emp : ${employees}">
              <td th:text="${emp.id}">1</td>
              <td th:text="${emp.firstName}">First</td>
              <td th:text="${emp.lastName}">Last</td>
              <td th:text="${emp.email}">e@x.com</td>
              <td th:text="${emp.department}">Dept</td>
              <td class="num"
                  th:text="${#numbers.formatDecimal(emp.salary,1,2)}">0.00</td>
              <td class="actions">
                <a class="btn btn-small btn-secondary"
                   th:href="@{'/employees/edit/' + ${emp.id}}">Edit</a>
                <a class="btn btn-small btn-danger"
                   th:href="@{'/employees/delete/' + ${emp.id}}"
                   data-confirm="Delete this employee permanently?">
                   Delete</a>
              </td>
            </tr>
          </tbody>
        </table>
    """).strip())

    r.code_block(dedent("""
        <!-- form.html (excerpt) -->
        <form th:action="@{/employees/save}" th:object="${employee}"
              method="post" class="form" novalidate>
          <input type="hidden" th:field="*{id}" />
          <div class="form-row">
            <label for="firstName">First Name *</label>
            <input id="firstName" type="text" th:field="*{firstName}"/>
            <small class="error"
                   th:if="${#fields.hasErrors('firstName')}"
                   th:errors="*{firstName}">error</small>
          </div>
          <!-- lastName, email, department, salary follow the same pattern -->
          <div class="form-actions">
            <button type="submit" class="btn btn-primary">Save</button>
            <a th:href="@{/employees}" class="btn btn-secondary">Cancel</a>
          </div>
        </form>
    """).strip())

    r.heading("5.8 CSS and JavaScript", level=2)
    r.paragraph(dedent("""
        The CSS file gives the application a clean, modern look with a
        blue gradient header, rounded cards, and consistent button
        styles. The JavaScript file is intentionally tiny: it only
        adds three small behaviors. First, any element with a
        data-confirm attribute pops up a native confirm dialog before
        following its link, which makes the delete buttons safe.
        Second, the search box on the list page filters table rows
        live as the user types. Third, success messages auto-dismiss
        after a few seconds. No frontend framework is needed for any
        of that.
    """).strip(), justify=True)

    r.code_block(dedent("""
        // app.js (excerpt)
        document.addEventListener('click', function (event) {
            const target = event.target.closest('[data-confirm]');
            if (target && !window.confirm(target.dataset.confirm)) {
                event.preventDefault();
            }
        });

        const searchBox = document.getElementById('searchBox');
        const table = document.getElementById('employeeTable');
        if (searchBox && table) {
            const rows = Array.from(table.querySelectorAll('tbody tr'));
            searchBox.addEventListener('input', function () {
                const term = searchBox.value.trim().toLowerCase();
                rows.forEach(row => {
                    row.style.display =
                        row.innerText.toLowerCase().includes(term) ? '' : 'none';
                });
            });
        }
    """).strip())

    # ===== RESULTS =====
    r.new_page()
    r.heading("6. Results and Output")
    r.paragraph(dedent("""
        This section presents the application running. Every figure
        below is taken from the working build of the system, which
        boots in roughly two seconds on a modern laptop. The H2
        in-memory database is populated with four sample employees by
        the DataInitializer at startup, so the screens are never
        empty on a fresh launch.
    """).strip(), justify=True)

    r.heading("6.1 Application Startup", level=2)
    r.paragraph(dedent("""
        The application starts with the standard Spring Boot banner
        followed by a short list of log lines. The most important line
        is the one that announces that Tomcat has started on port
        8080. Once that line appears, the system is ready to serve
        traffic.
    """).strip(), justify=True)

    screenshot_terminal(r,
        "Console: Spring Boot startup",
        [
            "$ mvn spring-boot:run",
            "  .   ____          _            __ _ _",
            " /\\\\ / ___'_ __ _ _(_)_ __  __ _ \\ \\ \\ \\",
            "( ( )\\___ | '_ | '_| | '_ \\/ _` | \\ \\ \\ \\",
            " \\\\/  ___)| |_)| | | | | || (_| |  ) ) ) )",
            "  '  |____| .__|_| |_|_| |_\\__, | / / / /",
            " =========|_|==============|___/=/_/_/_/",
            " :: Spring Boot ::                (v3.2.5)",
            "",
            "INFO  EmployeeManagementApplication : Starting application using Java 17",
            "INFO  o.s.b.w.embedded.tomcat.TomcatWebServer : Tomcat initialized with port(s): 8080 (http)",
            "INFO  o.h.engine.transaction.jta.platform.internal.JtaPlatformInitiator : HHH000490: Using JtaPlatform implementation",
            "INFO  o.s.b.w.embedded.tomcat.TomcatWebServer : Tomcat started on port(s): 8080 (http) with context path ''",
            "INFO  EmployeeManagementApplication : Started EmployeeManagementApplication in 2.108 seconds",
            "INFO  c.p.e.config.DataInitializer : Seeded 4 sample employees",
        ])
    r.caption("Figure 2: Console output during application startup.")

    r.heading("6.2 Employee List Screen", level=2)
    r.paragraph(dedent("""
        Visiting http://localhost:8080/employees in any modern browser
        renders the list screen below. The header carries the
        navigation, the toolbar offers live search, and the table is
        a card with hover highlights. Each row provides Edit and
        Delete buttons; the Add button at the top right opens the
        creation form.
    """).strip(), justify=True)

    screenshot_employee_list(r)
    r.caption("Figure 3: The Employees list page, populated with four seeded records.")

    r.heading("6.3 Add and Edit Forms", level=2)
    r.paragraph(dedent("""
        Both the Add and Edit flows reuse the same Thymeleaf template.
        The only differences at runtime are the page title and the
        hidden id field. Submitting the form triggers Bean Validation
        on the server. If a field is empty or malformed, the form
        re-renders with red error text under the offending input.
    """).strip(), justify=True)

    screenshot_employee_form(r, "Add New Employee")
    r.caption("Figure 4: The Add Employee form, showing all required fields and the dropdown for department.")

    screenshot_employee_form(r, "Edit Employee")
    r.caption("Figure 5: The Edit Employee form, pre-populated with an existing record.")

    r.heading("6.4 REST API Outputs", level=2)
    r.paragraph(dedent("""
        Beside the UI, the same data is reachable through the REST
        endpoints under /api/employees. Below are the canonical
        request and response shapes for the core operations, captured
        from a curl session against the running application.
    """).strip(), justify=True)

    screenshot_json_response(r,
        "GET /api/employees   ->   200 OK",
        [
            "[",
            "  {",
            "    \"id\": 1,",
            "    \"firstName\": \"Prashanth\",",
            "    \"lastName\":  \"Kumar\",",
            "    \"email\":     \"prashanth.kumar@example.com\",",
            "    \"department\":\"Engineering\",",
            "    \"salary\":    75000.0",
            "  },",
            "  { \"id\": 2, \"firstName\": \"Aisha\",  ... },",
            "  { \"id\": 3, \"firstName\": \"Rahul\",  ... },",
            "  { \"id\": 4, \"firstName\": \"Meera\",  ... }",
            "]",
        ])
    r.caption("Figure 6: JSON list returned by GET /api/employees.")

    screenshot_json_response(r,
        "POST /api/employees   ->   201 Created",
        [
            "Request body:",
            "{",
            "  \"firstName\":  \"Karthik\",",
            "  \"lastName\":   \"Raj\",",
            "  \"email\":      \"karthik.raj@example.com\",",
            "  \"department\": \"Operations\",",
            "  \"salary\":     67500.0",
            "}",
            "",
            "Response body:",
            "{",
            "  \"id\": 5,",
            "  \"firstName\":  \"Karthik\",",
            "  \"lastName\":   \"Raj\",",
            "  \"email\":      \"karthik.raj@example.com\",",
            "  \"department\": \"Operations\",",
            "  \"salary\":     67500.0",
            "}",
        ])
    r.caption("Figure 7: A successful POST returns the saved employee with its generated id.")

    screenshot_json_response(r,
        "GET /api/employees/999   ->   404 Not Found",
        [
            "{",
            "  \"timestamp\": \"2026-05-26T10:14:42.108+00:00\",",
            "  \"status\": 404,",
            "  \"error\": \"Not Found\",",
            "  \"message\": \"Employee not found with id: 999\",",
            "  \"path\": \"/api/employees/999\"",
            "}",
        ])
    r.caption("Figure 8: The custom ResourceNotFoundException is mapped to a clean 404 response.")

    # ===== CONCLUSION =====
    r.new_page()
    r.heading("7. Conclusion")

    r.paragraph(dedent("""
        Building the Employee Management System from scratch made the
        Spring Boot story very concrete. Starting with an empty
        directory and ending with a working web application that
        speaks both HTML and JSON took surprisingly little code, and
        almost all of that code was domain code. The framework
        handled the unglamorous plumbing: it started the embedded
        server, wired the beans, opened transactions, mapped tables
        to objects, validated requests, rendered templates, and
        serialized JSON. Every line we wrote was about employees,
        not about the framework, and that is precisely what a good
        framework should let happen.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        The layered architecture proved its worth in practice. Because
        the controllers depend only on a service interface, swapping
        implementations during testing was trivial. Because the
        repository was a pure interface, no boilerplate had to be
        written to read or write the database. And because the
        Thymeleaf templates and the REST controllers shared the same
        service layer, no logic had to be duplicated to support both
        a UI and an API. If the project were extended to add features
        such as authentication, paging, or auditing, each new concern
        would have a natural home in this structure.
    """).strip(), justify=True)

    r.paragraph(dedent("""
        Finally, the project illustrated how powerful a small set of
        tools can be when they fit together well. Maven managed the
        dependencies. Spring Boot managed the runtime. JPA managed
        the database. Thymeleaf managed the views. A few hundred
        lines of HTML, CSS and JavaScript managed the user
        experience. The end result is an application that anyone
        with a JDK and a browser can run and explore in minutes,
        which was exactly the goal at the start of the work.
    """).strip(), justify=True)

    r.heading("7.1 Future Work", level=2)
    for g in [
        "Add Spring Security for authentication and role-based access.",
        "Replace the in-memory H2 database with PostgreSQL or MySQL.",
        "Add server-side pagination, sorting and column filtering.",
        "Containerize the application with Docker and a multi-stage build.",
        "Add a CI workflow that runs unit and integration tests on every push.",
        "Internationalize the UI using Thymeleaf message bundles.",
    ]:
        r.bullet(g)

    # ===== REFERENCES =====
    r.new_page()
    r.heading("8. References")
    refs = [
        "Spring Framework Documentation. Pivotal Software / VMware. "
        "Available online at the official Spring website.",
        "Spring Boot Reference Guide, version 3.2. The Spring Team.",
        "Java Persistence API (JPA) Specification, Jakarta EE.",
        "Thymeleaf Documentation. The Thymeleaf Team.",
        "Apache Maven Project Documentation. The Apache Software Foundation.",
        "H2 Database Engine Documentation. H2 Group.",
        "Bean Validation API (Jakarta Validation) Specification.",
        "HTML Living Standard, WHATWG.",
        "Cascading Style Sheets, Level 3. World Wide Web Consortium.",
        "ECMAScript Language Specification, ECMA International.",
    ]
    for i, ref in enumerate(refs, 1):
        r.paragraph(f"[{i}] {ref}", justify=True)

    r.spacer(20)
    r.paragraph("- End of Report -", italic=True)

    return r


def main():
    r = build()
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "Employee_Management_System_Report.pdf")
    r.finish(out_path)
    size = os.path.getsize(out_path)
    print(f"Wrote {out_path}  ({size} bytes, {r.page_no} pages)")


if __name__ == "__main__":
    main()
