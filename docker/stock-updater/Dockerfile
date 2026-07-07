FROM python:3.11-slim

LABEL name="stock-data-updater"
LABEL description="A股全市场K线数据自动下载与增量更新"

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# Copy scripts
COPY scripts/ /app/scripts/

# Data directory (mounted from host)
RUN mkdir -p /data

# Run scheduler
CMD ["python", "-u", "/app/scripts/scheduler.py"]
