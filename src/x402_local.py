"""
Local x402 payment verification middleware for FastAPI.
Supports Celo and any EVM network without requiring an external facilitator.
Includes asynchronous on-chain settlement via EIP-3009.
"""
import json
import time
import base64
import asyncio
from typing import Optional
from fastapi import Request, Response
from eth_account import Account
from eth_account.messages import encode_typed_data
from web3 import Web3
from loguru import logger as LOG

from src.config import PAYMENT_ADDRESS, PAYMENT_NETWORK, PAYMENT_PRICE


def price_to_usdc_amount(price: str) -> int:
    """Convert price string like '$0.01' to USDC amount (6 decimals)"""
    amount = float(price.replace("$", ""))
    return int(amount * 1_000_000)


def get_chain_id(network: str) -> int:
    """Get chain ID for network"""
    chain_ids = {
        "celo": 42220,
        "celo-sepolia": 11142220,
        "base": 8453,
        "base-sepolia": 84532,
        "avalanche": 43114,
        "avalanche-fuji": 43113,
    }
    return chain_ids.get(network, 1)


def get_usdc_address(network: str) -> str:
    """Get USDC contract address for network"""
    usdc_addresses = {
        "celo": "0xcebA9300f2b948710d2653dD7B07f33A8B32118C",
        "celo-sepolia": "0x01C5C0122039549AD1493B8220cABEdD739BC44E",
        "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        "base-sepolia": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        "avalanche": "0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E",
        "avalanche-fuji": "0x5425890298aed601595a70AB815c96711a31Bc65",
    }
    return usdc_addresses.get(network, "")


def get_rpc_url(network: str) -> str:
    """Get RPC URL for network"""
    rpc_urls = {
        "celo": "https://forno.celo.org",
        "celo-sepolia": "https://celo-sepolia.drpc.org",
        "base": "https://mainnet.base.org",
        "base-sepolia": "https://sepolia.base.org",
        "avalanche": "https://api.avax.network/ext/bc/C/rpc",
        "avalanche-fuji": "https://api.avax-test.network/ext/bc/C/rpc",
    }
    return rpc_urls.get(network, "")


# USDC EIP-3009 ABI (transferWithAuthorization function)
# This function allows anyone to submit, unlike receiveWithAuthorization
USDC_TRANSFER_ABI = [{
    "inputs": [
        {"name": "from", "type": "address"},
        {"name": "to", "type": "address"},
        {"name": "value", "type": "uint256"},
        {"name": "validAfter", "type": "uint256"},
        {"name": "validBefore", "type": "uint256"},
        {"name": "nonce", "type": "bytes32"},
        {"name": "v", "type": "uint8"},
        {"name": "r", "type": "bytes32"},
        {"name": "s", "type": "bytes32"}
    ],
    "name": "transferWithAuthorization",
    "outputs": [],
    "stateMutability": "nonpayable",
    "type": "function"
}]


async def settle_payment_onchain(payment_payload: dict, network: str) -> Optional[str]:
    """
    Submit payment to blockchain asynchronously.
    Returns transaction hash if successful, None if failed or disabled.
    """
    try:
        import os
        
        # Check if settlement is enabled (requires SETTLEMENT_PRIVATE_KEY)
        settlement_key = os.getenv("SETTLEMENT_PRIVATE_KEY")
        if not settlement_key:
            LOG.info("⚠️  On-chain settlement disabled (no SETTLEMENT_PRIVATE_KEY)")
            return None
        
        LOG.info("🔗 Starting on-chain settlement...")
        
        # Get network details
        rpc_url = get_rpc_url(network)
        usdc_address = get_usdc_address(network)
        
        if not rpc_url or not usdc_address:
            LOG.error(f"Network {network} not configured for settlement")
            return None
        
        # Connect to blockchain
        w3 = Web3(Web3.HTTPProvider(rpc_url))
        if not w3.is_connected():
            LOG.error(f"Failed to connect to {network} RPC")
            return None
        
        # Get settlement account
        settlement_account = Account.from_key(settlement_key)
        LOG.info(f"Settlement account: {settlement_account.address}")
        
        # Get USDC contract
        usdc_contract = w3.eth.contract(
            address=Web3.to_checksum_address(usdc_address),
            abi=USDC_TRANSFER_ABI
        )
        
        # Extract payment details
        auth = payment_payload['payload']['authorization']
        signature = payment_payload['payload']['signature']
        
        # Parse signature into v, r, s
        sig_bytes = bytes.fromhex(signature[2:] if signature.startswith('0x') else signature)
        r = sig_bytes[:32]
        s = sig_bytes[32:64]
        v = sig_bytes[64]
        
        # Convert nonce to bytes32
        nonce_hex = auth['nonce'][2:] if auth['nonce'].startswith('0x') else auth['nonce']
        nonce = bytes.fromhex(nonce_hex)
        
        # Build transaction using transferWithAuthorization (allows any caller)
        tx = usdc_contract.functions.transferWithAuthorization(
            Web3.to_checksum_address(auth['from']),
            Web3.to_checksum_address(auth['to']),
            int(auth['value']),
            int(auth['validAfter']),
            int(auth['validBefore']),
            nonce,
            v,
            r,
            s
        ).build_transaction({
            'from': settlement_account.address,
            'nonce': w3.eth.get_transaction_count(settlement_account.address),
            'gas': 200000,  # Estimate
            'gasPrice': w3.eth.gas_price,
        })
        
        # Sign and send transaction
        signed_tx = settlement_account.sign_transaction(tx)
        tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        tx_hash_hex = tx_hash.hex()
        
        LOG.info(f"✅ Settlement transaction submitted: {tx_hash_hex}")
        LOG.info(f"🔍 Explorer: {get_explorer_url(network, tx_hash_hex)}")
        
        return tx_hash_hex
        
    except Exception as e:
        LOG.error(f"❌ Settlement failed: {e}")
        return None


