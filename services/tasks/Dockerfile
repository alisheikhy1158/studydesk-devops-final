# StudyDesk: tasks service
FROM python:3.12-slim

WORKDIR /srv

# Dependencies first, so this layer is cached between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# The pipeline passes its build number; the web footer displays it
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --no-create-home appuser
USER 10001

EXPOSE 5000

# One worker with threads: Prometheus counters live in process memory,
# so several workers would each report different numbers.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "--worker-tmp-dir", "/dev/shm", "app:app"]
