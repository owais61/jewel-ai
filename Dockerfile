FROM python:3.12-slim

WORKDIR /srv
# HF_HOME keeps the downloaded similarity model in the data volume
ENV PYTHONUNBUFFERED=1 JEWELAI_DATA=/srv/data HF_HOME=/srv/data/models

# CPU-only torch keeps the image much smaller
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY ui ./ui
COPY scripts ./scripts

EXPOSE 8000 8501
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
