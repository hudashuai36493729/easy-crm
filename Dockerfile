# Easy CRM 容器镜像（用于 Hugging Face Spaces 等容器平台）
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR /code

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Hugging Face Spaces 使用 7860 端口；可用 DATA_DIR 环境变量指向持久化挂载盘（如 /data）
EXPOSE 7860
CMD ["sh", "-c", "waitress-serve --host=0.0.0.0 --port=${PORT:-7860} --call crm:create_app"]
