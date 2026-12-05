"""Export a privacy-safe Markdown run log for one case: --case MLP-0001."""

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


async def _export(case_no: str, out_path: Path | None) -> None:
    from app.db.session import dispose_engine, get_sessionmaker
    from app.models.missing_report import MissingReport
    from app.services.run_log import export_case_run_log

    async with get_sessionmaker()() as session:
        report = await session.scalar(
            select(MissingReport).where(MissingReport.case_no == case_no.upper())
        )
        if report is None:
            raise SystemExit(f"Case {case_no} not found.")
        md = await export_case_run_log(session, report.id)

    await dispose_engine()
    if out_path is not None:
        out_path.write_text(md, encoding="utf-8")
        print(f"Wrote {out_path}")
    else:
        print(md)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True, help="Case number, e.g. MLP-0001")
    parser.add_argument("--out", type=Path, default=None, help="Optional output .md file")
    args = parser.parse_args()
    asyncio.run(_export(args.case, args.out))


if __name__ == "__main__":
    main()
