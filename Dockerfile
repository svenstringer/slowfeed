FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml .
COPY src/ src/
RUN pip install "setuptools>=68.0" wheel && pip install --no-build-isolation .
COPY . .
EXPOSE 8000
CMD ["uvicorn", "curatedaily.main:app", "--host", "0.0.0.0", "--port", "8000", "--loop", "asyncio"]