def get_explorer_url(network: str, tx_hash: str) -> str:
    """Get block explorer URL for transaction"""
    explorers = {
        "celo": f"https://celoscan.io/tx/{tx_hash}",
        "celo-sepolia": f"https://sepolia.celoscan.io/tx/{tx_hash}",
        "base": f"https://basescan.org/tx/{tx_hash}",
        "base-sepolia": f"https://sepolia.basescan.org/tx/{tx_hash}",
        "avalanche": f"https://snowtrace.io/tx/{tx_hash}",
        "avalanche-fuji": f"https://testnet.snowtrace.io/tx/{tx_hash}",
    }
    return explorers.get(network, f"Transaction: {tx_hash}")


def decode_payment(payment_header: str) -> dict:
    """Decode base64 payment payload"""
    try:
        decoded = base64.b64decode(payment_header)
        return json.loads(decoded)
    except Exception as e:
        LOG.error(f"Failed to decode payment header: {e}")
        raise ValueError(f"Invalid payment header format: {e}")


def verify_payment_signature(payment_payload: dict, network: str, pay_to: str, expected_amount: int) -> bool:
    """
    Verify payment signature using EIP-3009 TransferWithAuthorization.
    Returns True if payment is valid.
    """
    try:
        # Extract authorization and signature
        auth = payment_payload['payload']['authorization']
        signature = payment_payload['payload']['signature']
        
        LOG.info(f"Verifying payment from {auth['from']} to {auth['to']} for {auth['value']} wei")
        
        # Get USDC contract address for this network
        usdc_contract = get_usdc_address(network)
        chain_id = get_chain_id(network)
        
        # Convert nonce from hex string to bytes
        nonce_hex = auth['nonce']
        if nonce_hex.startswith('0x'):
            nonce_hex = nonce_hex[2:]
        nonce_bytes = bytes.fromhex(nonce_hex)
        
        # Reconstruct the EIP-712 typed data
        typed_data = {
            "types": {
                "EIP712Domain": [
                    {"name": "name", "type": "string"},
                    {"name": "version", "type": "string"},
                    {"name": "chainId", "type": "uint256"},
                    {"name": "verifyingContract", "type": "address"},
                ],
                "TransferWithAuthorization": [
                    {"name": "from", "type": "address"},
                    {"name": "to", "type": "address"},
                    {"name": "value", "type": "uint256"},
                    {"name": "validAfter", "type": "uint256"},
                    {"name": "validBefore", "type": "uint256"},
                    {"name": "nonce", "type": "bytes32"},
                ]
            },
            "primaryType": "TransferWithAuthorization",
            "domain": {
                "name": "USDC",
                "version": "2",
                "chainId": chain_id,
                "verifyingContract": usdc_contract,
            },
            "message": {
                "from": auth["from"],
                "to": auth["to"],
                "value": int(auth["value"]),
                "validAfter": int(auth["validAfter"]),
                "validBefore": int(auth["validBefore"]),
                "nonce": nonce_bytes,
            },
        }
        
        # Recover signer from signature
        signable_message = encode_typed_data(full_message=typed_data)
        signer = Account.recover_message(signable_message, signature=signature)
        
        LOG.info(f"Recovered signer: {signer}")
        
        # Verify signer matches 'from' address
        if signer.lower() != auth["from"].lower():
            LOG.error(f"Signer mismatch: {signer} != {auth['from']}")
            return False
        
        # Verify payment is to correct address
        if auth["to"].lower() != pay_to.lower():
            LOG.error(f"Payment address mismatch: {auth['to']} != {pay_to}")
            return False
        
        # Verify amount matches or exceeds expected
        if int(auth["value"]) < expected_amount:
            LOG.error(f"Amount too low: {auth['value']} < {expected_amount}")
            return False
        
        # Verify timestamp validity
        current_time = int(time.time())
        if current_time < int(auth["validAfter"]):
            LOG.error(f"Payment not yet valid: {current_time} < {auth['validAfter']}")
            return False
        if current_time > int(auth["validBefore"]):
            LOG.error(f"Payment expired: {current_time} > {auth['validBefore']}")
            return False
        
        LOG.info("✅ Payment signature verified successfully")
        return True
        
    except Exception as e:
        LOG.error(f"Payment verification error: {e}")
        return False


