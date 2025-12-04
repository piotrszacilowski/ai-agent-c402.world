from pydantic import BaseModel
from typing import Dict, Any, List


class YieldAnalysisRequest(BaseModel):
    question: str


class PoolData(BaseModel):
    protocol: str
    pool: str
    chain: str
    apy: float
    tvl: float
    symbol: str


class YieldAnalysisResponse(BaseModel):
    question: str
    function_called: str
    parameters_used: Dict[str, Any]
    analysis: str
    raw_data_summary: str
    top_pools: List[PoolData]

