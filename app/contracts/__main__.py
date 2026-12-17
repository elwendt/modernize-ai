"""Command-line interface for contract artifacts.

    python -m app.contracts generate          # write contracts/schemas and contracts/fixtures
    python -m app.contracts check             # fail if committed artifacts are stale or invalid
    python -m app.contracts validate <dir>    # validate any dataset directory (e.g. an export)

Exit codes: 0 success, 1 validation/drift failure, 2 usage error.
"""

import argparse
import sys
from pathlib import Path

from app.contracts.dataset import DatasetError, IntegrityError, load_dataset
from app.contracts.fixtures import render_fixtures
from app.contracts.schemas import render_all_schemas
from app.models.contract import CONTRACT_VERSION

DEFAULT_CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"


def _artifacts(contracts_dir: Path) -> dict[Path, str]:
    """Map every generated artifact path to its expected content."""
    expected = {
        contracts_dir / "schemas" / name: text for name, text in render_all_schemas().items()
    }
    expected.update(
        {contracts_dir / "fixtures" / name: text for name, text in render_fixtures().items()}
    )
    return expected


def _normalize(text: str) -> str:
    # Git may check files out with CRLF on Windows; compare content, not line endings.
    return text.replace("\r\n", "\n")


def _generate(contracts_dir: Path) -> int:
    for path, text in _artifacts(contracts_dir).items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(contracts_dir.parent)}")
    return 0


def _check(contracts_dir: Path) -> int:
    stale = []
    for path, text in _artifacts(contracts_dir).items():
        if not path.is_file() or _normalize(path.read_text(encoding="utf-8")) != text:
            stale.append(path.relative_to(contracts_dir.parent))
    if stale:
        print("Contract artifacts are missing or out of date:", file=sys.stderr)
        for path in stale:
            print(f"  {path}", file=sys.stderr)
        print("Regenerate with: python -m app.contracts generate", file=sys.stderr)
        return 1
    status = _validate(contracts_dir / "fixtures")
    if status == 0:
        print(f"Contract {CONTRACT_VERSION} artifacts are up to date.")
    return status


def _validate(directory: Path) -> int:
    try:
        dataset = load_dataset(directory)
    except (DatasetError, IntegrityError) as exc:
        print(f"INVALID {directory}: {exc}", file=sys.stderr)
        return 1
    print(
        f"VALID {directory}: {len(dataset.applications)} applications, "
        f"{len(dataset.assessments)} assessments, {len(dataset.findings)} findings "
        f"(contract {CONTRACT_VERSION})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.contracts", description="ModernizeAI data contract tooling."
    )
    parser.add_argument(
        "--contracts-dir",
        type=Path,
        default=DEFAULT_CONTRACTS_DIR,
        help="Directory holding schemas/ and fixtures/ (default: repository contracts/).",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("generate", help="Write JSON schemas and synthetic fixtures.")
    commands.add_parser("check", help="Verify committed artifacts are current and valid.")
    validate = commands.add_parser("validate", help="Validate a dataset directory.")
    validate.add_argument("directory", type=Path)
    args = parser.parse_args(argv)

    if args.command == "generate":
        return _generate(args.contracts_dir)
    if args.command == "check":
        return _check(args.contracts_dir)
    return _validate(args.directory)


if __name__ == "__main__":
    raise SystemExit(main())
