# One container: HydraDB, the Lagrange API, and the web app it serves.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM ghcr.io/hydra-db/hydradb:0.5.0
USER root
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_PYTHON_INSTALL_DIR=/opt/python UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --frozen --no-dev --python 3.12

# The legal dataset at its pinned revision: the API reads each document's versions from it.
RUN .venv/bin/python -c "from huggingface_hub import snapshot_download; from lagrange.config import DATA, DATASETS; repo, rev = DATASETS['legal']; snapshot_download(repo_id=repo, repo_type='dataset', revision=rev, local_dir=DATA / 'legal')"

# The prebuilt graph from the repository's release.
ARG GRAPH_URL=https://github.com/KayProject/Lagrange/releases/download/graph-v1/lagrange-graph.tar.gz
ARG GRAPH_SHA256=2efe716d46fdf99bd93a1e0dc2b16003210f52fa927543403ff67629eeac7c47
RUN .venv/bin/python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], '/tmp/graph.tar.gz')" "$GRAPH_URL" \
 && echo "$GRAPH_SHA256  /tmp/graph.tar.gz" | sha256sum -c - \
 && mkdir -p /data/cache && tar -C /data -xzf /tmp/graph.tar.gz && rm /tmp/graph.tar.gz

COPY --from=web /web/out web/out
COPY deploy/start.sh /usr/local/bin/start
RUN chmod +x /usr/local/bin/start && mkdir -p /app/runs /app/.hydradb && chown -R 10001:10001 /app /data
USER 10001:10001
ENV PATH="/app/.venv/bin:$PATH" PORT=8600
EXPOSE 8600
ENTRYPOINT ["/usr/local/bin/start"]
