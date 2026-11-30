# Pulls Valid Requested Data Points from Locations in Section "usgs" in collectors.yaml 
# Uses USGS Water Data API (OGC)

# Standard Libraries
import os
from datetime import datetime

# Special Libraries
import requests

# Internal to Application
from app.collectors.common import format_utc, http_session, lookback_window
from app.database.queries import Reading

BASE_URL = "https://api.waterdata.usgs.gov/ogcapi/v1"
PAGE_SIZE = 1000

# Collect & Return a List of All Data Points from Listed Locations in USGS Config

def collect(config: dict) -> list[Reading]:
# Use "collectors.yaml" Defined USGS Config
    usgs = config["usgs"]
    begin, end = lookback_window(usgs["lookback_hours"])

# Create HTTP Session & Reading Container
    session = http_session()
    readings: list[Reading] = []

# For Each Site, Pull Each of the Data "Points" in Config
    for site in usgs["sites"]:
        for point_key, point in site["points"].items():
            readings += fetch_point(session, site, point_key, point, begin, end)
    
    return readings

def fetch_point(session: requests.Session, site: dict, point_key: str, point: dict, begin: datetime, end: datetime) -> list[Reading]:

    headers = {}
    readings: list[Reading] = []
    url = f"{BASE_URL}/collections/continuous/items"
    
# Parameters for Query (Requested Return Format: JSON)               
    params = {
        "f": "json",
        "monitoring_location_id": site["monitoring_location_id"],
        "parameter_code": point["parameter_code"],
        "time": f"{format_utc(begin)}/{format_utc(end)}",
        "limit": PAGE_SIZE,
    }

# While there are More Pages of Data
    while url:
    # Get Data
        response = session.get(url, params = params, headers = headers, timeout = 60)
    # If HTTP Status is an Error; Raise Exception Instead Parsing Error to JSON
        response.raise_for_status()
    # Parse Clean Response to a Python Dictionary
        body = response.json()
    # Add Valid Data (Features Exists) to Readings
        readings += parse_features(body.get("features", []), site["source_key"], point_key)
    # Search for Next Page
        next_url = None
        for link in body.get("links", []):
            if link.get("rel") == "next":
                next_url = link.get("href")
                break
        url = next_url
    # Clear Params to Prevent Duplicate Keys
        params = None
    
    return readings

# Return Valid Data
def parse_features(features: list[dict], source_key: str, point_key: str) -> list[Reading]:
    readings: list[Reading] = []
    
    for feature in features:
        properties = feature["properties"]
        
        raw_value = properties.get("value")
        
        if raw_value is None:
            continue

        observed_at = datetime.fromisoformat(properties["time"])
        readings.append(Reading(source_key, point_key, observed_at, float(raw_value)))

    return readings