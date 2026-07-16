# main.py
import argparse

from extractor.config import SEED
from extractor.logging_setup import setup_logging
from extractor.utils import set_seeds
from extractor.pipeline import process_directory


def main():
    set_seeds(SEED)
    print("=== extractor build: Extractor v1 ===")

    parser = argparse.ArgumentParser(
        description="Local extractor with local LLaMA JSON snapper. Supports PDF/DOC/DOCX/XLSX."
    )
    parser.add_argument("input_path", help="Folder of files, or a single file path (.pdf/.doc/.docx/.xlsx).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging.")
    args = parser.parse_args()

    log = setup_logging(verbose=args.verbose)
    process_directory(args.input_path, args.out, log)


if __name__ == "__main__":
    main()