"""Scaffolds a new project's Claude Code setup from bundled templates.

Templates live in ``sandglass/templates/``: a ``CLAUDE.md`` file plus
``master_plan/`` and ``prompt_tools/`` directories.

**A template file with content is copied; an empty one is created empty.**
That split is deliberate. Most of these files are the project's own words --
its architecture, its work log, its queue -- and pre-filling them with prose
someone has to delete first is worse than an empty file. But two of them are
scaffolding rather than content: ``Progress.md`` (a dashboard whose shape is
the point) and ``count_blocks.py`` (the script that generates its numbers).
Shipping those as 0-byte files means every project reinvents them, and the
bundled ``CLAUDE.md`` already tells the agent they exist.

``claude-md-update`` writes a project's ``CLAUDE.md`` back into the bundled
template, **except** its "This project" section: the template's own placeholder
section is kept, so one project's facts never reach every project after it.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
TEMPLATE_CLAUDE_MD = os.path.join(TEMPLATES_DIR, "CLAUDE.md")
TEMPLATE_DIRS = ("master_plan", "prompt_tools")

# The one section of CLAUDE.md that belongs to a single project: from its
# `# This project` heading up to the next top-level heading.
_PROJECT_SECTION_RE = re.compile(r"^# This project\b.*?(?=^# |\Z)", re.MULTILINE | re.DOTALL)


class TemplateUpdateError(ValueError):
    """A CLAUDE.md that cannot safely become the shared template."""


@dataclass
class ScaffoldResult:
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def new_claude_project(target_dir: str = ".") -> ScaffoldResult:
    """Create CLAUDE.md, AGENTS.md, master_plan/, and prompt_tools/ under ``target_dir``.

    CLAUDE.md and AGENTS.md are both copied from the one bundled template. Under master_plan/ and
    prompt_tools/, a template that has content is copied and one that is
    empty contributes only its filename -- see the module docstring for why
    the split exists. Anything that already exists at the target path is left
    untouched and reported as skipped, so re-running this never overwrites a
    project's own work.
    """
    if not os.path.isfile(TEMPLATE_CLAUDE_MD):
        raise FileNotFoundError(f"Bundled template not found: {TEMPLATE_CLAUDE_MD}")

    result = ScaffoldResult()
    os.makedirs(target_dir, exist_ok=True)

    # One template, written out under both names. Claude Code reads CLAUDE.md
    # and everything on the AGENTS.md convention reads AGENTS.md; neither reads
    # the other's file, so a project scaffolded with only one of them gives half
    # its agents no rules at all. They start identical and the rule inside them
    # says to keep them that way -- `sandglass queue lint` checks it.
    _copy_file(TEMPLATE_CLAUDE_MD, os.path.join(target_dir, "CLAUDE.md"), result)
    _copy_file(TEMPLATE_CLAUDE_MD, os.path.join(target_dir, "AGENTS.md"), result)

    for dirname in TEMPLATE_DIRS:
        src_dir = os.path.join(TEMPLATES_DIR, dirname)
        dest_dir = os.path.join(target_dir, dirname)
        os.makedirs(dest_dir, exist_ok=True)
        for filename in sorted(os.listdir(src_dir)):
            src_path = os.path.join(src_dir, filename)
            dest_path = os.path.join(dest_dir, filename)
            if os.path.exists(dest_path):
                result.skipped.append(dest_path)
                continue
            if os.path.getsize(src_path) > 0:
                shutil.copyfile(src_path, dest_path)
            else:
                open(dest_path, "a", encoding="utf-8").close()
            result.created.append(dest_path)

    return result


def _copy_file(src: str, dest: str, result: ScaffoldResult) -> None:
    if os.path.exists(dest):
        result.skipped.append(dest)
        return
    shutil.copyfile(src, dest)
    result.created.append(dest)


def update_claude_md_template(source_path: str = "CLAUDE.md") -> str:
    """Adopt ``source_path`` as the bundled CLAUDE.md template, minus its project.

    Everything outside the "This project" section is copied. That section is
    replaced by the template's current placeholder version, so whatever the
    source project filled in stays in that project.

    Refuses a source with no such section: there is then no way to tell its
    generic rules from its project-specific ones, and copying it whole is how
    one project's rules ended up in every new project. Returns the path written.
    """
    if not os.path.isfile(source_path):
        raise FileNotFoundError(f"No CLAUDE.md found at {source_path}")
    with open(source_path, "r", encoding="utf-8") as fh:
        source = fh.read()
    with open(TEMPLATE_CLAUDE_MD, "r", encoding="utf-8") as fh:
        template = fh.read()

    source_section = _PROJECT_SECTION_RE.search(source)
    if source_section is None:
        raise TemplateUpdateError(
            f"{source_path} has no '# This project' section, so its project-specific "
            "rules can't be told apart from the generic ones. Move them under that "
            "heading first; the template was left unchanged."
        )
    placeholder = _PROJECT_SECTION_RE.search(template)
    if placeholder is None:
        raise TemplateUpdateError(
            f"The bundled template {TEMPLATE_CLAUDE_MD} has no '# This project' "
            "section to keep; it was left unchanged."
        )

    adopted = (
        source[: source_section.start()] + placeholder.group(0) + source[source_section.end():]
    )
    with open(TEMPLATE_CLAUDE_MD, "w", encoding="utf-8") as fh:
        fh.write(adopted)
    return TEMPLATE_CLAUDE_MD
