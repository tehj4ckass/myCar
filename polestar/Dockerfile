# unofficial-polestar-api requires Python >= 3.12
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY mapping.py connector.py ./
CMD ["python", "connector.py"]
