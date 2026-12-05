#!/usr/bin/env python3
"""Make asciidoctor-epub3 line-numbered listings valid XHTML.

Numbered listings are emitted as a <table> inside <pre><code>, which EPUBCheck
rejects. Listings without line numbers are left alone. The monospace face still
comes from the <pre> elements inside the line-number table.
"""

import re
import sys
import zipfile
from io import BytesIO

LISTING = re.compile(
    rb'<pre class="pygments highlight"><code[^>]*>(.*?)</code></pre>',
    re.DOTALL,
)


def fix_xhtml(data: bytes) -> bytes:
    def repl(match: re.Match) -> bytes:
        inner = match.group(1)
        if b'<div class="lineno">' not in inner:
            return match.group(0)
        return b'<div class="pygments highlight">' + inner + b"</div>"

    return LISTING.sub(repl, data)


def fix_epub(path: str) -> None:
    with zipfile.ZipFile(path) as src:
        items = src.infolist()
        payloads = {item.filename: src.read(item.filename) for item in items}

    changed = 0
    for name, data in list(payloads.items()):
        if name.endswith(".xhtml"):
            updated = fix_xhtml(data)
            if updated != data:
                changed += updated.count(b'<div class="pygments highlight">') - data.count(
                    b'<div class="pygments highlight">'
                )
                payloads[name] = updated
        elif name.endswith("pygments-bw.css"):
            payloads[name] = data.replace(b"pre.pygments", b".pygments")

    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        mimetype = payloads["mimetype"]
        info = zipfile.ZipInfo("mimetype")
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, mimetype)
        for name, data in payloads.items():
            if name == "mimetype":
                continue
            out.writestr(name, data)
    with open(path, "wb") as fh:
        fh.write(buf.getvalue())
    print(f"rewrote numbered listings in {path}")


if __name__ == "__main__":
    fix_epub(sys.argv[1])
