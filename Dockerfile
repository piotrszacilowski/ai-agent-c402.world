FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall x402 -y

COPY src/x402-celo/python/x402/ ./x402-celo/
RUN pip install -e ./x402-celo/

COPY src/ ./src/
COPY main.py .

EXPOSE 8000

CMD ["python", "main.py"]
