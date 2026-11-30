# Command Line Interface for Running Data Collectors:
#       > Credentials & Sensitive Information Live in .env
#       > Configure Collector Sources in "backend/config/collectors.yaml"
#       > PyLogix Install is Only Required if Running PLC Collector
#               --loop Only Applies to PLC
#               Clean Run Returns 0
#               Error Run Returns 1
#       > Run From Backend Directory Examples:
#               python -m app.main usgs
#               python -m app.main corps
#               python -m app.main plc
#               python -m app.main plc --loop
#               python -m app.main plc --config path/to/config.yaml

# Standard Libraries
import argparse
import logging
import time
from pathlib import Path

# Special Libraries
import psycopg

# Internal to Application
from app.collectors import corps, usgs
from app.collectors.common import DEFAULT_CONFIG, load_collector_config
from app.database.connection import get_connection
from app.database.queries import InsertResult, Reading, insert_readings

log = logging.getLogger("app.main")

# Store Data & Log Errors
def store(readings: list[Reading]) -> InsertResult:
# Establish Database Connection; Insert Data
    with get_connection() as connection:
        result = insert_readings(connection, readings)

# Log Database Mismatch Errors
    for source_key, point_key in sorted(result.unknown_points):
        log.warning("No enabled point %s/%s", source_key, point_key)

# Log New Entries & Duplicates
    log.info("Stored %d readings (%d already present)", result.inserted, result.duplicates)
    
    return result

# Read, Log, & Store Web Sources (USGS, CORPS)
def run_web_source(collect, config: dict) -> int:
    readings = collect(config)
    log.info("Fetched %d readings", len(readings))
    store(readings)
    return 0

# This is Where the Survey123 Code Will Go
# def store_survey()

def run_plc(config: dict, loop: bool) -> int:
# To Avoid PyLogix Install if Just Running Web Sources
    from app.collectors.plc import Poller

    poller = Poller(config)
    interval = config["plc"]["poll_seconds"]

    while True:
        started = time.monotonic()
    # Poll All Listed PLCs
        try:
            store(poller.poll())
    
    # Error Handling to Keep Going
        except (psycopg.Error, ValueError) as error:
            log.error("PLC poll not stored: %s", error)
            if not loop:
                return 1
    
    # Log Errors
        for problem in poller.errors:
            log.warning(problem)

    # For One-Shot; Exit
        if not loop:
            return 1 if poller.errors else 0

    # If Loop; Chill Before Next Run
        elapsed = time.monotonic() - started
        sleep_for = max(0.0, interval - elapsed)
        time.sleep(sleep_for)


def main(argv: list[str] | None = None) -> int:
    
    parser = argparse.ArgumentParser(prog = "python -m app.main")

# Define Arguments
    parser.add_argument("source", choices = ["usgs", "corps", "plc"])                     # I'll Add "surveys" When I Get it Squared Away
    parser.add_argument("--loop", action = "store_true", help = "plc only: keep polling")
    parser.add_argument("--config", type = Path, default = DEFAULT_CONFIG)

# Parse Input into Args
    args = parser.parse_args(argv)
# Console Logging Config
    logging.basicConfig(level = logging.INFO, format = "%(asctime)s %(levelname)s %(name)s: %(message)s")
    
    try:
    # Read & Validate Config File
        config = load_collector_config(args.config)

    # Action Router
        if args.source == "usgs":
            return run_web_source(usgs.collect, config)
        if args.source == "corps":
            return run_web_source(corps.collect, config)
        # if args.source == "surveys":
        #     return run_surveys(config)
        if args.source == "plc":
            return run_plc(config, args.loop)
    
    # Invalid Source Safegaurd
        raise ValueError(f"Unsupported source: {args.source}")

    except psycopg.Error as error:
        log.error("Database error (%s); run python -m app.check_database", type(error).__name__)
    except ValueError as error:
        log.error("Configuration error: %s", error)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
