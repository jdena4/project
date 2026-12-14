"""Download data from a web API, saving every answer to the cache folder.

Why save (cache) the answers?
- Running the pipeline again reads the saved file instead of asking the
  API again, so reruns take seconds instead of minutes.
- It keeps us from sending the API too many requests.
"""

import json
import os
import time

import requests

TIMEOUT_SECONDS = 30  # give up on a request after 30 seconds
MAX_TRIES = 3         # try a failed request up to 3 times


def load_json(path):
    """Read a saved JSON file and return the data."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(data, path):
    """Save data to a JSON file, creating the folder if it doesn't exist."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def get_json(url, params=None, cache_path=None):
    """Get JSON data from url.

    If cache_path already exists, return the saved copy (no internet needed).
    Otherwise download it, save it to cache_path, and return it.
    """
    # 1. Already saved? Use the saved copy.
    if cache_path and os.path.exists(cache_path):
        return load_json(cache_path)

    # 2. Not saved yet: download it, trying up to MAX_TRIES times.
    for attempt in range(1, MAX_TRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()  # turn 404, 429, 500 etc. into an error
            data = response.json()
            if cache_path:
                save_json(data, cache_path)
            return data
        except requests.RequestException as error:
            print(f"  try {attempt} failed: {error}")
            if attempt == MAX_TRIES:
                raise  # out of tries: stop with the real error
            time.sleep(2 * attempt)  # wait 2s, then 4s, before trying again