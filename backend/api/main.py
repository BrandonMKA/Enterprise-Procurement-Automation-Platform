from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes.extract import router as extract_router
from api.routes.orders import router as orders_router
from api.routes.templates import router as templates_router
from api.routes.emails import router as emails_router

from utils.logging_setup import setup_logging, get_logger

# ✅ Initialize logging FIRST
setup_logging()
logger = get_logger("main")

app = FastAPI(title="TE Connectivity PDF Reviewer API")

# ✅ Log startup
logger.info("🚀 Starting TE Connectivity PDF Reviewer API")

# ✅ CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("CORS middleware configured")

# ✅ Register routers with logging
app.include_router(extract_router, prefix="/api", tags=["extract"])
logger.info("Registered route: /api (extract)")

app.include_router(orders_router, prefix="/api", tags=["orders"])
logger.info("Registered route: /api (orders)")

app.include_router(templates_router, prefix="/api", tags=["templates"])
logger.info("Registered route: /api (templates)")

app.include_router(emails_router, prefix="/api", tags=["emails"])
logger.info("Registered route: /api (emails)")


# ✅ Health endpoint with logging
@app.get("/health")
def health():
    logger.debug("Health check endpoint called")
    return {"ok": True}


# ✅ Replace print with structured logging
logger.info("📍 REGISTERED ROUTES:")
for route in app.routes:
    methods = getattr(route, "methods", None)
    path = getattr(route, "path", None)
    logger.info(f"{methods} {path}")