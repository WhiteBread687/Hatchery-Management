# Collector Database Interface

import math
from dataclasses import dataclass, field
from datetime import datetime

import psycopg

@dataclass(frozen = True)
class Reading:
    source_key: str
    point_key: str
    observed_at: datetime
    value: float | bool

@dataclass
class InsertResult:
    inserted: int = 0
    duplicates: int = 0
    unknown_points: set[tuple[str, str]] = field(default_factory = set)


def get_points(connection: psycopg.Connection, source_key: str) -> dict[str, tuple[int, str]]:
    rows = connection.execute(
        """
        SELECT p.point_key, p.id, p.data_type
        FROM public.measurement_points p
        JOIN public.data_sources s ON s.id = p.source_id
        WHERE s.source_key = %s AND s.enabled AND p.enabled
        """,
        (source_key,),
    ).fetchall()
    
    return {point_key: (point_id, data_type) for point_key, point_id, data_type in rows}


def insert_readings(connection: psycopg.Connection, readings: list[Reading]) -> InsertResult:
    result = InsertResult()
    rows = []
    points_by_source: dict[str, dict[str, tuple[int, str]]] = {}

    for reading in readings:
    # Check if This Data is From a New Source; If It Is, Load Valid Point Options From Database
        if reading.source_key not in points_by_source:
            points_by_source[reading.source_key] = get_points(connection, reading.source_key)

    # If Point is Valid, Set it Equal; Otherwise to None
        point = points_by_source[reading.source_key].get(reading.point_key)

    # If Invalid Add to Unknown List
        if point is None:
            result.unknown_points.add((reading.source_key, reading.point_key))
            continue

    # Split & Normalize Data
        point_id, data_type = point
       
        if data_type == "boolean":
            rows.append((point_id, data_type, reading.observed_at, None, bool(reading.value)))
        
        elif not math.isnan(float(reading.value)):
            rows.append((point_id, data_type, reading.observed_at, float(reading.value), None))

# Nothing to Send to Database
    if not rows:
        return result
    
    # Send All Validated Rows to Database
    cursor = connection.execute(
        """
        INSERT INTO public.readings
            (point_id, data_type, observed_at, value_numeric, value_boolean)
        SELECT * FROM unnest(
            %s::bigint[], %s::text[], %s::timestamptz[], %s::double precision[], %s::boolean[]
        )
        ON CONFLICT (point_id, observed_at) DO NOTHING
        """,
        [list(column) for column in zip(*rows)],
    )
    
    result.inserted = cursor.rowcount
    result.duplicates = len(rows) - cursor.rowcount
    return result