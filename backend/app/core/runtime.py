import asyncio
import sys
from collections.abc import Coroutine
from typing import Any


def run(coro: Coroutine[Any, Any, Any]) -> Any:
    """asyncio.run; Windows'da SelectorEventLoop bilan (psycopg async Proactor bilan ishlamaydi).

    Serverda (Linux) oddiy asyncio.run bilan bir xil.
    """
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    return asyncio.run(coro)
