import asyncio
import logging
from os import getenv

from app.db.session import SessionLocal
from app.services.metrics_service import (
    DEFAULT_AWS_REGION,
    MetricsCollectionError,
    collect_metrics_for_all_accounts,
)

logger = logging.getLogger(__name__)


def _parse_interval_minutes() -> int:
    raw_value = getenv("METRICS_COLLECTION_INTERVAL_MINUTES", "5")
    try:
        parsed = int(raw_value)
    except ValueError:
        parsed = 5
    return min(10, max(5, parsed))


class MetricsCollectorWorker:
    def __init__(self) -> None:
        self.interval_minutes = _parse_interval_minutes()
        self.region = getenv("METRICS_AWS_REGION", DEFAULT_AWS_REGION)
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
            counts = collect_metrics_for_all_accounts(
                db,
                window_minutes=self.interval_minutes,
                region=self.region,
            )
            if counts:
                logger.info("Metrics collected for accounts: %s", counts)
        except MetricsCollectionError as exc:
            logger.warning("Metrics collection failed: %s", exc)
        except Exception as exc:
            logger.exception("Unexpected metrics collection error: %s", exc)
        finally:
            db.close()
