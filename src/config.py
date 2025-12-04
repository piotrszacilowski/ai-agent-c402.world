import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# x402 Payment Configuration
# IMPORTANT: This should be YOUR WALLET ADDRESS where you want to receive payments
# NOT the USDC contract address!
PAYMENT_ADDRESS = os.getenv("PAYMENT_ADDRESS", "0x503928C8F11EcBa40A9Eb949590E1995Fa7dFa74")
# Using LOCAL verification - supports any EVM network including Celo!
# No external facilitator needed
PAYMENT_NETWORK = os.getenv("PAYMENT_NETWORK", "celo-sepolia")  # Celo Sepolia testnet (chain ID: 11142220)
PAYMENT_PRICE = os.getenv("PAYMENT_PRICE", "$0.01")

# On-Chain Settlement Configuration (Optional)
# If set, payments will be automatically settled on the blockchain in the background
# This account pays for gas fees. If not set, settlement is disabled (verification only)
SETTLEMENT_PRIVATE_KEY = os.getenv("SETTLEMENT_PRIVATE_KEY")  # Optional: for on-chain settlement

