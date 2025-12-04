from typing import List, Dict
from src.models import PoolData


def generate_data_summary(pools: List[Dict]) -> str:
    """Generate natural language summary of pool data"""
    if not pools:
        return "No pools found matching the criteria."
    
    # Calculate statistics
    num_pools = len(pools)
    apys = [p.get("apy", 0) for p in pools if p.get("apy")]
    tvls = [p.get("tvlUsd", 0) for p in pools if p.get("tvlUsd")]
    
    min_apy = min(apys) if apys else 0
    max_apy = max(apys) if apys else 0
    avg_apy = sum(apys) / len(apys) if apys else 0
    
    min_tvl = min(tvls) if tvls else 0
    max_tvl = max(tvls) if tvls else 0
    total_tvl = sum(tvls) if tvls else 0
    
    # Protocol distribution
    protocol_counts = {}
    protocol_tvls = {}
    for pool in pools:
        protocol = pool.get("project", "Unknown")
        protocol_counts[protocol] = protocol_counts.get(protocol, 0) + 1
        protocol_tvls[protocol] = protocol_tvls.get(protocol, 0) + pool.get("tvlUsd", 0)
    
    top_protocols = sorted(protocol_tvls.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Build summary
    summary = f"Found {num_pools} pools matching the criteria. "
    summary += f"APY ranges from {min_apy:.2f}% to {max_apy:.2f}% with an average of {avg_apy:.2f}%. "
    summary += f"TVL ranges from ${min_tvl:,.0f} to ${max_tvl:,.0f} with a total of ${total_tvl:,.0f}. "
    
    if top_protocols:
        protocol_details = ", ".join([
            f"{name} ({protocol_counts[name]} pools, ${tvl:,.0f} TVL)" 
            for name, tvl in top_protocols[:3]
        ])
        summary += f"Top protocols are {protocol_details}."
    
    return summary


def format_top_pools(pools: List[Dict], limit: int = 10) -> List[PoolData]:
    """Format and sort top pools by APY"""
    sorted_pools = sorted(pools, key=lambda x: x.get("apy", 0), reverse=True)[:limit]
    
    formatted_pools = []
    for pool in sorted_pools:
        formatted_pools.append(PoolData(
            protocol=pool.get("project", "Unknown"),
            pool=pool.get("symbol", "Unknown"),
            chain=pool.get("chain", "Unknown"),
            apy=round(pool.get("apy", 0), 2),
            tvl=round(pool.get("tvlUsd", 0), 2),
            symbol=pool.get("symbol", "Unknown")
        ))
    
    return formatted_pools

