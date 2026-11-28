"""Create the submission ZIP using your name and student number."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def submission_files(root: Path) -> list[Path]:
    """Select project artifacts and omit local files such as the assignment PDF."""
    files = [root / name for name in (
        "main.py", "README.md", "benchmark.py", "BENCHMARK.md", "package_submission.py"
    )]
    source = sorted((root / "tabflow").glob("*.py"))
    if not source:
        raise FileNotFoundError("The tabflow/ Python sources are missing.")
    files.extend(source)
    files.extend(sorted(path for path in (root / "examples").glob("*")
                        if path.is_file() and path.suffix in {".in", ".out"}))
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(f"Missing submission file: {path.name}")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", metavar="FirstnameLastname", help="first and last name joined with no spaces")
    parser.add_argument("student_number", metavar="StudentNumber", help="student number, including any leading zeros")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd(), help="existing output directory")
    args = parser.parse_args()
    if not args.name.isalpha():
        parser.error("the joined first and last name must contain letters only")
    if not (args.student_number.isascii() and args.student_number.isdecimal()):
        parser.error("the student number must contain digits only")
    if not args.output_dir.is_dir():
        parser.error("--output-dir must be an existing directory")

    root = Path(__file__).resolve().parent
    destination = args.output_dir / f"DSAProject2_{args.name}_{args.student_number}.zip"
    try:
        files = submission_files(root)
        with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, arcname=path.relative_to(root).as_posix())
    except OSError as error:
        parser.exit(1, f"Error: {error}\n")
    print(f"Created {destination}")


if __name__ == "__main__":
    main()
