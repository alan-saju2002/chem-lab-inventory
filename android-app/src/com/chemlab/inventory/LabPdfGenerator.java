package com.chemlab.inventory;

import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.pdf.PdfDocument;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.text.DecimalFormat;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

public class LabPdfGenerator {

    private static final int PAGE_WIDTH = 595;
    private static final int PAGE_HEIGHT = 842;
    private static final int MARGIN = 36;
    private static final int CONTENT_WIDTH = PAGE_WIDTH - (MARGIN * 2);
    private static final int FOOTER_TOP = PAGE_HEIGHT - 38;

    private static final int COLOR_TEAL = Color.rgb(15, 118, 110);
    private static final int COLOR_SLATE = Color.rgb(51, 65, 85);
    private static final int COLOR_DARK = Color.rgb(15, 23, 42);
    private static final int COLOR_MUTED = Color.rgb(100, 116, 139);
    private static final int COLOR_BORDER = Color.rgb(203, 213, 225);
    private static final int COLOR_STRIPE = Color.rgb(248, 250, 252);
    private static final int COLOR_SUMMARY_BG = Color.rgb(241, 245, 249);
    private static final int COLOR_RED = Color.rgb(185, 28, 28);
    private static final int COLOR_AMBER = Color.rgb(180, 83, 9);
    private static final int COLOR_GREEN = Color.rgb(21, 128, 61);

    private static String formatQty(double qty, String unit) {
        DecimalFormat df = new DecimalFormat("#,##0.####");
        String num = df.format(qty);
        return (unit != null && !unit.trim().isEmpty()) ? (num + " " + unit.trim()) : num;
    }

    private static String formatTs(String iso) {
        if (iso == null || iso.isEmpty()) return "—";
        return iso.replace("T", " ").replace("Z", " UTC");
    }

    private static final class PdfWriter {
        final PdfDocument doc = new PdfDocument();
        final List<PdfDocument.Page> pages = new ArrayList<>();
        PdfDocument.Page currentPage;
        Canvas canvas;
        int y = MARGIN;
        int pageNum = 0;

        final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint titlePaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint sectionPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint bodyPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint boldPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint mutedPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        final TextPaint headerCellPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);

