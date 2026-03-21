import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.accounts import router as accounts_router
from app.api.alerts import router as alerts_router
from app.api.costs import router as costs_router
from app.api.insights import router as insights_router
from app.api.logs import router as logs_router
from app.api.metrics import router as metrics_router
from app.db.session import Base, engine
from app.models.account import Account  # noqa: F401
from app.models.alert import Alert  # noqa: F401
from app.models.cost import Cost  # noqa: F401
from app.models.insight import Insight  # noqa: F401
from app.models.metric import Metric  # noqa: F401
from app.workers.cost_worker import CostWorker
from app.workers.insight_worker import InsightWorker
from app.workers.metrics_collector import MetricsCollectorWorker

metrics_worker: MetricsCollectorWorker | None = None
metrics_worker_task: asyncio.Task | None = None
cost_worker: CostWorker | None = None
cost_worker_task: asyncio.Task | None = None
insight_worker: InsightWorker | None = None
insight_worker_task: asyncio.Task | None = None

app = FastAPI(
    title="Network Monitoring API",
    description="API for AWS account onboarding and infrastructure monitoring.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    global metrics_worker, metrics_worker_task, cost_worker, cost_worker_task, insight_worker, insight_worker_task
    Base.metadata.create_all(bind=engine)
    metrics_worker = MetricsCollectorWorker()
    metrics_worker_task = asyncio.create_task(metrics_worker.run())
    cost_worker = CostWorker()
    cost_worker_task = asyncio.create_task(cost_worker.run())
    insight_worker = InsightWorker()
    insight_worker_task = asyncio.create_task(insight_worker.run())


@app.on_event("shutdown")
async def on_shutdown() -> None:
    if metrics_worker:
        metrics_worker.stop()
    if cost_worker:
        cost_worker.stop()
    if insight_worker:
        insight_worker.stop()
    if metrics_worker_task:
        await metrics_worker_task
    if cost_worker_task:
        await cost_worker_task
    if insight_worker_task:
        await insight_worker_task


@app.get("/health", tags=["health"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(accounts_router)
app.include_router(metrics_router)
app.include_router(alerts_router)
app.include_router(costs_router)
app.include_router(insights_router)
app.include_router(logs_router)
