FROM python:3.11-slim

WORKDIR /app

# Install Thai TrueType fonts (Garuda / Loma) for PDF export on Linux containers
RUN apt-get install -y --no-install-recommends fonts-thai-tlwg \
    fonts-tlwg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
