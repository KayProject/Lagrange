"""Runs the Lagrange container on Modal as one always-on web server.

Deploy with `modal deploy deploy/modal_app.py` from the repository root. The
NVIDIA key comes from the Modal secret `lagrange`.
"""
import subprocess

import modal

image = modal.Image.from_dockerfile("Dockerfile", context_dir=".", add_python="3.12").entrypoint([])
app = modal.App("lagrange", image=image)


@app.function(cpu=0.5, memory=1536, min_containers=1, max_containers=1, timeout=600,
              secrets=[modal.Secret.from_name("lagrange")])
@modal.concurrent(max_inputs=100)
@modal.web_server(port=8600, startup_timeout=600, label="lagrange")
def web():
    subprocess.Popen(["/usr/local/bin/start"])
