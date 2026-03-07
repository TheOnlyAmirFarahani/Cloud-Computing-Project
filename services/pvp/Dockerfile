FROM python:3.11-slim
WORKDIR /app
COPY services/pvp/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY services/pvp /app/services/pvp
COPY shared /app/shared
ENV PYTHONPATH=/app
EXPOSE 8005
CMD ["uvicorn", "services.pvp.main:app", "--host", "0.0.0.0", "--port", "8005"]
