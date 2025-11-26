"""FastAPI application entry point for Teams Task Extractor."""

import signal
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.config import settings
from src.services.polling_service import polling_service
from src.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager.

    Handles startup and shutdown events.
    """
    # Startup
    logger.info(
        "application_starting",
        version="1.0.0",
        api_port=settings.API_PORT,
        polling_interval=settings.POLLING_INTERVAL_SECONDS,
    )

    # Start polling service automatically
    try:
        polling_service.start()
        logger.info("polling_service_auto_started")
    except Exception as e:
        logger.error("failed_to_start_polling_on_startup", error=str(e), exc_info=True)

    yield

    # Shutdown
    logger.info("application_shutting_down")
    try:
        polling_service.stop()
        logger.info("polling_service_stopped_on_shutdown")
    except Exception as e:
        logger.error("failed_to_stop_polling_on_shutdown", error=str(e), exc_info=True)


# Create FastAPI application
app = FastAPI(
    title="Teams Task Extractor",
    description="Sistema de extracción automática de tareas desde reuniones Microsoft Teams",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint.

    Returns:
        Welcome message with API info
    """
    return {
        "message": "Teams Task Extractor API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
        "status": "/api/v1/status",
    }


def handle_shutdown_signal(signum, frame):
    """Handle shutdown signals gracefully.

    Args:
        signum: Signal number
        frame: Current stack frame
    """
    logger.info("shutdown_signal_received", signal=signum)
    polling_service.stop()
    sys.exit(0)


# Register signal handlers for graceful shutdown
signal.signal(signal.SIGINT, handle_shutdown_signal)
signal.signal(signal.SIGTERM, handle_shutdown_signal)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=settings.API_PORT,
        log_level=settings.LOG_LEVEL.lower(),
        reload=False,
    )
