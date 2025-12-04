from typing import Optional, List, Dict
import requests
from loguru import logger as LOG


def get_defilama_pools(chain: Optional[str] = None, min_tvl: Optional[float] = None, min_apy: Optional[float] = None) -> List[Dict]:
    """Fetch yield pools from DeFiLlama API with optional filters"""
    # Set default minimum TVL to $1M to filter out low-quality pools
    if min_tvl is None:
        min_tvl = 1_000_000
    LOG.info(f"Fetching DeFiLlama pools with filters: chain={chain}, min_tvl={min_tvl}, min_apy={min_apy}")
    try:
        response = requests.get("https://yields.llama.fi/pools", timeout=30)
        response.raise_for_status()
        data = response.json()
        
        pools = data.get("data", [])
        LOG.info(f"Retrieved {len(pools)} total pools from DeFiLlama API")
        
        # Apply filters
        filtered_pools = []
        for pool in pools:
            # Skip pools with missing data
            if pool.get("apy") is None or pool.get("tvlUsd") is None:
                continue
                
            # Chain filter (case-insensitive)
            if chain and pool.get("chain", "").lower() != chain.lower():
                continue
            
            # Min TVL filter
            if min_tvl and pool.get("tvlUsd", 0) < min_tvl:
                continue
            
            # Min APY filter
            if min_apy and pool.get("apy", 0) < min_apy:
                continue
            
            filtered_pools.append(pool)
        
        LOG.info(f"Filtered down to {len(filtered_pools)} pools matching criteria")
        return filtered_pools
    except Exception as e:
        LOG.error(f"Error fetching DeFiLlama pools: {str(e)}")
        raise Exception(f"Error fetching DeFiLlama pools: {str(e)}")


def get_defilama_chains() -> List[str]:
    """Get list of available chains from DeFiLlama"""
    LOG.info("Fetching available chains from DeFiLlama")
    try:
        response = requests.get("https://yields.llama.fi/pools", timeout=30)
        response.raise_for_status()
        data = response.json()
        
        pools = data.get("data", [])
        chains = list(set([pool.get("chain") for pool in pools if pool.get("chain")]))
        chains.sort()
        
        LOG.info(f"Found {len(chains)} available chains")
        return chains
    except Exception as e:
        LOG.error(f"Error fetching DeFiLlama chains: {str(e)}")
        raise Exception(f"Error fetching DeFiLlama chains: {str(e)}")

