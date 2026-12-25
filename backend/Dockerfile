# Only for practice mode on your own computer. AWS runs the code directly, without this file.
FROM python:3.13-slim
WORKDIR /app
COPY requirements-dev.txt ./
COPY src/requirements.txt src/
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY src src
WORKDIR /app/src
CMD ["uvicorn", "resibo.local:app", "--host", "0.0.0.0", "--port", "8000"]
