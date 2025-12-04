#!/usr/bin/env python3
"""
Script to pay and query the x402 protected endpoint.
Requires PRIVATE_KEY in environment variable.

Supports multiple networks: Celo Sepolia, Base Sepolia, Avalanche Fuji, etc.
Automatically detects network from payment response.

Usage:
    export PRIVATE_KEY=0x...  # Wallet with USDC on the required network
    python pay_and_query.py "What are the best yields on Ethereum?"
    python pay_and_query.py "What is the best yield on Hyperliquid?"

Note: Make sure your wallet has USDC on Celo Sepolia testnet
      USDC Contract: 0x01C5C0122039549AD1493B8220cABEdD739BC44E
"""

import os
import sys
import json
import time
import secrets
import base64
from web3 import Web3
from eth_account import Account
import requests
from dotenv import load_dotenv

load_dotenv()

# Configuration
API_URL = os.getenv("API_URL", "https://agent.szacilowski.xyz/api/yield-analysis-paid")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
# Network is auto-detected from API response (supports all networks in EVM_NETWORK_TO_CHAIN_ID)


def get_payment_instructions(url: str, question: str) -> dict:
    """Get 402 payment instructions from the API"""
    print("🔍 Getting payment instructions...")
    
    response = requests.post(
        url,
        json={"question": question},
        headers={"Content-Type": "application/json"}
    )
    
    if response.status_code != 402:
        print(f"❌ Expected 402 but got {response.status_code}")
        print(response.text)
        return None
    
    payment_info = response.json()
    print(f"✅ Payment required: {payment_info['accepts'][0]['maxAmountRequired']} wei")
    return payment_info


def sign_payment(payment_info: dict, private_key: str) -> str:
    """Sign the payment using EIP-3009 (ReceiveWithAuthorization) format"""
    print("✍️  Signing payment...")
    
    # Get account from private key
    if not private_key.startswith('0x'):
        private_key = '0x' + private_key
    
    account = Account.from_key(private_key)
    print(f"📍 Using address: {account.address}")
    
    # Extract payment details
    accept = payment_info['accepts'][0]
    
    # Map network to chain ID (dynamically detect from response)
    network_to_chain_id = {
        "base-sepolia": 84532,
        "base": 8453,
        "celo-sepolia": 11142220,
        "celo": 42220,
        "avalanche-fuji": 43113,
        "avalanche": 43114,
    }
    
    network = accept.get('network', 'celo-sepolia')
    chain_id = network_to_chain_id.get(network, 11142220)
    
    print(f"🌐 Network: {network} (Chain ID: {chain_id})")
    
    # Create nonce
    nonce = secrets.token_bytes(32)
    nonce_hex = nonce.hex()
    
    # Create timestamps
    valid_after = str(int(time.time()) - 60)  # 60 seconds before
    valid_before = str(int(time.time()) + accept['maxTimeoutSeconds'])
    
    # Build EIP-3009 authorization
    authorization = {
        "from": account.address,
        "to": accept['payTo'],
        "value": accept['maxAmountRequired'],
        "validAfter": valid_after,
        "validBefore": valid_before,
        "nonce": nonce_hex,
    }
    
    # EIP-712 typed data for TransferWithAuthorization
    typed_data = {
        "types": {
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
            "name": accept['extra']['name'],
            "version": accept['extra']['version'],
            "chainId": chain_id,
            "verifyingContract": accept['asset'],
        },
        "message": {
            "from": authorization["from"],
            "to": authorization["to"],
            "value": int(authorization["value"]),
            "validAfter": int(authorization["validAfter"]),
            "validBefore": int(authorization["validBefore"]),
            "nonce": nonce,
        },
    }
    
    # Sign the typed data
    signed_message = account.sign_typed_data(
        domain_data=typed_data["domain"],
        message_types=typed_data["types"],
        message_data=typed_data["message"],
    )
    
    signature = signed_message.signature.hex()
    if not signature.startswith("0x"):
        signature = f"0x{signature}"
    
    # Build payment payload
    payment_payload = {
        "x402Version": payment_info['x402Version'],
        "scheme": accept['scheme'],
        "network": accept['network'],
        "payload": {
            "signature": signature,
            "authorization": {
                "from": authorization["from"],
                "to": authorization["to"],
                "value": authorization["value"],
                "validAfter": authorization["validAfter"],
                "validBefore": authorization["validBefore"],
                "nonce": f"0x{nonce_hex}",
            },
        },
    }
    
    # Encode as base64 (x402 format)
    payment_json = json.dumps(payment_payload)
    payment_b64 = base64.b64encode(payment_json.encode()).decode()
    
    print(f"✅ Payment signed by {account.address}")
    return payment_b64


def make_paid_request(url: str, question: str, payment_header: str) -> dict:
    """Make request with X-PAYMENT header"""
    print("💳 Making paid request...")
    
    response = requests.post(
        url,
        json={"question": question},
        headers={
            "Content-Type": "application/json",
            "X-PAYMENT": payment_header
        }
    )
    
    if response.status_code == 200:
        print("✅ Payment accepted! Got response.")
        return response.json()
    else:
        print(f"❌ Request failed with status {response.status_code}")
        print(response.text)
        return None


def main():
    """Main function to pay and query the API"""
    
    # Check for private key
    if not PRIVATE_KEY:
        print("❌ Error: PRIVATE_KEY environment variable not set")
        print("\nUsage:")
        print("  export PRIVATE_KEY=0xyour_private_key_here")
        print("  python pay_and_query.py 'Your question here'")
        sys.exit(1)
    
    # Get question from command line or use default
    if len(sys.argv) > 1:
        question = sys.argv[1]
    else:
        question = "What are the best yields on Ethereum?"
    
    print(f"\n🚀 DeFi Yield Analysis Payment Script")
    print(f"📍 API: {API_URL}")
    print(f"❓ Question: {question}\n")
    
    # Step 1: Get payment instructions
    payment_info = get_payment_instructions(API_URL, question)
    if not payment_info:
        sys.exit(1)
    
    # Step 2: Sign the payment
    payment_header = sign_payment(payment_info, PRIVATE_KEY)
    
    # Step 3: Make paid request
    result = make_paid_request(API_URL, question, payment_header)
    
    if result:
        print("\n" + "="*60)
        print("📊 RESULTS")
        print("="*60)
        print(f"\n💬 Analysis:\n{result['analysis']}")
        print(f"\n📈 Data Summary:\n{result['raw_data_summary']}")
        print(f"\n🏆 Top Pools:")
        for i, pool in enumerate(result['top_pools'][:5], 1):
            print(f"  {i}. {pool['protocol']} - {pool['symbol']} on {pool['chain']}: {pool['apy']}% APY (${pool['tvl']:,.0f} TVL)")
        print("\n" + "="*60)
    else:
        print("\n❌ Failed to get results")
        sys.exit(1)


if __name__ == "__main__":
    main()

