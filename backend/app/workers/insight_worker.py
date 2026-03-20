import asyncio
import logging
from os import getenv

from app.db.session import SessionLocal
from app.services.insight_service import (
    InsightGenerationError,
    generate_insights_for_all_accounts,
)

logger = logging.getLogger(__name__)


def _parse_interval_minutes() -> int:
    raw_value = getenv("INSIGHTS_INTERVAL_MINUTES", "15")
    try:
        parsed = int(raw_value)
    except ValueError:
        parsed = 15
    return min(30, max(10, parsed))


def _parse_lookback_minutes() -> int:
    raw_value = getenv("INSIGHTS_LOOKBACK_MINUTES", "60")
    try:
        parsed = int(raw_value)
    except ValueError:
        parsed = 60
    return min(240, max(10, parsed))


class InsightWorker:
    def __init__(self) -> None:
        self.interval_minutes = _parse_interval_minutes()
        self.lookback_minutes = _parse_lookback_minutes()
        self._stop_event = asyncio.Event()

    async def run(self) -> None:
        while not self._stop_event.is_set():
            await asyncio.to_thread(self._generate_once)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.interval_minutes * 60,
                )
            except TimeoutError:
                continue

    def stop(self) -> None:
        self._stop_event.set()

    def _generate_once(self) -> None:
        db = SessionLocal()
        try:
            counts = generate_insights_for_all_accounts(
                db,
                lookback_minutes=self.lookback_minutes,
            )
            if counts:
                logger.info("Insights generated for accounts: %s", counts)
        except InsightGenerationError as exc:
            logger.warning("Insight generation failed: %s", exc)
        except Exception as exc:
            logger.exception("Unexpected insight generation error: %s", exc)
        finally:
            db.close()
