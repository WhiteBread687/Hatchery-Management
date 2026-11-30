# Pulls Valid Requested Data Points Based on Enabled Tags in "plc_tags.csv" from Valid PLC_IP's in .env

# Standard Libraries
import csv
import logging
import os
import time
from datetime import datetime, timezone
from typing import Callable

# Special Libraries
from dotenv import load_dotenv
from pylogix import PLC

# Internal to Application
from app.collectors.common import resolve_path
from app.config import REPOSITORY_ROOT
from app.database.queries import Reading

log = logging.getLogger(__name__)

# Return All Enabled Tags from a CSV File
def load_tags(path: str) -> list[dict]:
    enabled_tags: list[dict] = []
# Open CSV at Path and Import Tags
    with open(resolve_path(path), encoding="utf-8", newline="") as tags_file:
    # Add All Enabled Tags to enabled_tags List
        for row in csv.DictReader(tags_file):
            is_enabled = row["enabled"].strip().lower() == "true"
            if is_enabled:
                enabled_tags.append(row)

    return enabled_tags

# [SECURITY] Load .env PLC_IPs 
def controller_address(controller: dict) -> str:
# Load IP Addresses from .env
    load_dotenv(REPOSITORY_ROOT / ".env", override = False)
# If Key is Absent in .env; Raise Error
    if not (ip := os.environ.get(controller["ip_env"])):
        raise ValueError(f"Missing PLC setting: {controller['ip_env']}")
    return ip

# Pulls Data Using Pylogix to Batch Multi-Service Requests to PLC Controller
def read_tags(controller: dict, names: list[str], timeout: float) -> list:
    with PLC(controller_address(controller)) as comm:
        comm.ProcessorSlot = controller["slot"]
        comm.SocketTimeout = timeout
        return comm.Read(names)

# Poll PLC & Decide What Data Should Be Stored
class Poller:
    def __init__(self, config: dict, reader: Callable = read_tags):
    # Use "collectors.yaml" Defined PLC Config
        self.config = config["plc"]
    # Pull in Valid Enabled Tags
        self.tags = load_tags(self.config["tags_file"])
    # Allows for Override for Simulated PLC (Default is Standard PLC Reader)
        self.reader = reader
    # Structure = (Shortcut, Tag) -> (Last Stored Value, Time Stored)
        self.last_digital: dict[tuple[str, str], tuple[bool, float]] = {}
    # For Human Readable Errors
        self.errors: list[str] = []

# If First Read OR Data Changed from Last Read OR Set Time Has Passed (Digital Heartbeat), Store Data
    def should_store_digital(self, key: tuple[str, str], value: bool, now: float) -> bool:
        previous = self.last_digital.get(key)
        
        if (previous is None or previous[0] != value or now - previous[1] >= self.config["digital_heartbeat_seconds"]):
            self.last_digital[key] = (value, now)
            return True
        
        return False

    def poll_controller(self, shortcut: str, tags: list[dict]) -> list[Reading]:
    # Load Controller Information from "collector.yaml"
        controller = self.config["controllers"][shortcut]
    
    # Batch Read Tags
        tag_names = [tag["controller_tag"] for tag in tags]
        timeout = self.config["timeout_seconds"]
        responses = self.reader(controller, tag_names, timeout)

    # Read Time & Monotonic Time (For Digital Hearbeat)    
        observed_at = datetime.now(timezone.utc).replace(microsecond=0)
        now = time.monotonic()
        
        readings = []
        failed = 0
        
        for tag, response in zip(tags, responses):

        # Check For Failed Read
            if response.Status != "Success" or response.Value is None:
                failed += 1
                log.warning("%s %s: %s", shortcut, tag["controller_tag"], response.Status)
                continue

        # If Digital, Convert to Bool & Check if Needed to Store
            if tag["kind"] == "digital":
                value = bool(response.Value)
                if not self.should_store_digital((shortcut, tag["controller_tag"]), value, now):
                    continue
        # If Analog; Convert to Float & Store Everytime
            else:
                value = float(response.Value)

        # Add Reading
            readings.append(Reading(controller["source_key"], tag["controller_tag"], observed_at, value))

    # Log Failures
        if failed:
            self.errors.append(f"{shortcut}: {failed} of {len(tags)} tags failed")
        
        return readings


    def poll(self) -> list[Reading]:
    # Reset Errors to Stay Current
        self.errors = []
        readings: list[Reading] = []
    # Cycle Through Each PLC in "collectors.yaml"
        for shortcut in self.config["controllers"]:
            tags: list[dict] = []

        # If the Tag Belongs to This PLC, Keep
            for tag in self.tags:
                if tag["plc"] == shortcut:
                    tags.append(tag)

        # Skip PLC if No Enabled Tags
            if not tags:
                continue

        # Add Readings with Error Safegaurd
            try:
                readings += self.poll_controller(shortcut, tags)
            except Exception as error:
                log.error("Could not poll %s: %s", shortcut, error)
                self.errors.append(f"{shortcut}: {error}")
        
        return readings
