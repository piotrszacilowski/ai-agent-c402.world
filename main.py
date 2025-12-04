import os
from fastapi import FastAPI
from loguru import logger as LOG

from src.api import router, router_paid
from src.config import PAYMENT_NETWORK, PAYMENT_PRICE
from src.x402_local import local_x402_middleware

os.makedirs("logs", exist_ok=True)

LOG.add("logs/defi_agent.log", rotation="500 MB", retention="10 days", level="INFO")

app = FastAPI(title="DeFi Yield Analysis AI Agent")

app.include_router(router)

app.middleware("http")(local_x402_middleware)
app.include_router(router_paid)

LOG.info(f"DeFi Yield Analysis AI Agent initialized with LOCAL x402 verification (Price: {PAYMENT_PRICE}, Network: {PAYMENT_NETWORK})")
LOG.info("✅ Local verification enabled - supports Celo without external facilitator")

if __name__ == "__main__":
    import uvicorn
    LOG.info("Starting DeFi Yield Analysis AI Agent on http://0.0.0.0:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
