"""
Simple test client for the x402 protected endpoint.
Shows payment instructions without actually paying.

Network: Celo Sepolia (Chain ID: 11142220)
USDC: 0x01C5C0122039549AD1493B8220cABEdD739BC44E
Price: $0.01

To actually make a payment, use: python pay_and_query.py "What is the best yield on Hyperliquid?"
"""
import os
import json
import requests

API_URL = os.getenv("API_URL", "https://agent.szacilowski.xyz/api/yield-analysis-paid")


def test_payment_instructions():
    """Make request without payment to see payment instructions"""
    print(f"🔍 Testing x402 endpoint: {API_URL}\n")
    
    response = requests.post(
        API_URL,
        json={"question": "What are the best yields on Ethereum?"},
        headers={"Content-Type": "application/json"}
    )
    
    print(f"Status: {response.status_code}")
    
    if response.status_code == 402:
        print("✅ Got 402 Payment Required (expected)\n")
        payment_info = response.json()
        
        print("📋 Payment Details:")
        print("="*60)
        accept = payment_info['accepts'][0]
        print(f"  Network:  {accept['network']}")
        print(f"  Price:    {int(accept['maxAmountRequired'])/1e6} USDC")
        print(f"  USDC:     {accept['asset']}")
        print(f"  Pay To:   {accept['payTo']}")
        print(f"  Timeout:  {accept['maxTimeoutSeconds']}s")
        print("="*60)
        print("\n💡 To pay and query:")
        print("   export PRIVATE_KEY=0xyour_key")
        print('   python pay_and_query.py "your question"\n')
    else:
        print(f"❌ Unexpected status: {response.status_code}")
        print(response.text)


if __name__ == "__main__":
    test_payment_instructions()

