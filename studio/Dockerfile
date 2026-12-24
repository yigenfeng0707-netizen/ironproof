# IronProof 铁证 · 魔搭创空间 Docker 版
# 平台要求：监听 0.0.0.0:7860（8080 被平台占用，勿用）；仅支持 7860 对外暴露。
FROM modelscope-registry.cn-beijing.cr.aliyuncs.com/modelscope-repo/python:3.10

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /home/user/app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# 非 root 运行（不固定 UID，避免与基础镜像已有用户冲突；创建失败时仍可构建）
RUN useradd -m appuser 2>/dev/null || true; \
    chown -R appuser:appuser /home/user/app 2>/dev/null || true
USER appuser

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:7860/healthz', timeout=3).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--proxy-headers"]
