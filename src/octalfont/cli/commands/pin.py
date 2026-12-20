"""``octalfont pin``."""

from __future__ import annotations

import argparse
from pathlib import Path

from ...release import pins
from ...ui import Reporter
from .base import Command


class PinCommand(Command):
    """Point a font repository at one octalfont release."""

    name = "pin"
    help = "pin workflows and requirements.txt to one octalfont tag, or check that they are pinned"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Declare the tag and ``--check``."""
        parser.add_argument("tag", nargs="?", help="release tag, e.g. v0.5.0")
        parser.add_argument("--check", action="store_true", help="only verify: every reference is the same release tag")
        parser.add_argument("--github", action="store_true", help="emit ::error:: annotations")

    def run(self, args: argparse.Namespace, ui: Reporter) -> int:
        """Rewrite the references, or report what is wrong with them."""
        root = Path(args.project).resolve()
        root = root.parent.parent if root.is_file() else root

        if args.tag and not args.check:
            for name in pins.apply(root, args.tag):
                ui.value(name)

            return 0

        found = pins.problems(root)

        for problem in found:
            ui.problem(problem, args.github)

        if not found:
            ui.success("OK: octalfont is pinned to " + sorted({p.ref for p in pins.find_pins(root)})[0])

        return 1 if found else 0
