"""Shared evaluation, so both papers are measured the same way."""
import argparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=["a", "b"], required=True)
    parser.add_argument("--weights", required=True)
    parser.parse_args()
    raise SystemExit("Not implemented yet.")


if __name__ == "__main__":
    main()
