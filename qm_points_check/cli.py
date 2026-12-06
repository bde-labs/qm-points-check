"""Command line: python3 -B -m qm_points_check LOAN.json [--json]"""

import sys
from typing import Callable, List, NamedTuple, Optional, TextIO

from . import calc, parse, render, thresholds
from .model import InputError

USAGE = "expected LOAN.json [--json]"


class Options(NamedTuple):
    path: str
    as_json: bool


def read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read(parse.MAX_BYTES + 1)
    except OSError:
        raise InputError("cannot read %s" % path)


def parse_args(argv: List[str]) -> Options:
    paths = [arg for arg in argv if arg != "--json"]
    if len(paths) != 1 or argv.count("--json") > 1 or not paths[0] or paths[0].startswith("-"):
        raise InputError(USAGE)
    return Options(paths[0], "--json" in argv)


def main(argv: List[str], out: TextIO, err: TextIO, loader: Optional[Callable[[str], bytes]] = None, table: Optional[List[thresholds.Row]] = None) -> int:
    """Return the exit code. Tests pass an in-memory `loader` and may pass their own threshold `table`."""
    try:
        opts = parse_args(argv)
        loan = parse.parse_loan(opts.path, (loader or read_file)(opts.path))
        result = calc.compute(loan, table if table is not None else thresholds.load_table())
    except InputError as exc:
        err.write("error: %s\n" % exc)
        return 2
    out.write(render.render_json(result) if opts.as_json else render.render_text(result))
    return 0 if result.passed else 1


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    return main(sys.argv[1:], sys.stdout, sys.stderr)
