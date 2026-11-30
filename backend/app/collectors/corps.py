# Pulls Valid Requested Data Points from Locations in Section "corps" in collectors.yaml 
# Uses U.S. Army Corps of Engineers CWMS Data API

# Standard Libraries
from datetime import datetime, timezone

# Special Libraries
import requests

# Internal to Application
from app.collectors.common import format_utc, http_session, lookback_window
from app.database.queries import Reading

BASE_URL = "https://cwms-data.usace.army.mil/cwms-data"
HEADERS = {"Accept": "application/json;version=2"}
PAGE_SIZE = 1000

# Collect & Return a List of All Data Points from Listed Locations in CORPS Config

def collect(config: dict) -> list[Reading]:
# Use "collectors.yaml" Defined CORPS Config
    corps = config["corps"]
    begin, end = lookback_window(corps["lookback_hours"])

# Create HTTP Session & Reading Container
    session = http_session()
    readings: list[Reading] = []

# For Each Project, Pull Each of the Data "Points" in Config
    for project in corps["projects"]:
        for point_key, point in project["points"].items():
            readings += fetch_point(session, corps["office"], project["source_key"], point_key,
                                    point["timeseries"], begin, end)
    
    return readings

def fetch_point(session: requests.Session, office: str, source_key: str, point_key: str, timeseries: str, begin: datetime, end: datetime) -> list[Reading]:
    
# Parameters for Query
    params = {
        "name": timeseries,
        "office": office,
        "begin": format_utc(begin),
        "end": format_utc(end),
        "unit": "EN",
        "page-size": PAGE_SIZE,
    }

    readings: list[Reading] = []
    
    while True:
    # Get Data
        response = session.get(f"{BASE_URL}/timeseries", params = params, headers = HEADERS, timeout = 60)
    # If HTTP Status is an Error; Raise Exception Instead Parsing Error to JSON    
        response.raise_for_status()
    # Parse Clean Response to a Python Dictionary    
        body = response.json()
    # Add Valid Data   
        readings += parse_values(body, source_key, point_key)
    # If Not Next Page, Return
        if not (next_page := body.get("next-page")):
            return readings
    # Load Next Page
        params["page"] = next_page

# Return Valid Data
def parse_values(body: dict, source_key: str, point_key: str) -> list[Reading]:
    convert = fahrenheit_to_celsius if body.get("units") == "F" else float
    
    readings: list[Reading] = []
    
    for epoch_ms, value, _quality in body.get("values", []):
        
        if value is None:
            continue

        observed_at = datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)
        converted_value = convert(value)
        readings.append(Reading(source_key, point_key, observed_at, converted_value))

    return readings

def fahrenheit_to_celsius(value: float) -> float:
    return (value - 32) * 5 / 9


