"""SQLite data access and inventory business logic for the Chemistry Lab app."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_DEMANDS = ("High", "Medium", "Low")
VALID_UNITS = ("g", "kg", "mg", "mL", "L", "mol", "bottles", "pcs")

SEED_CHEMICALS = [
    {
        "name": "Sulfuric Acid (98%)",
        "formula": "H2SO4",
        "cas_number": "7664-93-9",
        "category": "Acids",
        "quantity": 2500.0,
        "unit": "mL",
        "min_quantity": 500.0,
        "demand": "High",
        "location": "Acid Cabinet A-1",
        "notes": "Store in secondary containment; wear face shield.",
    },
    {
        "name": "Sodium Hydroxide Pellets",
        "formula": "NaOH",
        "cas_number": "1310-73-2",
        "category": "Bases",
        "quantity": 1200.0,
        "unit": "g",
        "min_quantity": 300.0,
        "demand": "High",
        "location": "Base Shelf B-2",
        "notes": "Hygroscopic; keep tightly sealed.",
    },
    {
        "name": "Ethanol (Absolute, 99.9%)",
        "formula": "C2H5OH",
        "cas_number": "64-17-5",
        "category": "Solvents",
        "quantity": 4.5,
        "unit": "L",
        "min_quantity": 1.0,
        "demand": "High",
        "location": "Flammables Cabinet F-1",
        "notes": "Keep away from ignition sources.",
    },
    {
        "name": "Sodium Chloride (AR Grade)",
        "formula": "NaCl",
        "cas_number": "7647-14-5",
        "category": "Salts",
        "quantity": 3.2,
        "unit": "kg",
        "min_quantity": 0.5,
        "demand": "Medium",
        "location": "Dry Reagent Rack C-3",
        "notes": "Analytical reagent grade.",
    },
    {
        "name": "Hydrochloric Acid (37%)",
        "formula": "HCl",
        "cas_number": "7647-01-0",
        "category": "Acids",
        "quantity": 350.0,
        "unit": "mL",
        "min_quantity": 500.0,
        "demand": "High",
        "location": "Acid Cabinet A-2",
        "notes": "Below minimum threshold; reorder soon.",
    },
    {
        "name": "Acetone (HPLC Grade)",
        "formula": "C3H6O",
        "cas_number": "67-64-1",
        "category": "Solvents",
        "quantity": 1800.0,
        "unit": "mL",
        "min_quantity": 500.0,
        "demand": "Medium",
        "location": "Flammables Cabinet F-2",
        "notes": "Used for glassware rinsing and chromatography.",
    },
    {
        "name": "Phenolphthalein Indicator (1%)",
        "formula": "C20H14O4",
        "cas_number": "77-09-8",
        "category": "Indicators",
        "quantity": 150.0,
        "unit": "mL",
        "min_quantity": 50.0,
        "demand": "Low",
        "location": "Titration Drawer T-1",
        "notes": "Dropper bottles.",
    },
    {
        "name": "Potassium Permanganate",
        "formula": "KMnO4",
        "cas_number": "7722-64-7",
        "category": "Oxidizers",
        "quantity": 0.0,
        "unit": "g",
        "min_quantity": 100.0,
        "demand": "Low",
        "location": "Oxidizer Locker O-1",
        "notes": "Out of stock; awaiting shipment.",
    },
]


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp rounded to seconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection configured with row factory and foreign keys."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | Path, seed: bool = True) -> None:
    """Initialize database tables and optionally seed starter lab chemicals."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(get_connection(db_path)) as conn, conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS chemicals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                formula TEXT NOT NULL DEFAULT '',
                cas_number TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'General',
                quantity REAL NOT NULL DEFAULT 0.0 CHECK(quantity >= 0),
                unit TEXT NOT NULL DEFAULT 'g',
                min_quantity REAL NOT NULL DEFAULT 0.0 CHECK(min_quantity >= 0),
                demand TEXT NOT NULL DEFAULT 'Medium' CHECK(demand IN ('High', 'Medium', 'Low')),
                location TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stock_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chemical_id INTEGER NOT NULL,
                chemical_name TEXT NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('initial', 'restock', 'consume', 'adjust')),
                delta REAL NOT NULL,
                quantity_after REAL NOT NULL,
                unit TEXT NOT NULL,
                taken_by TEXT NOT NULL DEFAULT '',
                purpose TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (chemical_id) REFERENCES chemicals(id) ON DELETE CASCADE
            );
            """
        )

        # Migrate existing stock_history tables if needed
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(stock_history)").fetchall()
        }
        if "taken_by" not in cols:
            conn.execute("ALTER TABLE stock_history ADD COLUMN taken_by TEXT NOT NULL DEFAULT ''")
        if "purpose" not in cols:
            conn.execute("ALTER TABLE stock_history ADD COLUMN purpose TEXT NOT NULL DEFAULT ''")

        if seed:
            existing = conn.execute("SELECT COUNT(*) FROM chemicals").fetchone()[0]
            if existing == 0:
                now = utc_now_iso()
                for item in SEED_CHEMICALS:
                    cursor = conn.execute(
                        """
                        INSERT INTO chemicals
                            (name, formula, cas_number, category, quantity, unit,
                             min_quantity, demand, location, notes, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["name"],
                            item["formula"],
                            item["cas_number"],
                            item["category"],
                            item["quantity"],
                            item["unit"],
                            item["min_quantity"],
                            item["demand"],
                            item["location"],
                            item["notes"],
                            now,
                            now,
                        ),
                    )
                    chem_id = cursor.lastrowid
                    conn.execute(
                        """
                        INSERT INTO stock_history
                            (chemical_id, chemical_name, action, delta, quantity_after, unit, note, created_at)
                        VALUES (?, ?, 'initial', ?, ?, ?, ?, ?)
                        """,
                        (
                            chem_id,
                            item["name"],
                            item["quantity"],
                            item["quantity"],
                            item["unit"],
                            "Initial lab inventory entry",
                            now,
                        ),
                    )


