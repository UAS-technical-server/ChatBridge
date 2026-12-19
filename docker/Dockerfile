ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION} as builder

RUN pip3 install "mcdreforged>=2.16.3,<3"

COPY chatbridge /build/chatbridge
COPY lang /build/lang
COPY __main__.py LICENSE mcdreforged.plugin.json requirements.txt requirements.container.txt /build/
RUN cd /build \
    && mcdreforged pack

FROM python:${PYTHON_VERSION}-slim

COPY --from=builder /build/requirements.txt /build/requirements.container.txt /app/
RUN pip3 install -r /app/requirements.container.txt && pip3 cache purge

COPY --from=builder /build/ChatBridge.pyz /app/
WORKDIR /app
ENTRYPOINT ["python3", "ChatBridge.pyz"]
