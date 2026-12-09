import json
import os
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict

import dacite
import requests

from src import schema

ASSET_ROOT = "assets"
LOG_PATH = "logs.txt"
UA = {"User-Agent": "fs-mirror"}
PAUSE = 0.15

try:
    with open("index.json", "r") as f:
        index = dacite.from_dict(schema.Index, json.load(f))
except FileNotFoundError:
    sys.exit("Error: 'index.json' not found. Run index_merger.py first.")

c = index.constants
v = c.cache_version
base = lambda p: p.rsplit("/", 1)[-1]

# Get the list of all URLs to download
download_list = []
for category in index.categories:
    download_list.append((f"{c.category_path}{base(category.icon)}?v={v}", category.icon, None))
    for tab in category.tabs:
        download_list.append((f"{c.category_path}{base(tab.tab_icon)}?v={v}", tab.tab_icon, None))
        # Skip items that aren't pending
        for item in tab.items:
            if item.status != "pending":
                continue
            download_list.append((f"{c.thumbnail_path}{base(item.preview_path)}?v={v}", item.preview_path, item))
            for layer in item.layers:
                download_list.append((f"{c.preview_path}{base(layer.file_path)}?v={v}", layer.file_path, item))

def fetch(url, dest, log):
    try:
        r = requests.get(url, headers=UA, timeout=15)
    except requests.exceptions.RequestException as e:
        log.write(f"[ERR] {url}  ({e})\n")
        return "retry"
    if r.status_code == 200:
        full = os.path.join(ASSET_ROOT, dest)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(r.content)
        return "ok"
    # If not 200 then assume it can always be retried
    log.write(f"[{r.status_code}] {url}  ct={r.headers.get('Content-Type','')}  body={r.text[:200]!r}\n")
    return "retry"

total = len(download_list) # Total number of downloads
counts = Counter()
outcomes = defaultdict(list) # Item ID to all downloadable results. If even a single asset fails to download for a given ID, then status will be kept as pending.
items_by_id = {} # Used to find the actual Item class instance for a given item ID; updates the data structure with the results of outcomes

with open(LOG_PATH, "w") as log:
    log.write(f"# run: {total} files, cache_version={v}\n")
    for n, (url, dest, item) in enumerate(download_list, 1):
        result = fetch(url, dest, log)
        counts[result] += 1
        if item is not None:
            outcomes[item.id].append(result)
            items_by_id[item.id] = item
        if n % 100 == 0:
            print(f"[{n}/{total}] ok={counts['ok']} retry={counts['retry']}")
        time.sleep(PAUSE)
    log.write(f"\n# summary: {dict(counts)}\n")

# An item is ok only if ALL its files landed; otherwise set/keep as pending.
for item_id, results in outcomes.items():
    item = items_by_id[item_id]
    item.status = "ok" if all(r == "ok" for r in results) else "pending"

with open("index.json", "w") as f:
    json.dump(asdict(index), f, indent=2)

print("\nDONE:", dict(counts))
print("item statuses:", dict(Counter(
    it.status for cat in index.categories for t in cat.tabs for it in t.items)))
print(f"non-200s (full URLs) -> {LOG_PATH}")