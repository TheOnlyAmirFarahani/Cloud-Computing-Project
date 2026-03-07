FROM python:3.13-alpine

WORKDIR /app

COPY party_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY party_service/ /app

CMD [ "python", "party_service.py"]
