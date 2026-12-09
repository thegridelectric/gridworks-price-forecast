# syntax=docker/dockerfile:1
#
# The price-forecast service as one image. CI publishes it as
# ghcr.io/thegridelectric/gwpf:<YYYYMMDD>__<short sha> (image.yml); a local
# build takes the same tag with a __dirty suffix (README "The image").
#
# The image holds the gwpf package with its locked dependencies and the
# service's dev-universe identity, and runs `gwpf`. Its command picks the
# process: `api` (the read façade, the default) or `rabbit` (watch ISO-NE,
# keep and broadcast the forecast). Every setting is a GWPF_ environment
# variable (template.env lists them); no .env is baked in. The kept
# forecast lives under /data: mount a volume there so it survives a
# restart.
#
#     docker run --env-file price.env -v price-data:/data <image> rabbit

FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src/ src/
RUN uv sync --locked --no-dev --no-editable && rm -rf /root/.cache/uv

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY dev-universe/d1.price-g.node.gt-006.json /price/g.node.gt.json
RUN groupadd --gid 1000 gwpf \
    && useradd --uid 1000 --gid 1000 --create-home gwpf \
    && mkdir -p /data && chown gwpf:gwpf /data
USER gwpf
ENV PATH="/app/.venv/bin:$PATH" \
    GWPF_G_NODE_PATH=/price/g.node.gt.json \
    GWPF_DATA_DIR=/data
VOLUME ["/data"]
ENTRYPOINT ["gwpf"]
CMD ["api"]
