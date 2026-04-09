FROM python:3.12-slim AS base

# Install Chrome and dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget gnupg2 unzip \
    && wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list \
    && apt-get update && apt-get install -y --no-install-recommends google-chrome-stable \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir .
COPY . .
RUN pip install --no-cache-dir -e .

ENV ACTGPT_HEADLESS=true
ENV ACTGPT_BROWSER=chrome

ENTRYPOINT ["actgpt"]
CMD ["run"]
