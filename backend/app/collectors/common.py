# A Collection of Helper Functions for the Data Collectors
#       1. load_collector_config(): Loads Collector Config File
#       2. resolve_path(): Adds Repository Root to Path
#       3. http_session(): Creates a HTTP Session with Extras
#       4. format_utc(): Formats Time in UTC ISO-8601
#       5. lookback_window(): Defines Data Pull Time Boundries

# Standard Libraries
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Special Libraries
import requests
import truststore
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Internal to Application
from app.config import REPOSITORY_ROOT
DEFAULT_CONFIG = REPOSITORY_ROOT / "backend" / "config" / "collectors.yaml"

# Safely Opens "Collectors.yaml" by Default and Returns it as a Python Dictionary
def load_collector_config(path: Path = DEFAULT_CONFIG) -> dict:
    with open(path, encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)

# Adds the Repository Root to the Start of the Passed Path
def resolve_path(path: str) -> Path:
    return REPOSITORY_ROOT / path


# Create an HTTP Session with:
#   1. Local OS's SSL Certificate Store for HTTPS Verifications
#   2. Creates Session to Prep for Incoming Network Requests
#   3. Builds Retry Structure
#   4. Establishes Retries with https:// URLs
def http_session() -> requests.Session:
    truststore.inject_into_ssl()
    this_session = requests.Session()
    retry = Retry(total = 4, backoff_factor = 2, status_forcelist = [429, 500, 502, 503, 504], allowed_methods = ["GET"])
    this_session.mount("https://", HTTPAdapter(max_retries = retry))
    return this_session


# Return Timestamp in UTC (ISO-8601 Standard)
def format_utc(moment: datetime) -> str:
    #                                         EX. "2026-01-01T03:07:00Z"
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# Returns The Window of Time for Data Pull
def lookback_window(hours: float) -> tuple[datetime, datetime]:
    end = datetime.now(timezone.utc)
    return end - timedelta(hours = hours), end
