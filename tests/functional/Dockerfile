# Selenium tests with headless Chromium
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tests
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./

# HOME=/tmp lets Chromium write its profile when run as the Jenkins user
ENV APP_URL=http://web:5000 HOME=/tmp

CMD ["pytest", "-v", "-p", "no:cacheprovider", \
     "--junitxml=/reports/functional.xml", \
     "--html=/reports/functional.html", "--self-contained-html"]
