"""Download VersionQA-Legal and VersionQA-Software at pinned revisions."""

import sys

import pandas as pd
from huggingface_hub import snapshot_download

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
from lagrange.config import DATA, DATASETS  # noqa: E402


def main() -> None:
    for name, (repo, rev) in DATASETS.items():
        dest = DATA / name
        snapshot_download(repo_id=repo, repo_type="dataset", revision=rev, local_dir=dest)
        qs = pd.read_parquet(dest / "evaluation" / "evaluation_set.parquet")
        chunks = pd.read_parquet(dest / "chunks" / "chunks.parquet")
        print(f"{name}: {len(qs)} questions, {len(chunks)} chunks, revision {rev[:7]}")


if __name__ == "__main__":
    main()
