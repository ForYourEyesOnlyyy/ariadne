"""Parsing shared by the Ariadne memory scripts: the index, area files, path globs."""

# Vendored into repositories by Ariadne. It is not the host project's code, so it is
# exempt from the host's formatter and linters.
# fmt: off
# ruff: noqa
# flake8: noqa
# mypy: ignore-errors

import os
import re
import subprocess

DEFAULT_AREAS = "docs/areas"
SECTIONS = ("In force", "Tried and dropped")
FIELDS = (
    "What", "Why", "Rejected", "Supersedes", "Related", "Source",
    "Tried", "Dropped because", "Retry only if", "Retried as",
)

_HEADING = re.compile(r"^### (\S+): (.+?)\s*$")
_DATED = re.compile(r"^(.*) \((dropped )?(\d{4}-\d{2}-\d{2})\)$")
_FIELD = re.compile(r"^([A-Z][A-Za-z ]*): ?(.*)$")
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def repo_root(start):
    """The git top level containing `start`, or `start` itself outside a repository."""
    p = subprocess.run(
        ["git", "-C", start, "rev-parse", "--show-toplevel"], capture_output=True, text=True
    )
    return p.stdout.strip() if p.returncode == 0 else os.path.abspath(start)


def checkout_of(path):
    """The top folder of the git checkout holding `path`, which need not exist yet, or None."""
    folder = path
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def main_checkout(top):
    """The main checkout of the repository whose linked worktree is at `top`, or None when `top`
    is not a linked worktree. Read from git's own files, as the hook runs on every edit."""
    try:
        with open(os.path.join(top, ".git")) as f:
            text = f.read()
        gitdir = os.path.join(top, text.partition("gitdir:")[2].strip())
        with open(os.path.join(gitdir, "commondir")) as f:
            common = os.path.realpath(os.path.join(gitdir, f.read().strip()))
    except OSError:  # a folder: the main checkout itself. No commondir: a submodule.
        return None
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def index_of(root):
    """The path of the record's index in `root`, or None when it has no record."""
    index = os.path.join(root, areas_dir(root), "INDEX.md")
    return index if os.path.exists(index) else None


def record_for(path, session_root):
    """(root, relative path): the checkout whose record covers `path`, and what its globs match.

    A worktree's files answer to the worktree's own record, and to the main checkout's when it
    has none. Files elsewhere answer to the record of the folder the session is in.
    """
    inside = path.startswith(session_root + os.sep)
    top = checkout_of(os.path.dirname(path))
    if inside and top == checkout_of(session_root) and index_of(session_root):
        return session_root, os.path.relpath(path, session_root)
    if top:
        for root in (top, main_checkout(top)):
            if root and index_of(root):
                return root, os.path.relpath(path, top)
    if inside and index_of(session_root):
        return session_root, os.path.relpath(path, session_root)
    return None


def areas_dir(root):
    """The areas folder, relative to root: `areas:` in .ariadne/config.yaml, else the default."""
    try:
        with open(os.path.join(root, ".ariadne", "config.yaml")) as f:
            for line in f:
                m = re.match(r"^areas:\s*(\S+)", line)
                if m:
                    return m.group(1).strip("\"'").rstrip("/")
    except OSError:
        pass
    return DEFAULT_AREAS


def glob_regex(glob):
    """`**` crosses folders, `*` and `?` stay inside one path segment."""
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


def split_list(text):
    return [item.strip() for item in text.split(",") if item.strip()]


class Row:
    """One index row: an area file, its request terms and its path globs.

    A glob starting with "!" takes paths back out, for generated files and the like.
    """

    def __init__(self, line, file, terms, globs):
        self.line, self.file, self.terms = line, file, terms
        self.globs = [g for g in globs if not g.startswith("!")]
        self.excludes = [g[1:] for g in globs if g.startswith("!")]

    def matches(self, path):
        return (any(glob_regex(g).match(path) for g in self.globs)
                and not any(glob_regex(g).match(path) for g in self.excludes))


def parse_index(path):
    rows = []
    with open(path) as f:
        for number, line in enumerate(f, 1):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not line.startswith("|") or len(cells) < 3:
                continue
            if cells[0] == "Area" or set(cells[0]) <= set("-: "):
                continue
            link = _LINK.search(cells[0])
            rows.append(Row(number, link.group(1) if link else cells[0],
                            split_list(cells[1]), split_list(cells[2])))
    return rows


class Entry:
    def __init__(self, line, section, id, heading):
        self.line, self.section, self.id = line, section, id
        dated = _DATED.match(heading)
        self.title = dated.group(1) if dated else heading
        self.dated = bool(dated)
        self.dropped_date = bool(dated and dated.group(2))
        self.fields = {}
        self.unknown = []
        self.lines = []


class Area:
    def __init__(self):
        self.sections = []  # (line, name) for every "## " heading
        self.entries = []
        self.bad_headings = []  # (line, text) for "### " lines that are not entries


def parse_area(path):
    area, section, entry, field = Area(), None, None, None
    with open(path) as f:
        for number, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if line.startswith("## "):
                section, entry = line[3:].strip(), None
                area.sections.append((number, section))
            elif line.startswith("### "):
                m = _HEADING.match(line)
                if not m or section is None:
                    area.bad_headings.append((number, line))
                    entry = None
                    continue
                entry, field = Entry(number, section, m.group(1), m.group(2)), None
                area.entries.append(entry)
            elif entry is not None and line.strip():
                entry.lines.append(line)
                m = _FIELD.match(line)
                if m and m.group(1) in FIELDS:
                    field = m.group(1)
                    entry.fields[field] = m.group(2)
                elif m and len(m.group(1).split()) <= 3:
                    entry.unknown.append(m.group(1))
                elif field is not None:
                    entry.fields[field] += " " + line.strip()
                else:
                    entry.unknown.append(line.strip()[:30])
    return area


def source_links(text):
    """Relative file links in a Source line; URLs are left alone."""
    return [t for t in _LINK.findall(text) if "://" not in t and not t.startswith("#")]


def render_entries(path):
    """The text of an area file from its first section on, for showing to an agent."""
    with open(path) as f:
        text = f.read()
    start = text.find("\n## ")
    return text[start + 1:].strip() if start >= 0 else text.strip()
