"""Automated tests for the Chemistry Lab Inventory backend, API handler, and PDF report."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app as lab_app
import db


class _DummySocket:
    def makefile(self, *args, **kwargs):
        return io.BytesIO()


def _invoke_handler(
    db_path: Path,
    method: str,
    path: str,
    payload: dict | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Invoke ChemLabHandler in-process without opening TCP sockets."""
    body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    headers = [f"{method} {path} HTTP/1.1", "Host: localhost"]
    if payload is not None:
        headers.append("Content-Type: application/json")
        headers.append(f"Content-Length: {len(body)}")
    raw_request = ("\r\n".join(headers) + "\r\n\r\n").encode("utf-8") + body

    class InProcessHandler(lab_app.ChemLabHandler):
        def __init__(self) -> None:
            self.db_path = db_path
            self.rfile = io.BytesIO(raw_request)
            self.wfile = io.BytesIO()
            self.client_address = ("127.0.0.1", 0)
            self.server = None
            self.request = _DummySocket()
            self.close_connection = True
            self.raw_requestline = self.rfile.readline()
            self.parse_request()
            getattr(self, f"do_{self.command}")()

        def log_message(self, format: str, *args) -> None:
            pass

    handler = InProcessHandler()
    raw_response = handler.wfile.getvalue()
    head, _, resp_body = raw_response.partition(b"\r\n\r\n")
    head_lines = head.decode("latin-1").split("\r\n")
    status_code = int(head_lines[0].split(" ", 2)[1])
    resp_headers: dict[str, str] = {}
    for line in head_lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            resp_headers[k.strip().lower()] = v.strip()
    return status_code, resp_headers, resp_body


