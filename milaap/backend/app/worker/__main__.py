"""Run with ``python -m app.worker``."""

import asyncio

from app.worker.runner import run


async def main() -> None:
    await run(asyncio.Event())


if __name__ == "__main__":
    asyncio.run(main())