async def settle_payment_async(payment_payload: dict, network: str):
    """Background task wrapper for payment settlement"""
    try:
        tx_hash = await settle_payment_onchain(payment_payload, network)
        if tx_hash:
            LOG.info(f"💰 Payment settled successfully: {tx_hash}")
        else:
            LOG.info("ℹ️  Payment settlement skipped or failed")
    except Exception as e:
        LOG.error(f"❌ Background settlement error: {e}")


async def local_x402_middleware(request: Request, call_next):
    """
    FastAPI middleware for local x402 payment verification.
    Supports Celo and other EVM networks without external facilitator.
    """
    # Only apply to paid endpoint
    if request.url.path != "/api/yield-analysis-paid":
        return await call_next(request)
    
    # Check for X-PAYMENT header
    payment_header = request.headers.get("x-payment")
    
    if not payment_header:
        # Return 402 with payment requirements
        LOG.info("No payment header provided, returning 402")
        return return_402_payment_required()
    
    # Verify payment locally
    try:
        LOG.info("Verifying payment locally (no facilitator)")
        
        payment_payload = decode_payment(payment_header)
        expected_amount = price_to_usdc_amount(PAYMENT_PRICE)
        
        if verify_payment_signature(
            payment_payload,
            PAYMENT_NETWORK,
            PAYMENT_ADDRESS,
            expected_amount
        ):
            LOG.info("✅ Payment verified, processing request")
            
            # Start async settlement in background (don't wait for it)
            asyncio.create_task(
                settle_payment_async(payment_payload, PAYMENT_NETWORK)
            )
            
            # Payment valid, process request immediately
            response = await call_next(request)
            return response
        else:
            LOG.warning("❌ Payment verification failed")
            return return_402_invalid_payment("Payment verification failed")
            
    except Exception as e:
        LOG.error(f"Payment processing error: {e}")
        return return_402_invalid_payment(f"Payment error: {str(e)}")


def return_402_payment_required() -> Response:
    """Return 402 Payment Required response"""
    usdc_contract = get_usdc_address(PAYMENT_NETWORK)
    amount = price_to_usdc_amount(PAYMENT_PRICE)
    
    payment_info = {
        "x402Version": 1,
        "accepts": [{
            "scheme": "exact",
            "network": PAYMENT_NETWORK,
            "maxAmountRequired": str(amount),
            "resource": "http://localhost:8000/api/yield-analysis-paid",
            "description": "",
            "mimeType": "",
            "outputSchema": {
                "input": {
                    "type": "http",
                    "method": "POST",
                    "discoverable": True
                },
                "output": None
            },
            "payTo": PAYMENT_ADDRESS,
            "maxTimeoutSeconds": 60,
            "asset": usdc_contract,
            "extra": {
                "name": "USDC",
                "version": "2"
            }
        }],
        "error": "No X-PAYMENT header provided"
    }
    
    return Response(
        content=json.dumps(payment_info),
        status_code=402,
        media_type="application/json",
        headers={"Content-Type": "application/json"}
    )


def return_402_invalid_payment(reason: str = "Invalid payment") -> Response:
    """Return 402 for invalid payment"""
    payment_info = {
        "x402Version": 1,
        "accepts": [],
        "error": reason
    }
    
    return Response(
        content=json.dumps(payment_info),
        status_code=402,
        media_type="application/json",
        headers={"Content-Type": "application/json"}
    )

