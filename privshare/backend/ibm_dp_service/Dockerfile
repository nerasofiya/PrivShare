FROM python:3.11-slim

WORKDIR /service
RUN pip install --no-cache-dir fastapi uvicorn numpy diffprivlib

COPY service.py /service/service.py
CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8088"]
