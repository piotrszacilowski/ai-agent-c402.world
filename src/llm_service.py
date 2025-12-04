import json
import time
from typing import Dict, Any
from openai import OpenAI
from loguru import logger as LOG

from src.config import OPENAI_API_KEY
from src.defilama import get_defilama_pools, get_defilama_chains


# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# LLM Function Definitions
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_defilama_pools",
            "description": "Fetch yield pools from DeFiLlama API with optional filters. Returns a list of pools with APY, TVL, protocol, chain, and other details.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chain": {
                        "type": "string",
                        "description": "Blockchain name (e.g., 'Ethereum', 'Arbitrum', 'Polygon'). Case-insensitive."
                    },
                    "min_tvl": {
                        "type": "number",
                        "description": "Minimum Total Value Locked (TVL) in USD. Defaults to $1M if not specified. Use higher values (e.g., $5M-$10M) for safer, more established pools."
                    },
                    "min_apy": {
                        "type": "number",
                        "description": "Minimum Annual Percentage Yield (APY) as a percentage (e.g., 10 for 10%)."
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_defilama_chains",
            "description": "Get a list of all available blockchain networks in the DeFiLlama database. Use this when the user asks about available chains or which chains to consider.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    }
]

SYSTEM_PROMPT = """You are a DeFi yield analysis assistant. Your job is to:
1. Interpret user questions about DeFi yields
2. Call the appropriate function with smart parameters
3. Provide SHORT, concise TL;DR analysis

When calling functions:
- Extract relevant parameters from the user's question (chain, min_tvl, min_apy)
- Default minimum TVL is $1M (filters out low-quality pools automatically)
- For "safe" or "established" pools, use higher TVL thresholds (e.g., $5M-$10M+)
- Consider user intent (e.g., "best" means highest APY, "safe" means high TVL)

When analyzing results:
- Keep it BRIEF and concise (3-4 sentences max)
- List top 3 opportunities with APY and protocol
- Add ONE sentence about risk level
- NO lengthy explanations - just key facts"""


def execute_function(function_name: str, function_args: Dict) -> Any:
    """Execute the requested function with given arguments"""
    LOG.info(f"Executing function: {function_name} with args: {function_args}")
    if function_name == "get_defilama_pools":
        return get_defilama_pools(
            chain=function_args.get("chain"),
            min_tvl=function_args.get("min_tvl"),
            min_apy=function_args.get("min_apy")
        )
    elif function_name == "get_defilama_chains":
        return get_defilama_chains()
    else:
        LOG.error(f"Unknown function requested: {function_name}")
        raise ValueError(f"Unknown function: {function_name}")


def analyze_yield_with_llm(question: str) -> tuple[str, Dict, Any, str]:
    """
    Analyze yield question using LLM with function calling.
    Returns: (function_name, function_args, function_result, analysis)
    """
    start_time = time.time()
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question}
    ]
    
    # First LLM call - function calling
    LOG.info("Sending question to LLM for function calling interpretation")
    llm_start = time.time()
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        tools=TOOLS,
        tool_choice="auto"
    )
    llm_duration = time.time() - llm_start
    LOG.info(f"⏱️  LLM function calling took {llm_duration:.2f}s")
    
    response_message = response.choices[0].message
    
    # Check if LLM wants to call a function
    if not response_message.tool_calls:
        LOG.warning(f"LLM did not request any function calls for question: '{question}'")
        raise ValueError("Could not interpret the question. Please be more specific about what you're looking for.")
    
    # Execute the function call
    tool_call = response_message.tool_calls[0]
    function_name = tool_call.function.name
    function_args = json.loads(tool_call.function.arguments)
    LOG.info(f"LLM requested function: {function_name} with arguments: {function_args}")
    
    # Execute function
    func_start = time.time()
    function_result = execute_function(function_name, function_args)
    func_duration = time.time() - func_start
    LOG.info(f"⏱️  Function execution took {func_duration:.2f}s")
    
    # Step 2: Send function results back to LLM for analysis
    messages.append(response_message)
    messages.append({
        "role": "tool",
        "tool_call_id": tool_call.id,
        "name": function_name,
        "content": json.dumps(function_result[:50] if isinstance(function_result, list) else function_result)  # Limit data sent to LLM
    })
    
    # Second LLM call - analysis
    LOG.info("Sending function results to LLM for analysis")
    analysis_start = time.time()
    analysis_response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages + [{
            "role": "user",
            "content": """Provide a SHORT TL;DR analysis (max 3-4 sentences):
1. List top 3 pools: Protocol, Token, APY%
2. One sentence about overall risk level
3. Brief recommendation

Keep it concise - no lengthy explanations."""
        }]
    )
    analysis_duration = time.time() - analysis_start
    LOG.info(f"⏱️  LLM analysis took {analysis_duration:.2f}s")
    
    analysis = analysis_response.choices[0].message.content
    
    total_duration = time.time() - start_time
    LOG.info(f"⏱️  Total request took {total_duration:.2f}s (LLM: {llm_duration + analysis_duration:.2f}s, Function: {func_duration:.2f}s)")
    
    return function_name, function_args, function_result, analysis

