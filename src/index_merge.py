import json
import sys
from collections import defaultdict
from dataclasses import asdict

import dacite

from src import schema

try:
    with open("index.json", "r") as f:
        index_old = dacite.from_dict(schema.Index, json.load(f))
except FileNotFoundError:
    index_old = None

try:
    with open("index_raw.json", "r") as f:
        index_new = dacite.from_dict(schema.Index, json.load(f))
except FileNotFoundError:
    sys.exit("Error: failed to find 'index_raw.json'. Please run 'index_create.py' first.")

if index_new.generated_at is None:
    sys.exit("Error: the new index must have a non-null 'generated_at' value.")

if index_old is not None and index_old.generated_at is None:
    sys.exit("Error: the old index must have a non-null 'generated_at' value.")
elif index_old is not None and index_new.generated_at < index_old.generated_at:
    sys.exit("Error: the new index must be more recent than the old index.") 

last_updated = index_new.generated_at
id_list = defaultdict(dict)

for index, name in [(index_old, "old"), (index_new, "new")]:
    if index is None:
        continue
    for category in index.categories:
        for tab in category.tabs:
            for item in tab.items:
                id_list[item.id][name] = item

new_tabs = {tab.slot: tab
            for category in index_new.categories
            for tab in category.tabs}

for indeces in id_list.values():
    new = indeces.get("new")
    old = indeces.get("old")
    # Case 1: ADDED
    if old is None:
        new.available = True
        new.first_seen = last_updated
        new.last_seen = last_updated
        new.status = "pending"
    # Case 2: DELETED
    elif new is None:
        old.available = False
        slot_name = old.preview_path.split("/", 1)[0]
        tab = new_tabs.get(slot_name)
        if tab is not None:
            items = tab.items
            for i in range(len(items)):
                if old.id < items[i].id:
                    items.insert(i, old)
                    break
            else:
                items.append(old)
        # Edge case: no tab was found to put this item under.
        else:
            pass
    # Case 3: CHANGED
    elif new != old:
        new.available = True
        new.first_seen = old.first_seen
        new.last_seen = last_updated
        new.status = "pending" 
    # Case 4: UNCHANGED
    else:
        new.available = True
        new.first_seen = old.first_seen
        new.last_seen = last_updated
        new.status = old.status
    # CASE 5 (UNIVERSAL): CDN version updated, won't update status if item was removed and added.
    if index_old is not None and index_new.constants.cache_version != index_old.constants.cache_version and new is not None:
        new.status = "pending"

with open("index.json", "w") as f:
    json.dump(asdict(index_new), f, indent=2)