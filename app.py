"""HTTP server and REST API for the Chemistry Lab Inventory application."""

from __future__ import annotations

import json
import mimetypes
import os
import re
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import db
from pdf_report import generate_chemical_usage_pdf, generate_inventory_pdf

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DB_PATH = BASE_DIR / "chem_lab.db"


def _parse_optional_float(raw: str | None, field_name: str) -> float | None:
    if raw is None or raw.strip() == "":
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return value


class ChemLabHandler(BaseHTTPRequestHandler):
    """Request handler serving static assets, JSON APIs, and PDF reports."""

    db_path: Path = DEFAULT_DB_PATH

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output concise
        print(f"[{self.log_date_time_string()}] {format % args}")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        self._send_json({"error": message}, status=status)

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length", "0")
        try:
            length = int(length_header)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be valid JSON.") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_static(self, rel_path: str) -> None:
        clean_rel = rel_path.lstrip("/")
        if not clean_rel:
            clean_rel = "index.html"
        target = (STATIC_DIR / clean_rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        content_type, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _query_filters(self, qs: dict[str, list[str]]) -> dict[str, Any]:
        def first(key: str, default: str = "") -> str:
            vals = qs.get(key)
            return vals[0] if vals else default

        min_qty = _parse_optional_float(first("min_qty"), "Minimum quantity")
        max_qty = _parse_optional_float(first("max_qty"), "Maximum quantity")
        if min_qty is not None and max_qty is not None and min_qty > max_qty:
            raise ValueError("Minimum quantity cannot exceed maximum quantity.")

        return {
            "name": first("name"),
            "min_qty": min_qty,
            "max_qty": max_qty,
            "demand": first("demand"),
            "status": first("status"),
            "category": first("category"),
            "sort": first("sort", "name_asc"),
        }

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        try:
            if path == "/" or path == "/index.html":
                self._serve_static("index.html")
                return

            if path.startswith("/static/"):
                self._serve_static(path[len("/static/"):])
                return

            if path in ("/download/apk", "/ChemStockLab.apk"):
                apk_path = BASE_DIR / "ChemStockLab.apk"
                if not apk_path.is_file():
                    self._send_error_json("APK file not found.", status=HTTPStatus.NOT_FOUND)
                    return
                apk_bytes = apk_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", 'attachment; filename="ChemStockLab.apk"')
                self.send_header("Content-Length", str(len(apk_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(apk_bytes)
                return

            if path == "/api/health":
                self._send_json({"status": "ok"})
                return

            if path == "/api/chemicals":
                filters = self._query_filters(qs)
                chemicals = db.list_chemicals(self.db_path, **filters)
                summary = db.get_summary(self.db_path)
                self._send_json({"chemicals": chemicals, "summary": summary})
                return

            if path == "/api/history":
                chem_id_raw = qs.get("chemical_id", [None])[0]
                chem_id = int(chem_id_raw) if chem_id_raw else None
                history = db.list_history(self.db_path, chemical_id=chem_id)
                self._send_json({"history": history})
                return

            if path == "/api/report/pdf":
                scope = (qs.get("scope", ["available"])[0] or "available").lower()
                if scope == "filtered":
                    filters = self._query_filters(qs)
                    chemicals = db.list_chemicals(self.db_path, **filters)
                    scope_label = "Filtered Chemicals View"
                elif scope == "all":
                    chemicals = db.list_chemicals(self.db_path, sort="name_asc")
                    scope_label = "All Chemicals (Including Out of Stock)"
                else:
                    chemicals = db.list_chemicals(self.db_path, status="available", sort="name_asc")
                    scope_label = "All Available Chemicals (Quantity > 0)"

                pdf_bytes = generate_inventory_pdf(chemicals, scope_label=scope_label)
                filename = f"chem-lab-inventory-{datetime.now().strftime('%Y-%m-%d')}.pdf"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(pdf_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(pdf_bytes)
                return

            chem_report_match = re.fullmatch(r"/api/chemicals/(\d+)/report", path)
            if chem_report_match:
                chem_id = int(chem_report_match.group(1))
                chemical = db.get_chemical(self.db_path, chem_id)
                if not chemical:
                    raise KeyError(f"Chemical {chem_id} not found.")
                history = db.list_history(self.db_path, chemical_id=chem_id, limit=500)
                taken_entries = [h for h in history if h.get("action") == "consume"]
                total_taken = round(sum(abs(float(h.get("delta", 0))) for h in taken_entries), 4)
                total_restocked = round(
                    sum(float(h.get("delta", 0)) for h in history if h.get("action") == "restock"),
                    4,
                )
                self._send_json(
                    {
                        "chemical": chemical,
                        "history": history,
                        "usage_summary": {
                            "times_taken": len(taken_entries),
                            "total_taken": total_taken,
                            "total_restocked": total_restocked,
                        },
                    }
                )
                return

            chem_pdf_match = re.fullmatch(r"/api/chemicals/(\d+)/report/pdf", path)
            if chem_pdf_match:
                chem_id = int(chem_pdf_match.group(1))
                chemical = db.get_chemical(self.db_path, chem_id)
                if not chemical:
                    raise KeyError(f"Chemical {chem_id} not found.")
                history = db.list_history(self.db_path, chemical_id=chem_id, limit=500)
                only_taken = qs.get("only_taken", ["0"])[0] in ("1", "true", "yes")
                pdf_bytes = generate_chemical_usage_pdf(chemical, history, only_taken=only_taken)
                safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", chemical["name"]).strip("-").lower() or f"chemical-{chem_id}"
                filename = f"{safe_slug}-usage-report-{datetime.now().strftime('%Y-%m-%d')}.pdf"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(pdf_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(pdf_bytes)
                return

            self._send_error_json("Endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except KeyError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_error_json(f"Internal server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/chemicals":
                body = self._read_json_body()
                created = db.create_chemical(self.db_path, body)
                self._send_json({"chemical": created}, status=HTTPStatus.CREATED)
                return

            stock_match = re.fullmatch(r"/api/chemicals/(\d+)/stock", path)
            if stock_match:
                chem_id = int(stock_match.group(1))
                body = self._read_json_body()
                action = str(body.get("action", "")).strip().lower()
                amount = body.get("amount")
                note = str(body.get("note", ""))
                taken_by = str(body.get("taken_by", ""))
                purpose = str(body.get("purpose", ""))
                updated = db.update_stock(
                    self.db_path,
                    chem_id,
                    action,
                    amount,
                    note=note,
                    taken_by=taken_by,
                    purpose=purpose,
                )
                self._send_json({"chemical": updated})
                return

            self._send_error_json("Endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except KeyError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_error_json(f"Internal server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            chem_match = re.fullmatch(r"/api/chemicals/(\d+)", path)
            if chem_match:
                chem_id = int(chem_match.group(1))
                body = self._read_json_body()
                updated = db.update_chemical(self.db_path, chem_id, body)
                self._send_json({"chemical": updated})
                return

            self._send_error_json("Endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except KeyError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_error_json(f"Internal server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            chem_match = re.fullmatch(r"/api/chemicals/(\d+)", path)
            if chem_match:
                chem_id = int(chem_match.group(1))
                db.delete_chemical(self.db_path, chem_id)
                self._send_json({"deleted": chem_id})
                return

            self._send_error_json("Endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except KeyError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_error_json(f"Internal server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8050,
    db_path: Path = DEFAULT_DB_PATH,
    seed: bool = True,
) -> ThreadingHTTPServer:
    """Initialize SQLite and create a configured ThreadingHTTPServer instance."""
    db.init_db(db_path, seed=seed)

    class ConfiguredHandler(ChemLabHandler):
        pass

    ConfiguredHandler.db_path = db_path
    return ThreadingHTTPServer((host, port), ConfiguredHandler)


def main() -> None:
    host = os.environ.get("CHEM_LAB_HOST", "127.0.0.1")
    port = int(os.environ.get("CHEM_LAB_PORT", "8050"))
    server = create_server(host=host, port=port)
    print(f"Chemistry Lab Inventory running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
