"""Offline command-line entry point."""
import argparse
import sys
from . import __version__
from .input import InputError
from .files import read_input, publish_new
from .report import build_report, json_bytes, text_bytes


def main(argv=None):
    parser = argparse.ArgumentParser(prog="perishable-inventory", description="Compare explicit perishable inventory scenarios; not a demand forecast.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    compare = commands.add_parser("compare", help="Evaluate all supplied order quantities offline")
    compare.add_argument("scenario", help="UTF-8 JSON scenario file")
    compare.add_argument("--format", choices=("json", "text"), default="text")
    compare.add_argument("--output", help="Create a new report file; existing paths are never replaced")
    arguments = parser.parse_args(argv)
    try:
        if arguments.output == "":
            raise InputError("Output path must not be empty.")
        report = build_report(read_input(arguments.scenario))
        data = json_bytes(report) if arguments.format == "json" else text_bytes(report)
        if arguments.output is not None:
            publish_new(arguments.output, data)
        else:
            sys.stdout.buffer.write(data)
        return 0
    except BrokenPipeError:
        return 1
    except (InputError, OSError, UnicodeError) as error:
        print(f"perishable-inventory: {ascii(str(error))}", file=sys.stderr)
        return 2