class TestChemLabApp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_chem.db"
        db.init_db(self.db_path, seed=False)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
    ) -> tuple[int, dict]:
        status, _, body = _invoke_handler(self.db_path, method, path, payload)
        return status, json.loads(body.decode("utf-8"))

    def test_serves_frontend_assets(self) -> None:
        status, headers, body = _invoke_handler(self.db_path, "GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        self.assertIn(b"ChemStock Lab", body)

    def test_add_chemical_with_demand_and_validation(self) -> None:
        status, data = self._request_json(
            "POST",
            "/api/chemicals",
            {
                "name": "Nitric Acid (70%)",
                "formula": "HNO3",
                "quantity": 750,
                "unit": "mL",
                "min_quantity": 200,
                "demand": "High",
                "location": "Acid Cabinet A-3",
            },
        )
        self.assertEqual(status, 201)
        chem = data["chemical"]
        self.assertEqual(chem["name"], "Nitric Acid (70%)")
        self.assertEqual(chem["demand"], "High")
        self.assertEqual(chem["quantity"], 750.0)
        self.assertEqual(chem["stock_status"], "In Stock")

        # Invalid demand rejected
        bad_status, bad_data = self._request_json(
            "POST",
            "/api/chemicals",
            {"name": "Water", "quantity": 10, "unit": "L", "demand": "Critical"},
        )
        self.assertEqual(bad_status, 400)
        self.assertIn("Demand", bad_data["error"])

    def test_restock_and_consume_updates_quantity_and_history(self) -> None:
        _, created = self._request_json(
            "POST",
            "/api/chemicals",
            {"name": "Methanol", "quantity": 500, "unit": "mL", "demand": "Medium"},
        )
        chem_id = created["chemical"]["id"]

        # New shipment arrives
        status, restocked = self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {"action": "restock", "amount": 1000, "note": "Shipment #91"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(restocked["chemical"]["quantity"], 1500.0)

        # Missing name or purpose rejected when taking a chemical
        missing_name_status, missing_name_data = self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {"action": "consume", "amount": 50, "purpose": "HPLC run"},
        )
        self.assertEqual(missing_name_status, 400)
        self.assertIn("Name", missing_name_data["error"])

        missing_purpose_status, missing_purpose_data = self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {"action": "consume", "amount": 50, "taken_by": "Dr. Rao"},
        )
        self.assertEqual(missing_purpose_status, 400)
        self.assertIn("Purpose", missing_purpose_data["error"])

        # Take / consume stock with name and purpose
        status, consumed = self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {
                "action": "consume",
                "amount": 250,
                "taken_by": "Dr. Rao",
                "purpose": "HPLC mobile phase prep",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(consumed["chemical"]["quantity"], 1250.0)

        # Over-consumption rejected
        err_status, err_data = self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {
                "action": "consume",
                "amount": 5000,
                "taken_by": "Dr. Rao",
                "purpose": "Test",
            },
        )
        self.assertEqual(err_status, 400)
        self.assertIn("Cannot take", err_data["error"])

        # History contains initial, restock, consume (newest first) with taken_by and purpose
        _, hist = self._request_json("GET", f"/api/history?chemical_id={chem_id}")
        actions = [entry["action"] for entry in hist["history"]]
        self.assertEqual(actions, ["consume", "restock", "initial"])
        self.assertEqual(hist["history"][0]["taken_by"], "Dr. Rao")
        self.assertEqual(hist["history"][0]["purpose"], "HPLC mobile phase prep")

    def test_edit_and_delete_chemical(self) -> None:
        _, created = self._request_json(
            "POST",
            "/api/chemicals",
            {"name": "Hexane", "quantity": 2, "unit": "L", "demand": "Low"},
        )
        chem_id = created["chemical"]["id"]

        status, updated = self._request_json(
            "PUT",
            f"/api/chemicals/{chem_id}",
            {"name": "n-Hexane (99%)", "quantity": 3.5, "demand": "High"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["chemical"]["name"], "n-Hexane (99%)")
        self.assertEqual(updated["chemical"]["demand"], "High")
        self.assertEqual(updated["chemical"]["quantity"], 3.5)

        del_status, _ = self._request_json("DELETE", f"/api/chemicals/{chem_id}")
        self.assertEqual(del_status, 200)

        _, listing = self._request_json("GET", "/api/chemicals")
        self.assertEqual(listing["chemicals"], [])

    def test_filters_by_name_remaining_quantity_and_demand(self) -> None:
        items = [
            {"name": "Acetone", "quantity": 100, "unit": "mL", "demand": "High"},
            {"name": "Benzene", "quantity": 500, "unit": "mL", "demand": "Low"},
            {"name": "Sodium Sulfate", "quantity": 1200, "unit": "g", "demand": "Medium"},
            {"name": "Copper Sulfate", "quantity": 0, "unit": "g", "demand": "Low"},
        ]
        for item in items:
            self._request_json("POST", "/api/chemicals", item)

        # Filter by name
        _, by_name = self._request_json("GET", "/api/chemicals?name=Sulfate")
        self.assertEqual({c["name"] for c in by_name["chemicals"]}, {"Sodium Sulfate", "Copper Sulfate"})

        # Filter by remaining quantity range (100..600)
        _, by_qty = self._request_json("GET", "/api/chemicals?min_qty=100&max_qty=600")
        self.assertEqual({c["name"] for c in by_qty["chemicals"]}, {"Acetone", "Benzene"})

        # Filter by demand
        _, by_demand = self._request_json("GET", "/api/chemicals?demand=High")
        self.assertEqual([c["name"] for c in by_demand["chemicals"]], ["Acetone"])

        # Filter available (> 0)
        _, available = self._request_json("GET", "/api/chemicals?status=available")
        self.assertEqual(len(available["chemicals"]), 3)
        self.assertNotIn("Copper Sulfate", [c["name"] for c in available["chemicals"]])

    def test_pdf_report_lists_available_chemicals_and_quantities(self) -> None:
        self._request_json(
            "POST",
            "/api/chemicals",
            {"name": "Potassium Chloride", "quantity": 450, "unit": "g", "demand": "Medium"},
        )
        self._request_json(
            "POST",
            "/api/chemicals",
            {"name": "Silver Nitrate", "quantity": 0, "unit": "g", "demand": "High"},
        )

        status, headers, pdf_bytes = _invoke_handler(
            self.db_path, "GET", "/api/report/pdf?scope=available"
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("content-type"), "application/pdf")
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        reader = PdfReader(io.BytesIO(pdf_bytes))
        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Potassium Chloride", full_text)
        self.assertIn("450 g", full_text)
        self.assertIn("Medium", full_text)
        self.assertNotIn("Silver Nitrate", full_text)

    def test_per_chemical_usage_report_json_and_pdf(self) -> None:
        _, created = self._request_json(
            "POST",
            "/api/chemicals",
            {
                "name": "Chloroform",
                "formula": "CHCl3",
                "quantity": 1000,
                "unit": "mL",
                "demand": "High",
                "location": "Solvent Hood S-2",
            },
        )
        chem_id = created["chemical"]["id"]

        self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {"action": "restock", "amount": 500, "note": "Vendor Bottle #12"},
        )
        self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {
                "action": "consume",
                "amount": 150,
                "taken_by": "Anita Verma",
                "purpose": "Liquid-liquid extraction",
            },
        )
        self._request_json(
            "POST",
            f"/api/chemicals/{chem_id}/stock",
            {
                "action": "consume",
                "amount": 100,
                "taken_by": "Karthik Nair",
                "purpose": "Column chromatography",
            },
        )

        status, report = self._request_json("GET", f"/api/chemicals/{chem_id}/report")
        self.assertEqual(status, 200)
        self.assertEqual(report["usage_summary"]["times_taken"], 2)
        self.assertEqual(report["usage_summary"]["total_taken"], 250.0)
        self.assertEqual(report["usage_summary"]["total_restocked"], 500.0)

        pdf_status, headers, pdf_bytes = _invoke_handler(
            self.db_path, "GET", f"/api/chemicals/{chem_id}/report/pdf"
        )
        self.assertEqual(pdf_status, 200)
        self.assertEqual(headers.get("content-type"), "application/pdf")
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        reader = PdfReader(io.BytesIO(pdf_bytes))
        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Chloroform", full_text)
        self.assertIn("Anita Verma", full_text)
        self.assertIn("Liquid-liquid extraction", full_text)
        self.assertIn("Karthik Nair", full_text)
        self.assertIn("Column chromatography", full_text)
        self.assertIn("Vendor Bottle #12", full_text)

        not_found_status, _ = self._request_json("GET", "/api/chemicals/99999/report")
        self.assertEqual(not_found_status, 404)

    def test_serves_apk_download(self) -> None:
        status, headers, body = _invoke_handler(self.db_path, "GET", "/download/apk")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("content-type"), "application/vnd.android.package-archive")
        self.assertIn("ChemStockLab.apk", headers.get("content-disposition", ""))
        self.assertTrue(body.startswith(b"PK"))


if __name__ == "__main__":
    unittest.main()
