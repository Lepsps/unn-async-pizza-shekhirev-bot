FROM python:3.14-slim
WORKDIR /app
COPY bot/ bot/
CMD ["python", "-B", "-u", "-m", "bot"]
