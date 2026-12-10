# Action Prompts MCP 服务 · Dockerfile
#
# 构建上下文就是本仓库根目录（自包含，见 README.md）：
#   docker build -t action-prompts .
#
# 镜像内目录结构：
#   /app/server.py
#   /app/requirements.txt
#   /app/vendor/action_prompt_gen.py   （生成器，技能 v1.1.1 逐字副本）
#   /app/vendor/verb_lexicon.json
#   /app/vendor/samples/input-coldopen.txt

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 生成器（纯标准库，零依赖；内联副本，见 vendor/README.md）
COPY vendor ./vendor

# MCP 服务
COPY server.py ./server.py
COPY requirements.txt ./requirements.txt

RUN pip install -r requirements.txt

# Render / Fly.io 等平台注入 $PORT；本地默认 8000。
# 必须绑 0.0.0.0（容器内 127.0.0.1 对外不可达）。
CMD ["sh", "-c", "python server.py --host 0.0.0.0 --port ${PORT:-8000}"]