def _normalize_demand(raw: Any) -> str:
    value = str(raw or "Medium").strip().capitalize()
    if value not in VALID_DEMANDS:
        raise ValueError(f"Demand must be one of: {', '.join(VALID_DEMANDS)}.")
    return value


def _parse_non_negative_float(raw: Any, field_name: str, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return round(value, 4)


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    qty = float(item["quantity"])
    min_qty = float(item["min_quantity"])
    if qty <= 0:
        item["stock_status"] = "Out of Stock"
    elif min_qty > 0 and qty <= min_qty:
        item["stock_status"] = "Low Stock"
    else:
        item["stock_status"] = "In Stock"
    return item


def list_chemicals(
    db_path: str | Path,
    *,
    name: str = "",
    min_qty: float | None = None,
    max_qty: float | None = None,
    demand: str = "",
    status: str = "",
    category: str = "",
    sort: str = "name_asc",
) -> list[dict[str, Any]]:
    """Return chemicals matching name, quantity range, demand, status, and category filters."""
    clauses: list[str] = []
    params: list[Any] = []

    search = name.strip()
    if search:
        like = f"%{search}%"
        clauses.append("(name LIKE ? OR formula LIKE ? OR cas_number LIKE ? OR location LIKE ?)")
        params.extend([like, like, like, like])

    if min_qty is not None:
        clauses.append("quantity >= ?")
        params.append(float(min_qty))

    if max_qty is not None:
        clauses.append("quantity <= ?")
        params.append(float(max_qty))

    if demand:
        normalized_demand = _normalize_demand(demand)
        clauses.append("demand = ?")
        params.append(normalized_demand)

    if category:
        clauses.append("LOWER(category) = LOWER(?)")
        params.append(category.strip())

    if status == "available":
        clauses.append("quantity > 0")
    elif status == "low":
        clauses.append("quantity > 0 AND min_quantity > 0 AND quantity <= min_quantity")
    elif status == "out":
        clauses.append("quantity <= 0")

    order_map = {
        "name_asc": "LOWER(name) ASC",
        "name_desc": "LOWER(name) DESC",
        "qty_asc": "quantity ASC, LOWER(name) ASC",
        "qty_desc": "quantity DESC, LOWER(name) ASC",
        "demand_desc": "CASE demand WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, LOWER(name) ASC",
        "demand_asc": "CASE demand WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, LOWER(name) ASC",
        "updated_desc": "updated_at DESC, id DESC",
    }
    order_by = order_map.get(sort, "LOWER(name) ASC")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM chemicals {where_sql} ORDER BY {order_by}"

    with closing(get_connection(db_path)) as conn, conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_chemical(db_path: str | Path, chem_id: int) -> dict[str, Any] | None:
    """Fetch a single chemical record by ID."""
    with closing(get_connection(db_path)) as conn, conn:
        row = conn.execute("SELECT * FROM chemicals WHERE id = ?", (chem_id,)).fetchone()
    return _row_to_dict(row) if row else None


def create_chemical(db_path: str | Path, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new chemical entry and record its initial stock history."""
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Chemical name is required.")

    quantity = _parse_non_negative_float(data.get("quantity"), "Available quantity", 0.0)
    min_quantity = _parse_non_negative_float(data.get("min_quantity"), "Minimum threshold", 0.0)
    demand = _normalize_demand(data.get("demand", "Medium"))
    unit = str(data.get("unit") or "g").strip() or "g"
    formula = str(data.get("formula") or "").strip()
    cas_number = str(data.get("cas_number") or "").strip()
    category = str(data.get("category") or "General").strip() or "General"
    location = str(data.get("location") or "").strip()
    notes = str(data.get("notes") or "").strip()
    now = utc_now_iso()

    with closing(get_connection(db_path)) as conn, conn:
        cursor = conn.execute(
            """
            INSERT INTO chemicals
                (name, formula, cas_number, category, quantity, unit,
                 min_quantity, demand, location, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                formula,
                cas_number,
                category,
                quantity,
                unit,
                min_quantity,
                demand,
                location,
                notes,
                now,
                now,
            ),
        )
        chem_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO stock_history
                (chemical_id, chemical_name, action, delta, quantity_after, unit, note, created_at)
            VALUES (?, ?, 'initial', ?, ?, ?, ?, ?)
            """,
            (chem_id, name, quantity, quantity, unit, "Chemical added to inventory", now),
        )
        row = conn.execute("SELECT * FROM chemicals WHERE id = ?", (chem_id,)).fetchone()
    return _row_to_dict(row)


def update_chemical(db_path: str | Path, chem_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Update chemical metadata and optionally adjust quantity."""
    existing = get_chemical(db_path, chem_id)
    if not existing:
        raise KeyError(f"Chemical {chem_id} not found.")

    name = str(data.get("name", existing["name"])).strip()
    if not name:
        raise ValueError("Chemical name is required.")

    new_qty = (
        _parse_non_negative_float(data["quantity"], "Available quantity")
        if "quantity" in data
        else float(existing["quantity"])
    )
    min_quantity = (
        _parse_non_negative_float(data["min_quantity"], "Minimum threshold")
        if "min_quantity" in data
        else float(existing["min_quantity"])
    )
    demand = _normalize_demand(data.get("demand", existing["demand"]))
    unit = str(data.get("unit", existing["unit"])).strip() or existing["unit"]
    formula = str(data.get("formula", existing["formula"])).strip()
    cas_number = str(data.get("cas_number", existing["cas_number"])).strip()
    category = str(data.get("category", existing["category"])).strip() or "General"
    location = str(data.get("location", existing["location"])).strip()
    notes = str(data.get("notes", existing["notes"])).strip()
    now = utc_now_iso()

    with closing(get_connection(db_path)) as conn, conn:
        conn.execute(
            """
            UPDATE chemicals
            SET name = ?, formula = ?, cas_number = ?, category = ?,
                quantity = ?, unit = ?, min_quantity = ?, demand = ?,
                location = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                name,
                formula,
                cas_number,
                category,
                new_qty,
                unit,
                min_quantity,
                demand,
                location,
                notes,
                now,
                chem_id,
            ),
        )
        delta = round(new_qty - float(existing["quantity"]), 4)
        if abs(delta) > 1e-9:
            conn.execute(
                """
                INSERT INTO stock_history
                    (chemical_id, chemical_name, action, delta, quantity_after, unit, note, created_at)
                VALUES (?, ?, 'adjust', ?, ?, ?, ?, ?)
                """,
                (chem_id, name, delta, new_qty, unit, "Updated via chemical edit", now),
            )
        row = conn.execute("SELECT * FROM chemicals WHERE id = ?", (chem_id,)).fetchone()
    return _row_to_dict(row)


def update_stock(
    db_path: str | Path,
    chem_id: int,
    action: str,
    amount: Any,
    note: str = "",
    taken_by: str = "",
    purpose: str = "",
) -> dict[str, Any]:
    """Update stock level by restocking arrived stock, consuming stock, or setting exact level."""
    existing = get_chemical(db_path, chem_id)
    if not existing:
        raise KeyError(f"Chemical {chem_id} not found.")

    parsed_amount = _parse_non_negative_float(amount, "Quantity")
    current_qty = float(existing["quantity"])
    clean_note = str(note or "").strip()
    clean_taken_by = str(taken_by or "").strip()
    clean_purpose = str(purpose or "").strip()

    if action == "restock":
        if parsed_amount <= 0:
            raise ValueError("Arrived stock quantity must be greater than 0.")
        new_qty = round(current_qty + parsed_amount, 4)
        delta = parsed_amount
        history_action = "restock"
        default_note = "New stock arrived"
    elif action == "consume":
        if parsed_amount <= 0:
            raise ValueError("Taken quantity must be greater than 0.")
        if parsed_amount > current_qty:
            raise ValueError(
                f"Cannot take {parsed_amount:g} {existing['unit']}; "
                f"only {current_qty:g} {existing['unit']} available."
            )
        if not clean_taken_by:
            raise ValueError("Name (taken by) is required when taking a chemical.")
        if not clean_purpose:
            raise ValueError("Purpose is required when taking a chemical.")
        new_qty = round(current_qty - parsed_amount, 4)
        delta = -parsed_amount
        history_action = "consume"
        default_note = f"Taken by {clean_taken_by}: {clean_purpose}"
    elif action == "set":
        new_qty = parsed_amount
        delta = round(new_qty - current_qty, 4)
        history_action = "adjust"
        default_note = "Manual stock count adjustment"
    else:
        raise ValueError("Stock action must be 'restock', 'consume', or 'set'.")

    now = utc_now_iso()
    with closing(get_connection(db_path)) as conn, conn:
        conn.execute(
            "UPDATE chemicals SET quantity = ?, updated_at = ? WHERE id = ?",
            (new_qty, now, chem_id),
        )
        conn.execute(
            """
            INSERT INTO stock_history
                (chemical_id, chemical_name, action, delta, quantity_after, unit,
                 taken_by, purpose, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chem_id,
                existing["name"],
                history_action,
                delta,
                new_qty,
                existing["unit"],
                clean_taken_by,
                clean_purpose,
                clean_note or default_note,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM chemicals WHERE id = ?", (chem_id,)).fetchone()
    return _row_to_dict(row)


def delete_chemical(db_path: str | Path, chem_id: int) -> None:
    """Delete a chemical and its stock history."""
    with closing(get_connection(db_path)) as conn, conn:
        cursor = conn.execute("DELETE FROM chemicals WHERE id = ?", (chem_id,))
        if cursor.rowcount == 0:
            raise KeyError(f"Chemical {chem_id} not found.")


def list_history(
    db_path: str | Path,
    chemical_id: int | None = None,
    limit: int = 80,
) -> list[dict[str, Any]]:
    """Return recent stock movements, optionally filtered to one chemical."""
    with closing(get_connection(db_path)) as conn, conn:
        if chemical_id is not None:
            rows = conn.execute(
                """
                SELECT * FROM stock_history
                WHERE chemical_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (chemical_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM stock_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(row) for row in rows]


def get_summary(db_path: str | Path) -> dict[str, Any]:
    """Compute dashboard summary counts across the inventory."""
    with closing(get_connection(db_path)) as conn, conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN quantity > 0 THEN 1 ELSE 0 END) AS available,
                SUM(CASE WHEN quantity <= 0 THEN 1 ELSE 0 END) AS out_of_stock,
                SUM(CASE WHEN quantity > 0 AND min_quantity > 0 AND quantity <= min_quantity THEN 1 ELSE 0 END) AS low_stock,
                SUM(CASE WHEN demand = 'High' THEN 1 ELSE 0 END) AS high_demand,
                SUM(CASE WHEN demand = 'Medium' THEN 1 ELSE 0 END) AS medium_demand,
                SUM(CASE WHEN demand = 'Low' THEN 1 ELSE 0 END) AS low_demand
            FROM chemicals
            """
        ).fetchone()
    return {
        "total": row["total"] or 0,
        "available": row["available"] or 0,
        "out_of_stock": row["out_of_stock"] or 0,
        "low_stock": row["low_stock"] or 0,
        "high_demand": row["high_demand"] or 0,
        "medium_demand": row["medium_demand"] or 0,
        "low_demand": row["low_demand"] or 0,
    }
