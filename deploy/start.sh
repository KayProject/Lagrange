#!/bin/bash
# Starts HydraDB on loopback, waits until it is healthy, then serves the API and web app on $PORT.
set -euo pipefail

token=/app/.hydradb/auth-token
[ -s "$token" ] || head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > "$token"

export CLOUD_PROVIDER=local LOCAL_PATH=/data/store GRAPH_DATA_CACHE_DIR=/data/cache \
  GRAPH_NAMESPACE=default GRAPH_ID=default GRAPH_CELL_ID=cell-0 GRAPH_CELLS=cell-0 GRAPH_NODE_ID=node-0 \
  GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:17687 GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:17687 \
  GRAPH_BOLT_ADDR=127.0.0.1:17687 GRAPH_HTTP_ADDR=127.0.0.1:18443 GRAPH_ADMIN_ADDR=127.0.0.1:19090 \
  GRAPH_AUTH_TOKEN_FILE="$token" GRAPH_ALLOW_PLAINTEXT=true GRAPH_WAL_FLUSH_INTERVAL_MS=1 \
  GRAPH_USAGE_REPORT_ENABLED=false GRAPH_QUERY_TELEMETRY_ENABLED=false RUST_MIN_STACK=33554432

# One node owns this store. A lease left by a node that did not shut down cleanly can't be taken
# over on local storage, which has no conditional writes, so writes would fail until it is removed.
rm -f /data/store/graph/data/namespaces/*/graphs/*/_writer_leases/*/*

/usr/local/bin/graph-node &
graph=$!

until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18443/healthz', timeout=2)" 2>/dev/null; do
  kill -0 "$graph" 2>/dev/null || { echo "HydraDB exited during start-up" >&2; exit 1; }
  sleep 1
done

uvicorn lagrange.api:app --host 0.0.0.0 --port "${PORT:-8600}" --proxy-headers --forwarded-allow-ips='*' &
api=$!
wait -n "$graph" "$api"
exit 1