        PdfWriter() {
            strokePaint.setStyle(Paint.Style.STROKE);
            strokePaint.setColor(COLOR_BORDER);
            strokePaint.setStrokeWidth(0.75f);

            titlePaint.setColor(COLOR_DARK);
            titlePaint.setTextSize(16f);
            titlePaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));

            sectionPaint.setColor(COLOR_TEAL);
            sectionPaint.setTextSize(11f);
            sectionPaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));

            bodyPaint.setColor(COLOR_DARK);
            bodyPaint.setTextSize(8.5f);

            boldPaint.setColor(COLOR_DARK);
            boldPaint.setTextSize(8.5f);
            boldPaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));

            mutedPaint.setColor(COLOR_MUTED);
            mutedPaint.setTextSize(7.5f);

            headerCellPaint.setColor(Color.WHITE);
            headerCellPaint.setTextSize(8.5f);
            headerCellPaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));

            newPage();
        }

        void newPage() {
            if (currentPage != null) {
                drawFooter();
                doc.finishPage(currentPage);
            }
            pageNum += 1;
            PdfDocument.PageInfo info = new PdfDocument.PageInfo.Builder(PAGE_WIDTH, PAGE_HEIGHT, pageNum).create();
            currentPage = doc.startPage(info);
            canvas = currentPage.getCanvas();
            y = MARGIN;
        }

        void drawFooter() {
            strokePaint.setColor(COLOR_BORDER);
            strokePaint.setStrokeWidth(0.7f);
            canvas.drawLine(MARGIN, FOOTER_TOP, PAGE_WIDTH - MARGIN, FOOTER_TOP, strokePaint);
            canvas.drawText("ChemStock Lab Inventory", MARGIN, FOOTER_TOP + 14, mutedPaint);
            String pageStr = "Page " + pageNum;
            float w = mutedPaint.measureText(pageStr);
            canvas.drawText(pageStr, PAGE_WIDTH - MARGIN - w, FOOTER_TOP + 14, mutedPaint);
        }

        void ensureSpace(int heightNeeded) {
            if (y + heightNeeded > FOOTER_TOP - 10) {
                newPage();
            }
        }

        StaticLayout layoutText(String text, TextPaint paint, int width) {
            String safe = text == null ? "" : text;
            return StaticLayout.Builder.obtain(safe, 0, safe.length(), paint, Math.max(10, width))
                    .setAlignment(Layout.Alignment.ALIGN_NORMAL)
                    .setLineSpacing(1.5f, 1.0f)
                    .build();
        }

        void drawHeader(String title, String subtitle, String rightMeta) {
            StaticLayout leftLayout = layoutText(title, titlePaint, 340);
            StaticLayout subLayout = layoutText(subtitle, mutedPaint, 340);
            StaticLayout rightLayout = layoutText(rightMeta, mutedPaint, 170);

            int h = Math.max(leftLayout.getHeight() + subLayout.getHeight() + 4, rightLayout.getHeight()) + 10;
            canvas.save();
            canvas.translate(MARGIN, y);
            leftLayout.draw(canvas);
            canvas.translate(0, leftLayout.getHeight() + 3);
            subLayout.draw(canvas);
            canvas.restore();

            canvas.save();
            canvas.translate(PAGE_WIDTH - MARGIN - 170, y + 2);
            rightLayout.draw(canvas);
            canvas.restore();

            y += h;
            fillPaint.setColor(COLOR_TEAL);
            canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + 1.5f, fillPaint);
            y += 12;
        }

        void drawSummaryStrip(String[] items) {
            int boxHeight = 28;
            ensureSpace(boxHeight + 10);
            fillPaint.setColor(COLOR_SUMMARY_BG);
            canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + boxHeight, fillPaint);
            strokePaint.setColor(COLOR_BORDER);
            canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + boxHeight, strokePaint);

            float colW = (float) CONTENT_WIDTH / items.length;
            for (int i = 0; i < items.length; i++) {
                canvas.drawText(items[i], MARGIN + (i * colW) + 6, y + 17, boldPaint);
            }
            y += boxHeight + 14;
        }

        void drawTable(String[] headers, int[] widths, List<String[]> rows, List<int[]> cellColors, int headerBgColor) {
            int padX = 5;
            int padY = 5;
            drawTableHeader(headers, widths, headerBgColor, padX, padY);

            for (int r = 0; r < rows.size(); r++) {
                String[] row = rows.get(r);
                int[] colors = (cellColors != null && r < cellColors.size()) ? cellColors.get(r) : null;

                StaticLayout[] layouts = new StaticLayout[row.length];
                int maxH = 0;
                for (int c = 0; c < row.length; c++) {
                    TextPaint p = new TextPaint(bodyPaint);
                    if (colors != null && colors[c] != 0) {
                        p.setColor(colors[c]);
                        p.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));
                    }
                    layouts[c] = layoutText(row[c], p, widths[c] - (padX * 2));
                    if (layouts[c].getHeight() > maxH) {
                        maxH = layouts[c].getHeight();
                    }
                }
                int rowH = maxH + (padY * 2);

                if (y + rowH > FOOTER_TOP - 10) {
                    newPage();
                    drawTableHeader(headers, widths, headerBgColor, padX, padY);
                }

                if (r % 2 == 1) {
                    fillPaint.setColor(COLOR_STRIPE);
                    canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + rowH, fillPaint);
                }
                strokePaint.setColor(COLOR_BORDER);
                canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + rowH, strokePaint);

                int x = MARGIN;
                for (int c = 0; c < row.length; c++) {
                    if (c > 0) {
                        canvas.drawLine(x, y, x, y + rowH, strokePaint);
                    }
                    canvas.save();
                    canvas.translate(x + padX, y + padY);
                    layouts[c].draw(canvas);
                    canvas.restore();
                    x += widths[c];
                }
                y += rowH;
            }
        }

        private void drawTableHeader(String[] headers, int[] widths, int bgColor, int padX, int padY) {
            StaticLayout[] layouts = new StaticLayout[headers.length];
            int maxH = 0;
            for (int c = 0; c < headers.length; c++) {
                layouts[c] = layoutText(headers[c], headerCellPaint, widths[c] - (padX * 2));
                if (layouts[c].getHeight() > maxH) maxH = layouts[c].getHeight();
            }
            int rowH = maxH + (padY * 2);
            ensureSpace(rowH + 10);

            fillPaint.setColor(bgColor);
            canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + rowH, fillPaint);
            strokePaint.setColor(COLOR_BORDER);
            canvas.drawRect(MARGIN, y, PAGE_WIDTH - MARGIN, y + rowH, strokePaint);

            int x = MARGIN;
            for (int c = 0; c < headers.length; c++) {
                if (c > 0) {
                    canvas.drawLine(x, y, x, y + rowH, strokePaint);
                }
                canvas.save();
                canvas.translate(x + padX, y + padY);
                layouts[c].draw(canvas);
                canvas.restore();
                x += widths[c];
            }
            y += rowH;
        }

        void finishAndWrite(File outFile) throws IOException {
            if (currentPage != null) {
                drawFooter();
                doc.finishPage(currentPage);
                currentPage = null;
            }
            File parent = outFile.getParentFile();
            if (parent != null && !parent.exists()) {
                parent.mkdirs();
            }
            try (FileOutputStream fos = new FileOutputStream(outFile)) {
                doc.writeTo(fos);
            } finally {
                doc.close();
            }
        }
    }

    public static void generateInventoryPdf(
            File outFile,
            List<JSONObject> chemicals,
            String scopeLabel) throws IOException {
        PdfWriter w = new PdfWriter();
        String now = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US).format(new Date());
        w.drawHeader(
                "Chemistry Lab — Chemicals Report",
                "Scope: " + scopeLabel,
                "Generated: " + now
        );

        int high = 0, med = 0, low = 0, lowStock = 0;
        for (JSONObject c : chemicals) {
            String d = c.optString("demand", "Medium");
            if ("High".equals(d)) high++;
            else if ("Low".equals(d)) low++;
            else med++;
            if ("Low Stock".equals(c.optString("stock_status", ""))) lowStock++;
        }

        w.drawSummaryStrip(new String[]{
                "Listed: " + chemicals.size(),
                "High: " + high,
                "Medium: " + med,
                "Low: " + low,
                "Low Stock: " + lowStock
        });

        if (chemicals.isEmpty()) {
            w.canvas.drawText("No chemicals matched the selected criteria.", MARGIN, w.y + 12, w.mutedPaint);
        } else {
            String[] headers = {"#", "Chemical & Details", "Category", "Location", "Demand", "Available Qty", "Status"};
            int[] widths = {24, 155, 68, 86, 52, 74, 64}; // sums to 523 == CONTENT_WIDTH
            List<String[]> rows = new ArrayList<>();
            List<int[]> colors = new ArrayList<>();

            for (int i = 0; i < chemicals.size(); i++) {
                JSONObject c = chemicals.get(i);
                StringBuilder details = new StringBuilder(c.optString("name", ""));
                String formula = c.optString("formula", "");
                String cas = c.optString("cas_number", "");
                if (!formula.isEmpty() || !cas.isEmpty()) {
                    details.append("\n");
                    if (!formula.isEmpty()) details.append("Formula: ").append(formula);
                    if (!formula.isEmpty() && !cas.isEmpty()) details.append(" | ");
                    if (!cas.isEmpty()) details.append("CAS: ").append(cas);
                }

                String demand = c.optString("demand", "Medium");
                String status = c.optString("stock_status", "In Stock");
                String qtyStr = formatQty(c.optDouble("quantity", 0), c.optString("unit", ""));

                rows.add(new String[]{
                        String.valueOf(i + 1),
                        details.toString(),
                        c.optString("category", "—"),
                        c.optString("location", "").isEmpty() ? "—" : c.optString("location", ""),
                        demand,
                        qtyStr,
                        status
                });

                int demandColor = "High".equals(demand) ? COLOR_RED : ("Low".equals(demand) ? COLOR_TEAL : COLOR_AMBER);
                int statusColor = "Out of Stock".equals(status) ? COLOR_RED : ("Low Stock".equals(status) ? COLOR_AMBER : COLOR_GREEN);
                colors.add(new int[]{0, 0, 0, 0, demandColor, COLOR_DARK, statusColor});
            }

            w.drawTable(headers, widths, rows, colors, COLOR_TEAL);
        }

        w.finishAndWrite(outFile);
    }

    public static void generateChemicalUsagePdf(
            File outFile,
            JSONObject chemical,
            List<JSONObject> history,
            boolean onlyTaken) throws IOException {
        PdfWriter w = new PdfWriter();
        String chemName = chemical.optString("name", "Chemical");
        String unit = chemical.optString("unit", "");
        String now = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US).format(new Date());

        List<String> metaParts = new ArrayList<>();
        if (!chemical.optString("formula", "").isEmpty()) metaParts.add("Formula: " + chemical.optString("formula"));
        if (!chemical.optString("cas_number", "").isEmpty()) metaParts.add("CAS: " + chemical.optString("cas_number"));
        if (!chemical.optString("category", "").isEmpty()) metaParts.add("Category: " + chemical.optString("category"));
        if (!chemical.optString("location", "").isEmpty()) metaParts.add("Location: " + chemical.optString("location"));
        String meta = metaParts.isEmpty() ? "Laboratory Reagent" : String.join(" | ", metaParts);

        w.drawHeader(
                chemName,
                meta,
                "Chemical Usage Report\nGenerated: " + now + "\nStatus: " + chemical.optString("stock_status", "In Stock")
        );

        List<JSONObject> taken = new ArrayList<>();
        List<JSONObject> other = new ArrayList<>();
        double totalTaken = 0;
        double totalRestocked = 0;
        for (JSONObject h : history) {
            String act = h.optString("action", "");
            if ("consume".equals(act)) {
                taken.add(h);
                totalTaken += Math.abs(h.optDouble("delta", 0));
            } else {
                other.add(h);
                if ("restock".equals(act)) {
                    totalRestocked += h.optDouble("delta", 0);
                }
            }
        }

        w.drawSummaryStrip(new String[]{
                "Avail: " + formatQty(chemical.optDouble("quantity", 0), unit),
                "Demand: " + chemical.optString("demand", "Medium"),
                "Times Taken: " + taken.size(),
                "Taken: " + formatQty(totalTaken, unit),
                "Restocked: " + formatQty(totalRestocked, unit)
        });

        w.ensureSpace(24);
        w.canvas.drawText("Who Used This Chemical (Usage Log)", MARGIN, w.y + 10, w.sectionPaint);
        w.y += 18;

        if (taken.isEmpty()) {
            w.canvas.drawText("No usage records yet — nobody has taken this chemical.", MARGIN, w.y + 10, w.mutedPaint);
            w.y += 20;
        } else {
            String[] headers = {"#", "Date / Time", "Taken By", "Qty Taken", "Purpose", "Balance"};
            int[] widths = {22, 96, 102, 68, 160, 75}; // sums to 523
            List<String[]> rows = new ArrayList<>();
            List<int[]> colors = new ArrayList<>();
            for (int i = 0; i < taken.size(); i++) {
                JSONObject h = taken.get(i);
                String hUnit = h.optString("unit", unit);
                rows.add(new String[]{
                        String.valueOf(i + 1),
                        formatTs(h.optString("created_at", "")),
                        h.optString("taken_by", "").isEmpty() ? "—" : h.optString("taken_by"),
                        "-" + formatQty(Math.abs(h.optDouble("delta", 0)), hUnit),
                        h.optString("purpose", "").isEmpty() ? h.optString("note", "—") : h.optString("purpose"),
                        formatQty(h.optDouble("quantity_after", 0), hUnit)
                });
                colors.add(new int[]{0, 0, COLOR_DARK, COLOR_RED, 0, 0});
            }
            w.drawTable(headers, widths, rows, colors, COLOR_TEAL);
        }

        if (!onlyTaken && !other.isEmpty()) {
            w.y += 16;
            w.ensureSpace(24);
            w.canvas.drawText("Stock Arrivals & Adjustments", MARGIN, w.y + 10, w.sectionPaint);
            w.y += 18;

            String[] headers = {"#", "Date / Time", "Action", "Change", "Balance", "Notes"};
            int[] widths = {22, 96, 62, 74, 78, 191}; // sums to 523
            List<String[]> rows = new ArrayList<>();
            List<int[]> colors = new ArrayList<>();
            for (int i = 0; i < other.size(); i++) {
                JSONObject h = other.get(i);
                double delta = h.optDouble("delta", 0);
                String hUnit = h.optString("unit", unit);
                String sign = delta > 0 ? "+" : "";
                rows.add(new String[]{
                        String.valueOf(i + 1),
                        formatTs(h.optString("created_at", "")),
                        h.optString("action", "").toUpperCase(Locale.US),
                        sign + formatQty(delta, hUnit),
                        formatQty(h.optDouble("quantity_after", 0), hUnit),
                        h.optString("note", "").isEmpty() ? "—" : h.optString("note")
                });
                colors.add(new int[]{0, 0, 0, delta >= 0 ? COLOR_GREEN : COLOR_RED, 0, 0});
            }
            w.drawTable(headers, widths, rows, colors, COLOR_SLATE);
        }

        w.finishAndWrite(outFile);
    }
}
