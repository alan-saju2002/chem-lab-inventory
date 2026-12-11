package com.chemlab.inventory;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

public class LabDbHelper extends SQLiteOpenHelper {

    private static final String DB_NAME = "chem_lab.db";
    private static final int DB_VERSION = 1;

    public LabDbHelper(Context context) {
        super(context, DB_NAME, null, DB_VERSION);
    }

    @Override
    public void onConfigure(SQLiteDatabase db) {
        super.onConfigure(db);
        db.setForeignKeyConstraintsEnabled(true);
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL(
                "CREATE TABLE IF NOT EXISTS chemicals ("
                        + "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                        + "name TEXT NOT NULL,"
                        + "formula TEXT NOT NULL DEFAULT '',"
                        + "cas_number TEXT NOT NULL DEFAULT '',"
                        + "category TEXT NOT NULL DEFAULT 'General',"
                        + "quantity REAL NOT NULL DEFAULT 0.0,"
                        + "unit TEXT NOT NULL DEFAULT 'g',"
                        + "min_quantity REAL NOT NULL DEFAULT 0.0,"
                        + "demand TEXT NOT NULL DEFAULT 'Medium',"
                        + "location TEXT NOT NULL DEFAULT '',"
                        + "notes TEXT NOT NULL DEFAULT '',"
                        + "created_at TEXT NOT NULL,"
                        + "updated_at TEXT NOT NULL"
                        + ")"
        );

        db.execSQL(
                "CREATE TABLE IF NOT EXISTS stock_history ("
                        + "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                        + "chemical_id INTEGER NOT NULL,"
                        + "chemical_name TEXT NOT NULL,"
                        + "action TEXT NOT NULL,"
                        + "delta REAL NOT NULL,"
                        + "quantity_after REAL NOT NULL,"
                        + "unit TEXT NOT NULL,"
                        + "taken_by TEXT NOT NULL DEFAULT '',"
                        + "purpose TEXT NOT NULL DEFAULT '',"
                        + "note TEXT NOT NULL DEFAULT '',"
                        + "created_at TEXT NOT NULL,"
                        + "FOREIGN KEY (chemical_id) REFERENCES chemicals(id) ON DELETE CASCADE"
                        + ")"
        );

        seedInitialData(db);
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        // Future migrations go here
    }

