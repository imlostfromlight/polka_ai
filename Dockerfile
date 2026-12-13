# Same run in a container: Python 3.12 and the pinned libraries, nothing else needed on the laptop.
#   docker build -t polka .
#   docker run --rm -v "$PWD/data:/app/data" -v "$PWD/submission:/app/submission" polka
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY metrix ./metrix
COPY results ./results
COPY method.md verify.py ./
CMD ["sh", "-c", "python -m metrix --data /app/data && python verify.py"]
