from fastapi import APIRouter, HTTPException
from loguru import logger as LOG

from src.models import YieldAnalysisRequest, YieldAnalysisResponse
from src.llm_service import analyze_yield_with_llm
from src.utils import generate_data_summary, format_top_pools


router = APIRouter()
router_paid = APIRouter()


@router.post("/api/yield-analysis", response_model=YieldAnalysisResponse)
async def analyze_yield(request: YieldAnalysisRequest):
    """
    Analyze DeFi yields based on natural language question.
    Uses LLM function calling to interpret the question and fetch relevant data.
    """
    LOG.info(f"Received yield analysis request: '{request.question}'")
    try:
        # Use LLM to analyze the question and get results
        function_name, function_args, function_result, analysis = analyze_yield_with_llm(request.question)
        
        # Generate response
        if function_name == "get_defilama_pools":
            raw_data_summary = generate_data_summary(function_result)
            top_pools = format_top_pools(function_result)
            LOG.info(f"Generated response with {len(top_pools)} top pools")
        else:
            # For get_defilama_chains, just list the chains
            raw_data_summary = f"Found {len(function_result)} available chains: {', '.join(function_result[:10])}{'...' if len(function_result) > 10 else ''}"
            top_pools = []
            LOG.info(f"Generated response with {len(function_result)} chains")
        
        LOG.info(f"Successfully completed yield analysis request for: '{request.question}'")
        return YieldAnalysisResponse(
            question=request.question,
            function_called=function_name,
            parameters_used=function_args,
            analysis=analysis,
            raw_data_summary=raw_data_summary,
            top_pools=top_pools
        )
        
    except ValueError as e:
        LOG.warning(f"Invalid request: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        LOG.error(f"Error processing yield analysis request: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router_paid.post("/api/yield-analysis-paid", response_model=YieldAnalysisResponse)
async def analyze_yield_paid(request: YieldAnalysisRequest):
    """
    PAID endpoint: Analyze DeFi yields based on natural language question.
    Requires payment via x402 protocol.
    Uses LLM function calling to interpret the question and fetch relevant data.
    """
    LOG.info(f"Received PAID yield analysis request: '{request.question}'")
    try:
        # Use LLM to analyze the question and get results
        function_name, function_args, function_result, analysis = analyze_yield_with_llm(request.question)
        
        # Generate response
        if function_name == "get_defilama_pools":
            raw_data_summary = generate_data_summary(function_result)
            top_pools = format_top_pools(function_result)
            LOG.info(f"Generated response with {len(top_pools)} top pools")
        else:
            # For get_defilama_chains, just list the chains
            raw_data_summary = f"Found {len(function_result)} available chains: {', '.join(function_result[:10])}{'...' if len(function_result) > 10 else ''}"
            top_pools = []
            LOG.info(f"Generated response with {len(function_result)} chains")
        
        LOG.info(f"Successfully completed PAID yield analysis request for: '{request.question}'")
        return YieldAnalysisResponse(
            question=request.question,
            function_called=function_name,
            parameters_used=function_args,
            analysis=analysis,
            raw_data_summary=raw_data_summary,
            top_pools=top_pools
        )
        
    except ValueError as e:
        LOG.warning(f"Invalid request: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        LOG.error(f"Error processing yield analysis request: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def root():
    """Health check endpoint"""
    LOG.debug("Health check endpoint called")
    return {
        "status": "online",
        "message": "DeFi Yield Analysis AI Agent",
        "endpoints": {
            "free": "POST /api/yield-analysis",
            "paid_x402": "POST /api/yield-analysis-paid"
        }
    }

