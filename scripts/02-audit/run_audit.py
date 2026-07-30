from __future__ import annotations

import argparse
from pathlib import Path

from audit_tlv import DEFAULT_CONFIG, main as generate_audit_data
from build_audit_workbook import main as build_workbook


def main(config_path: str | Path) -> None:
    generate_audit_data(config_path)
    build_workbook(config_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the complete TLV completeness and integrity audit."
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG),
        help="Path to audit YAML configuration.",
    )
    args = parser.parse_args()
    main(args.config)
