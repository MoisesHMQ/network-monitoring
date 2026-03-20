import asyncio
import logging
from os import getenv

from app.db.session import SessionLocal
from app.services.cost_service import CostAnalysisError, collect_daily_costs_for_all_accounts

logger = logging.getLogger(__name__)


def _parse_interval_minutes() -> int:
    raw_value = getenv("COST_COLLECTION_INTERVAL_MINUTES", "60")
    try:
        parsed = int(raw_value)
    except ValueError:
        parsed = 60
    return min(720, max(30, parsed))


def _parse_lookback_days() -> int:
    raw_value = getenv("COST_COLLECTION_LOOKBACK_DAYS", "2")
    try:
        parsed = int(raw_value)
    except ValueError:
        parsed = 2
    return min(30, max(1, parsed))


class CostWorker:
    def __init__(self) -> None:
        self.interval_minutes = _parse_interval_minutes()
        self.lookback_days = _parse_lookback_days()
        self._stop_event = asyncio.Event()

    async def run(self) -> None:
        while not self._stop_event.is_set():
            await asyncio.to_thread(self._collect_once)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.interval_minutes * 60,
                )
            except TimeoutError:
                continue

    def stop(self) -> None:
        self._stop_event.set()

    def _collect_once(self) -> None:
        db = SessionLocal()
        try:
            counts = collect_daily_costs_for_all_accounts(
                db,
                days=self.lookback_days,
            )
            if counts:
                logger.info("Daily costs collected for accounts: %s", counts)
        except CostAnalysisError as exc:
            logger.warning("Cost collection failed: %s", exc)
        except Exception as exc:
            logger.exception("Unexpected cost collection error: %s", exc)
        finally:
            db.close()