    private static String utcNowIso() {
        SimpleDateFormat fmt = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US);
        fmt.setTimeZone(TimeZone.getTimeZone("UTC"));
        return fmt.format(new Date());
    }

    private void seedInitialData(SQLiteDatabase db) {
        String now = utcNowIso();
        Object[][] seeds = new Object[][]{
                {"Sulfuric Acid (98%)", "H2SO4", "7664-93-9", "Acids", 2500.0, "mL", 500.0, "High", "Acid Cabinet A-1", "Store in secondary containment; wear face shield."},
                {"Sodium Hydroxide Pellets", "NaOH", "1310-73-2", "Bases", 1200.0, "g", 300.0, "High", "Base Shelf B-2", "Hygroscopic; keep tightly sealed."},
                {"Ethanol (Absolute, 99.9%)", "C2H5OH", "64-17-5", "Solvents", 4.5, "L", 1.0, "High", "Flammables Cabinet F-1", "Keep away from ignition sources."},
                {"Sodium Chloride (AR Grade)", "NaCl", "7647-14-5", "Salts", 3.2, "kg", 0.5, "Medium", "Dry Reagent Rack C-3", "Analytical reagent grade."},
                {"Hydrochloric Acid (37%)", "HCl", "7647-01-0", "Acids", 350.0, "mL", 500.0, "High", "Acid Cabinet A-2", "Below minimum threshold; reorder soon."},
                {"Acetone (HPLC Grade)", "C3H6O", "67-64-1", "Solvents", 1800.0, "mL", 500.0, "Medium", "Flammables Cabinet F-2", "Used for glassware rinsing."},
                {"Phenolphthalein Indicator (1%)", "C20H14O4", "77-09-8", "Indicators", 150.0, "mL", 50.0, "Low", "Titration Drawer T-1", "Dropper bottles."},
                {"Potassium Permanganate", "KMnO4", "7722-64-7", "Oxidizers", 0.0, "g", 100.0, "Low", "Oxidizer Locker O-1", "Out of stock; awaiting shipment."}
        };

        for (Object[] item : seeds) {
            ContentValues cv = new ContentValues();
            cv.put("name", (String) item[0]);
            cv.put("formula", (String) item[1]);
            cv.put("cas_number", (String) item[2]);
            cv.put("category", (String) item[3]);
            cv.put("quantity", (Double) item[4]);
            cv.put("unit", (String) item[5]);
            cv.put("min_quantity", (Double) item[6]);
            cv.put("demand", (String) item[7]);
            cv.put("location", (String) item[8]);
            cv.put("notes", (String) item[9]);
            cv.put("created_at", now);
            cv.put("updated_at", now);
            long id = db.insert("chemicals", null, cv);

            ContentValues hv = new ContentValues();
            hv.put("chemical_id", id);
            hv.put("chemical_name", (String) item[0]);
            hv.put("action", "initial");
            hv.put("delta", (Double) item[4]);
            hv.put("quantity_after", (Double) item[4]);
            hv.put("unit", (String) item[5]);
            hv.put("taken_by", "");
            hv.put("purpose", "");
            hv.put("note", "Initial lab inventory entry");
            hv.put("created_at", now);
            db.insert("stock_history", null, hv);
        }
    }

    private static String normalizeDemand(String raw) {
        String val = raw == null ? "Medium" : raw.trim();
        if (val.equalsIgnoreCase("High")) return "High";
        if (val.equalsIgnoreCase("Medium")) return "Medium";
        if (val.equalsIgnoreCase("Low")) return "Low";
        throw new IllegalArgumentException("Demand must be one of: High, Medium, Low.");
    }

    private static double parseNonNegative(Object raw, String fieldName, double fallback) {
        if (raw == null) return fallback;
        String s = String.valueOf(raw).trim();
        if (s.isEmpty() || "null".equals(s)) return fallback;
        try {
            double v = Double.parseDouble(s);
            if (Double.isNaN(v) || Double.isInfinite(v) || v < 0) {
                throw new IllegalArgumentException(fieldName + " cannot be negative.");
            }
            return Math.round(v * 10000.0) / 10000.0;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(fieldName + " must be a valid number.");
        }
    }

    private static Double parseOptionalFilterDouble(String raw, String fieldName) {
        if (raw == null || raw.trim().isEmpty()) return null;
        try {
            double v = Double.parseDouble(raw.trim());
            if (v < 0) {
                throw new IllegalArgumentException(fieldName + " cannot be negative.");
            }
            return v;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(fieldName + " must be a valid number.");
        }
    }

    private static JSONObject cursorToChemical(Cursor c) throws JSONException {
        JSONObject obj = new JSONObject();
        double qty = c.getDouble(c.getColumnIndexOrThrow("quantity"));
        double minQty = c.getDouble(c.getColumnIndexOrThrow("min_quantity"));
        String stockStatus;
        if (qty <= 0) {
            stockStatus = "Out of Stock";
        } else if (minQty > 0 && qty <= minQty) {
            stockStatus = "Low Stock";
        } else {
            stockStatus = "In Stock";
        }

        obj.put("id", c.getLong(c.getColumnIndexOrThrow("id")));
        obj.put("name", c.getString(c.getColumnIndexOrThrow("name")));
        obj.put("formula", c.getString(c.getColumnIndexOrThrow("formula")));
        obj.put("cas_number", c.getString(c.getColumnIndexOrThrow("cas_number")));
        obj.put("category", c.getString(c.getColumnIndexOrThrow("category")));
        obj.put("quantity", qty);
        obj.put("unit", c.getString(c.getColumnIndexOrThrow("unit")));
        obj.put("min_quantity", minQty);
        obj.put("demand", c.getString(c.getColumnIndexOrThrow("demand")));
        obj.put("location", c.getString(c.getColumnIndexOrThrow("location")));
        obj.put("notes", c.getString(c.getColumnIndexOrThrow("notes")));
        obj.put("created_at", c.getString(c.getColumnIndexOrThrow("created_at")));
        obj.put("updated_at", c.getString(c.getColumnIndexOrThrow("updated_at")));
        obj.put("stock_status", stockStatus);
        return obj;
    }

    private static JSONObject cursorToHistory(Cursor c) throws JSONException {
        JSONObject obj = new JSONObject();
        obj.put("id", c.getLong(c.getColumnIndexOrThrow("id")));
        obj.put("chemical_id", c.getLong(c.getColumnIndexOrThrow("chemical_id")));
        obj.put("chemical_name", c.getString(c.getColumnIndexOrThrow("chemical_name")));
        obj.put("action", c.getString(c.getColumnIndexOrThrow("action")));
        obj.put("delta", c.getDouble(c.getColumnIndexOrThrow("delta")));
        obj.put("quantity_after", c.getDouble(c.getColumnIndexOrThrow("quantity_after")));
        obj.put("unit", c.getString(c.getColumnIndexOrThrow("unit")));
        obj.put("taken_by", c.getString(c.getColumnIndexOrThrow("taken_by")));
        obj.put("purpose", c.getString(c.getColumnIndexOrThrow("purpose")));
        obj.put("note", c.getString(c.getColumnIndexOrThrow("note")));
        obj.put("created_at", c.getString(c.getColumnIndexOrThrow("created_at")));
        return obj;
    }

    public List<JSONObject> listChemicals(
            String name,
            String minQtyRaw,
            String maxQtyRaw,
            String demand,
            String status,
            String sort) throws JSONException {
        Double minQty = parseOptionalFilterDouble(minQtyRaw, "Minimum quantity");
        Double maxQty = parseOptionalFilterDouble(maxQtyRaw, "Maximum quantity");
        if (minQty != null && maxQty != null && minQty > maxQty) {
            throw new IllegalArgumentException("Minimum quantity cannot exceed maximum quantity.");
        }

        List<String> clauses = new ArrayList<>();
        List<String> args = new ArrayList<>();

        if (name != null && !name.trim().isEmpty()) {
            String like = "%" + name.trim() + "%";
            clauses.add("(name LIKE ? OR formula LIKE ? OR cas_number LIKE ? OR location LIKE ?)");
            args.add(like);
            args.add(like);
            args.add(like);
            args.add(like);
        }
        if (minQty != null) {
            clauses.add("quantity >= ?");
            args.add(String.valueOf(minQty));
        }
        if (maxQty != null) {
            clauses.add("quantity <= ?");
            args.add(String.valueOf(maxQty));
        }
        if (demand != null && !demand.trim().isEmpty()) {
            clauses.add("demand = ?");
            args.add(normalizeDemand(demand));
        }
        if ("available".equals(status)) {
            clauses.add("quantity > 0");
        } else if ("low".equals(status)) {
            clauses.add("quantity > 0 AND min_quantity > 0 AND quantity <= min_quantity");
        } else if ("out".equals(status)) {
            clauses.add("quantity <= 0");
        }

        String orderBy;
        if ("name_desc".equals(sort)) {
            orderBy = "LOWER(name) DESC";
        } else if ("qty_asc".equals(sort)) {
            orderBy = "quantity ASC, LOWER(name) ASC";
        } else if ("qty_desc".equals(sort)) {
            orderBy = "quantity DESC, LOWER(name) ASC";
        } else if ("demand_desc".equals(sort)) {
            orderBy = "CASE demand WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, LOWER(name) ASC";
        } else if ("updated_desc".equals(sort)) {
            orderBy = "updated_at DESC, id DESC";
        } else {
            orderBy = "LOWER(name) ASC";
        }

        String where = clauses.isEmpty() ? "" : "WHERE " + String.join(" AND ", clauses);
        String sql = "SELECT * FROM chemicals " + where + " ORDER BY " + orderBy;

        List<JSONObject> result = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery(sql, args.toArray(new String[0]))) {
            while (c.moveToNext()) {
                result.add(cursorToChemical(c));
            }
        }
        return result;
    }

    public JSONObject getSummary() throws JSONException {
        JSONObject summary = new JSONObject();
        SQLiteDatabase db = getReadableDatabase();
        String sql = "SELECT "
                + "COUNT(*) AS total,"
                + "SUM(CASE WHEN quantity > 0 THEN 1 ELSE 0 END) AS available,"
                + "SUM(CASE WHEN quantity <= 0 THEN 1 ELSE 0 END) AS out_of_stock,"
                + "SUM(CASE WHEN quantity > 0 AND min_quantity > 0 AND quantity <= min_quantity THEN 1 ELSE 0 END) AS low_stock,"
                + "SUM(CASE WHEN demand = 'High' THEN 1 ELSE 0 END) AS high_demand "
                + "FROM chemicals";
        try (Cursor c = db.rawQuery(sql, null)) {
            if (c.moveToFirst()) {
                summary.put("total", c.getInt(0));
                summary.put("available", c.getInt(1));
                summary.put("out_of_stock", c.getInt(2));
                summary.put("low_stock", c.getInt(3));
                summary.put("high_demand", c.getInt(4));
            }
        }
        return summary;
    }

    public JSONObject getChemical(long id) throws JSONException {
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery("SELECT * FROM chemicals WHERE id = ?", new String[]{String.valueOf(id)})) {
            if (c.moveToFirst()) {
                return cursorToChemical(c);
            }
        }
        return null;
    }

    public JSONObject createChemical(JSONObject data) throws JSONException {
        String name = data.optString("name", "").trim();
        if (name.isEmpty()) {
            throw new IllegalArgumentException("Chemical name is required.");
        }
        double quantity = parseNonNegative(data.opt("quantity"), "Available quantity", 0.0);
        double minQty = parseNonNegative(data.opt("min_quantity"), "Minimum threshold", 0.0);
        String demand = normalizeDemand(data.optString("demand", "Medium"));
        String unit = data.optString("unit", "g").trim();
        if (unit.isEmpty()) unit = "g";
        String formula = data.optString("formula", "").trim();
        String casNumber = data.optString("cas_number", "").trim();
        String category = data.optString("category", "General").trim();
        if (category.isEmpty()) category = "General";
        String location = data.optString("location", "").trim();
        String notes = data.optString("notes", "").trim();
        String now = utcNowIso();

        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            ContentValues cv = new ContentValues();
            cv.put("name", name);
            cv.put("formula", formula);
            cv.put("cas_number", casNumber);
            cv.put("category", category);
            cv.put("quantity", quantity);
            cv.put("unit", unit);
            cv.put("min_quantity", minQty);
            cv.put("demand", demand);
            cv.put("location", location);
            cv.put("notes", notes);
            cv.put("created_at", now);
            cv.put("updated_at", now);
            long id = db.insertOrThrow("chemicals", null, cv);

            ContentValues hv = new ContentValues();
            hv.put("chemical_id", id);
            hv.put("chemical_name", name);
            hv.put("action", "initial");
            hv.put("delta", quantity);
            hv.put("quantity_after", quantity);
            hv.put("unit", unit);
            hv.put("taken_by", "");
            hv.put("purpose", "");
            hv.put("note", "Chemical added to inventory");
            hv.put("created_at", now);
            db.insertOrThrow("stock_history", null, hv);

            db.setTransactionSuccessful();
            return getChemical(id);
        } finally {
            db.endTransaction();
        }
    }

    public JSONObject updateChemical(long id, JSONObject data) throws JSONException {
        JSONObject existing = getChemical(id);
        if (existing == null) {
            throw new IllegalStateException("Chemical " + id + " not found.");
        }
        String name = data.has("name") ? data.optString("name", "").trim() : existing.getString("name");
        if (name.isEmpty()) {
            throw new IllegalArgumentException("Chemical name is required.");
        }
        double newQty = data.has("quantity")
                ? parseNonNegative(data.opt("quantity"), "Available quantity", existing.getDouble("quantity"))
                : existing.getDouble("quantity");
        double minQty = data.has("min_quantity")
                ? parseNonNegative(data.opt("min_quantity"), "Minimum threshold", existing.getDouble("min_quantity"))
                : existing.getDouble("min_quantity");
        String demand = data.has("demand")
                ? normalizeDemand(data.optString("demand", "Medium"))
                : existing.getString("demand");
        String unit = data.has("unit") ? data.optString("unit", "g").trim() : existing.getString("unit");
        if (unit.isEmpty()) unit = existing.getString("unit");
        String formula = data.has("formula") ? data.optString("formula", "").trim() : existing.getString("formula");
        String cas = data.has("cas_number") ? data.optString("cas_number", "").trim() : existing.getString("cas_number");
        String category = data.has("category") ? data.optString("category", "General").trim() : existing.getString("category");
        if (category.isEmpty()) category = "General";
        String location = data.has("location") ? data.optString("location", "").trim() : existing.getString("location");
        String notes = data.has("notes") ? data.optString("notes", "").trim() : existing.getString("notes");
        String now = utcNowIso();

        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            ContentValues cv = new ContentValues();
            cv.put("name", name);
            cv.put("formula", formula);
            cv.put("cas_number", cas);
            cv.put("category", category);
            cv.put("quantity", newQty);
            cv.put("unit", unit);
            cv.put("min_quantity", minQty);
            cv.put("demand", demand);
            cv.put("location", location);
            cv.put("notes", notes);
            cv.put("updated_at", now);
            db.update("chemicals", cv, "id = ?", new String[]{String.valueOf(id)});

            double delta = Math.round((newQty - existing.getDouble("quantity")) * 10000.0) / 10000.0;
            if (Math.abs(delta) > 1e-9) {
                ContentValues hv = new ContentValues();
                hv.put("chemical_id", id);
                hv.put("chemical_name", name);
                hv.put("action", "adjust");
                hv.put("delta", delta);
                hv.put("quantity_after", newQty);
                hv.put("unit", unit);
                hv.put("taken_by", "");
                hv.put("purpose", "");
                hv.put("note", "Updated via chemical edit");
                hv.put("created_at", now);
                db.insertOrThrow("stock_history", null, hv);
            }
            db.setTransactionSuccessful();
            return getChemical(id);
        } finally {
            db.endTransaction();
        }
    }

    public JSONObject updateStock(long id, JSONObject body) throws JSONException {
        JSONObject existing = getChemical(id);
        if (existing == null) {
            throw new IllegalStateException("Chemical " + id + " not found.");
        }
        String action = body.optString("action", "").trim().toLowerCase(Locale.US);
        double amount = parseNonNegative(body.opt("amount"), "Quantity", -1.0);
        if (amount < 0) {
            throw new IllegalArgumentException("Quantity is required.");
        }
        String note = body.optString("note", "").trim();
        String takenBy = body.optString("taken_by", "").trim();
        String purpose = body.optString("purpose", "").trim();

        double currentQty = existing.getDouble("quantity");
        String unit = existing.getString("unit");
        double newQty;
        double delta;
        String historyAction;
        String defaultNote;

        if ("restock".equals(action)) {
            if (amount <= 0) {
                throw new IllegalArgumentException("Arrived stock quantity must be greater than 0.");
            }
            newQty = Math.round((currentQty + amount) * 10000.0) / 10000.0;
            delta = amount;
            historyAction = "restock";
            defaultNote = "New stock arrived";
        } else if ("consume".equals(action)) {
            if (amount <= 0) {
                throw new IllegalArgumentException("Taken quantity must be greater than 0.");
            }
            if (amount > currentQty) {
                throw new IllegalArgumentException("Cannot take " + amount + " " + unit + "; only " + currentQty + " " + unit + " available.");
            }
            if (takenBy.isEmpty()) {
                throw new IllegalArgumentException("Name (taken by) is required when taking a chemical.");
            }
            if (purpose.isEmpty()) {
                throw new IllegalArgumentException("Purpose is required when taking a chemical.");
            }
            newQty = Math.round((currentQty - amount) * 10000.0) / 10000.0;
            delta = -amount;
            historyAction = "consume";
            defaultNote = "Taken by " + takenBy + ": " + purpose;
        } else if ("set".equals(action)) {
            newQty = amount;
            delta = Math.round((newQty - currentQty) * 10000.0) / 10000.0;
            historyAction = "adjust";
            defaultNote = "Manual stock count adjustment";
        } else {
            throw new IllegalArgumentException("Stock action must be 'restock', 'consume', or 'set'.");
        }

        String now = utcNowIso();
        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            ContentValues cv = new ContentValues();
            cv.put("quantity", newQty);
            cv.put("updated_at", now);
            db.update("chemicals", cv, "id = ?", new String[]{String.valueOf(id)});

            ContentValues hv = new ContentValues();
            hv.put("chemical_id", id);
            hv.put("chemical_name", existing.getString("name"));
            hv.put("action", historyAction);
            hv.put("delta", delta);
            hv.put("quantity_after", newQty);
            hv.put("unit", unit);
            hv.put("taken_by", takenBy);
            hv.put("purpose", purpose);
            hv.put("note", note.isEmpty() ? defaultNote : note);
            hv.put("created_at", now);
            db.insertOrThrow("stock_history", null, hv);

            db.setTransactionSuccessful();
            return getChemical(id);
        } finally {
            db.endTransaction();
        }
    }

    public void deleteChemical(long id) {
        SQLiteDatabase db = getWritableDatabase();
        int rows = db.delete("chemicals", "id = ?", new String[]{String.valueOf(id)});
        if (rows == 0) {
            throw new IllegalStateException("Chemical " + id + " not found.");
        }
    }

    public List<JSONObject> listHistory(Long chemicalId, int limit) throws JSONException {
        List<JSONObject> rows = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        String sql = chemicalId != null
                ? "SELECT * FROM stock_history WHERE chemical_id = ? ORDER BY id DESC LIMIT ?"
                : "SELECT * FROM stock_history ORDER BY id DESC LIMIT ?";
        String[] args = chemicalId != null
                ? new String[]{String.valueOf(chemicalId), String.valueOf(limit)}
                : new String[]{String.valueOf(limit)};
        try (Cursor c = db.rawQuery(sql, args)) {
            while (c.moveToNext()) {
                rows.add(cursorToHistory(c));
            }
        }
        return rows;
    }

    public JSONObject getChemicalReport(long id) throws JSONException {
        JSONObject chem = getChemical(id);
        if (chem == null) {
            throw new IllegalStateException("Chemical " + id + " not found.");
        }
        List<JSONObject> history = listHistory(id, 500);
        int timesTaken = 0;
        double totalTaken = 0.0;
        double totalRestocked = 0.0;
        JSONArray historyArray = new JSONArray();
        for (JSONObject h : history) {
            historyArray.put(h);
            String action = h.optString("action", "");
            double delta = h.optDouble("delta", 0.0);
            if ("consume".equals(action)) {
                timesTaken += 1;
                totalTaken += Math.abs(delta);
            } else if ("restock".equals(action)) {
                totalRestocked += delta;
            }
        }
        JSONObject summary = new JSONObject();
        summary.put("times_taken", timesTaken);
        summary.put("total_taken", Math.round(totalTaken * 10000.0) / 10000.0);
        summary.put("total_restocked", Math.round(totalRestocked * 10000.0) / 10000.0);

        JSONObject resp = new JSONObject();
        resp.put("chemical", chem);
        resp.put("history", historyArray);
        resp.put("usage_summary", summary);
        return resp;
    }
}
