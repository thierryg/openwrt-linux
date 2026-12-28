#!/usr/bin/env python3
"""markdown_to_pdf.py - build the OpenWrt build-system book as one PDF.

Pipeline
    1. book/diagrams/src/*.dot  -- Graphviz dot -->  book/diagrams/*.svg
       book/diagrams/src/*.seq  -- seqdiag.py  -->  book/diagrams/*.svg
    2. book/chapters/*.md are checked (figures, links, anchors), then
       joined in file-name order; links between chapters become links
       inside the PDF
    3. Markdown + book/style/print.css  -- pandoc -->  one HTML file
    4. HTML  -- WeasyPrint, or headless Chrome -->  PDF

Examples
    scripts/markdown_to_pdf.py                     build the whole book
    scripts/markdown_to_pdf.py --check             check only, write nothing
    scripts/markdown_to_pdf.py --diagrams-only     refresh the SVG files
    scripts/markdown_to_pdf.py -o ch6.pdf book/chapters/06-*.md

Requirements: Python 3.9+, pandoc, Graphviz, DejaVu fonts, and WeasyPrint
or Chrome/Chromium. Only the Python standard library is imported.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = ROOT / "book" / "chapters"
DIAGRAMS = ROOT / "book" / "diagrams"
STYLE = ROOT / "book" / "style" / "print.css"
OUTPUT = ROOT / "book" / "openwrt-build-system.pdf"
TITLE = "The OpenWrt Build System"
SUBTITLE = "A source-level guide for embedded Linux engineers"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")

FENCE = re.compile(r"^(```+|~~~+)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$")
LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)")


class BuildError(Exception):
    """A problem the author has to fix."""


def run(cmd: list[str], **kwargs) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode:
        raise BuildError(f"{cmd[0]} failed:\n{result.stderr.strip()}")


def need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise BuildError(f"'{tool}' not found; install it first")
    return path


def slug(text: str) -> str:
    """Return the anchor GitHub generates for a heading."""
    text = LINK.sub(r"\2", text)
    text = re.sub(r"[`*]", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def text_lines(source: str):
    """Yield (line number, line, is_text); fenced code is not text."""
    fence = None
    for number, line in enumerate(source.splitlines(), 1):
        mark = FENCE.match(line)
        if fence is None and mark:
            fence = mark.group(1)
            yield number, line, False
        elif fence is not None:
            if line.startswith(fence):
                fence = None
            yield number, line, False
        else:
            yield number, line, True


def anchors(source: str) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for _, line, is_text in text_lines(source):
        match = HEADING.match(line) if is_text else None
        if not match:
            continue
        base = slug(match.group(2))
        count = seen.get(base, 0)
        seen[base] = count + 1
        result.append(f"{base}-{count}" if count else base)
    return result


def without_code(line: str) -> str:
    """Blank inline code so that links inside it are ignored."""
    return re.sub(r"`[^`]*`", lambda m: " " * len(m.group()), line)


def check(files: list[Path]) -> list[str]:
    """Return broken figures, relative links and anchors."""
    problems = []
    cache: dict[Path, list[str]] = {}

    def anchors_of(path: Path) -> list[str]:
        if path not in cache:
            cache[path] = anchors(path.read_text(encoding="utf-8"))
        return cache[path]

    for path in files:
        source = path.read_text(encoding="utf-8")
        fences = [l for _, l, _ in text_lines(source) if FENCE.match(l)]
        if len(fences) % 2:
            problems.append(f"{path.name}: unbalanced code fence")
        for number, line, is_text in text_lines(source):
            if not is_text:
                continue
            for match in LINK.finditer(without_code(line)):
                target = match.group(3)
                if re.match(r"[a-z][a-z0-9+.-]*:", target):
                    continue
                name, _, anchor = target.partition("#")
                dest = (path.parent / name).resolve() if name else path.resolve()
                where = f"{path.name}:{number}"
                if not dest.exists():
                    problems.append(f"{where}: missing {target}")
                elif anchor and dest.suffix == ".md" and anchor not in anchors_of(dest):
                    problems.append(f"{where}: no such anchor {target}")
    return problems


def render_diagrams(dest: Path) -> int:
    """Render every diagram source into dest; return how many."""
    count = 0
    for source in sorted((DIAGRAMS / "src").iterdir()):
        target = dest / f"{source.stem}.svg"
        if source.suffix == ".dot":
            run([need("dot"), "-Tsvg", str(source), "-o", str(target)])
        elif source.suffix == ".seq":
            script = ROOT / "scripts" / "seqdiag.py"
            result = subprocess.run([sys.executable, str(script), str(source)],
                                    capture_output=True, text=True)
            if result.returncode:
                raise BuildError(result.stderr.strip())
            target.write_text(result.stdout, encoding="utf-8")
        else:
            continue
        count += 1
    return count


def join(files: list[Path]) -> str:
    """Join chapters and turn cross-file links into in-document links."""
    # Pandoc accepts only identifiers that start with a letter: prefix "ch-".
    names = {path.name: f"ch-{path.stem}" for path in files}
    parts = []
    for path in files:
        prefix = names[path.name]
        ids = iter(anchors(path.read_text(encoding="utf-8")))
        first = True

        def fix(match: re.Match) -> str:
            bang, label, target = match.groups()
            if bang:
                return f"![{label}]({(path.parent / target).resolve()})"
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                return match.group()
            name, _, anchor = target.partition("#")
            stem = names.get(Path(name).name) if name else prefix
            if stem is None:        # outside the book: keep the text only
                return label
            return f"[{label}](#{stem}--{anchor})" if anchor else f"[{label}](#{stem})"

        out = []
        for _, line, is_text in text_lines(path.read_text(encoding="utf-8")):
            if is_text:
                heading = HEADING.match(line)
                # Protect inline code, then rewrite links.
                codes: list[str] = []
                line = re.sub(r"`[^`]*`",
                              lambda m: codes.append(m.group()) or f"\0{len(codes) - 1}\0", line)
                line = LINK.sub(fix, line)
                line = re.sub(r"\0(\d+)\0", lambda m: codes[int(m.group(1))], line)
                if heading:
                    anchor = next(ids)
                    ident = prefix if first else f"{prefix}--{anchor}"
                    first = False
                    line = f"{line} {{#{ident}}}"
            out.append(line)
        parts.append("\n".join(out))
    return "\n\n".join(parts) + "\n"


def to_html(markdown: Path, html: Path, date: str) -> None:
    pandoc = need("pandoc")
    options = subprocess.run([pandoc, "--help"], capture_output=True, text=True).stdout
    embed = "--embed-resources" if "--embed-resources" in options else "--self-contained"
    run([pandoc, str(markdown),
         "--from", "markdown-yaml_metadata_block-tex_math_dollars-raw_tex"
                   "-citations-example_lists+lists_without_preceding_blankline",
         "--to", "html5", "--standalone", embed, "--toc", "--toc-depth=2",
         "--highlight-style=pygments", "--css", str(STYLE),
         "--metadata", f"title={TITLE}", "--metadata", f"subtitle={SUBTITLE}",
         "--metadata", f"date={date}", "--metadata", "lang=en-US",
         "-o", str(html)])


def to_pdf(html: Path, pdf: Path, engine: str) -> str:
    browser = next((b for b in BROWSERS if shutil.which(b)), None)
    if engine == "auto":
        engine = "weasyprint" if shutil.which("weasyprint") else "chrome"
    if engine == "weasyprint":
        run([need("weasyprint"), str(html), str(pdf)])
        return engine
    if not browser:
        raise BuildError("no PDF engine: install WeasyPrint or Chrome/Chromium")
    with tempfile.TemporaryDirectory() as profile:
        run([browser, "--headless", "--disable-gpu", f"--user-data-dir={profile}",
             "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.as_uri()])
    if not pdf.is_file():
        raise BuildError(f"{browser} did not write {pdf}")
    return browser


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path,
                        help="Markdown files (default: every chapter)")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT)
    parser.add_argument("--engine", choices=("auto", "weasyprint", "chrome"), default="auto")
    parser.add_argument("--date", default="", help="date printed on the title page")
    parser.add_argument("--keep-html", type=Path, help="also save the HTML here")
    parser.add_argument("--check", action="store_true", help="check sources and stop")
    parser.add_argument("--diagrams-only", action="store_true")
    args = parser.parse_args()

    files = [p.resolve() for p in args.files] or sorted(CHAPTERS.glob("*.md"))
    try:
        if not args.check:
            print(f"diagrams: {render_diagrams(DIAGRAMS)} rendered")
            if args.diagrams_only:
                return 0
        if not files:
            raise BuildError(f"no Markdown file in {CHAPTERS}")
        extra = [ROOT / "README.md"] if not args.files else []
        problems = check(files + [p for p in extra if p.exists()])
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        if problems:
            return 1
        print(f"check: {len(files)} file(s), links and figures OK")
        if args.check:
            return 0
        with tempfile.TemporaryDirectory() as tmp:
            markdown, html = Path(tmp) / "book.md", Path(tmp) / "book.html"
            markdown.write_text(join(files), encoding="utf-8")
            to_html(markdown, html, args.date)
            if args.keep_html:
                shutil.copy(html, args.keep_html)
            output = args.output.resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            engine = to_pdf(html, output, args.engine)
        print(f"pdf: {output} ({output.stat().st_size // 1024} KiB, {engine})")
    except BuildError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
