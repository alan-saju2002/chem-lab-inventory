package com.chemlab.inventory;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MainActivity extends Activity {

    private WebView webView;
    private LabDbHelper dbHelper;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        dbHelper = new LabDbHelper(this);

        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);

        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onJsConfirm(WebView view, String url, String message, final JsResult result) {
                new AlertDialog.Builder(MainActivity.this)
                        .setTitle("ChemStock Lab")
                        .setMessage(message)
                        .setPositiveButton("Delete", (dialog, which) -> result.confirm())
                        .setNegativeButton("Cancel", (dialog, which) -> result.cancel())
                        .setOnCancelListener(dialog -> result.cancel())
                        .show();
                return true;
            }
        });

        webView.addJavascriptInterface(new LabBridge(), "AndroidLab");
        setContentView(webView);
        webView.loadUrl("file:///android_asset/index.html");
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        webView.evaluateJavascript(
                "(function(){ return window.__closeTopOverlay ? window.__closeTopOverlay() : false; })()",
                value -> {
                    if ("true".equals(value)) {
                        return;
                    }
                    if (webView.canGoBack()) {
                        webView.goBack();
                    } else {
                        finish();
                    }
                }
        );
    }

    private void openOrSharePdf(File pdfFile, String title) {
        Uri uri = Uri.parse("content://" + PdfContentProvider.AUTHORITY + "/reports/" + pdfFile.getName());
        Intent viewIntent = new Intent(Intent.ACTION_VIEW);
        viewIntent.setDataAndType(uri, "application/pdf");
        viewIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);

        try {
            startActivity(Intent.createChooser(viewIntent, title));
        } catch (ActivityNotFoundException e) {
            Intent shareIntent = new Intent(Intent.ACTION_SEND);
            shareIntent.setType("application/pdf");
            shareIntent.putExtra(Intent.EXTRA_STREAM, uri);
            shareIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(Intent.createChooser(shareIntent, "Save or Share PDF Report"));
        }
    }

    public class LabBridge {

        private final Pattern stockPattern = Pattern.compile("^/api/chemicals/(\\d+)/stock$");
        private final Pattern reportPattern = Pattern.compile("^/api/chemicals/(\\d+)/report$");
        private final Pattern chemPattern = Pattern.compile("^/api/chemicals/(\\d+)$");

        @JavascriptInterface
        public String request(String method, String pathWithQuery, String bodyJson) {
            JSONObject wrapper = new JSONObject();
            try {
                Uri uri = Uri.parse("http://local" + pathWithQuery);
                String path = uri.getPath() == null ? "/" : uri.getPath();
                String upperMethod = method == null ? "GET" : method.toUpperCase(Locale.US);

                if ("GET".equals(upperMethod) && "/api/chemicals".equals(path)) {
                    List<JSONObject> chems = dbHelper.listChemicals(
                            uri.getQueryParameter("name"),
                            uri.getQueryParameter("min_qty"),
                            uri.getQueryParameter("max_qty"),
                            uri.getQueryParameter("demand"),
                            uri.getQueryParameter("status"),
                            uri.getQueryParameter("sort")
                    );
                    JSONArray arr = new JSONArray();
                    for (JSONObject c : chems) arr.put(c);

                    JSONObject data = new JSONObject();
                    data.put("chemicals", arr);
                    data.put("summary", dbHelper.getSummary());
                    wrapper.put("status", 200);
                    wrapper.put("data", data);
                    return wrapper.toString();
                }

                if ("POST".equals(upperMethod) && "/api/chemicals".equals(path)) {
                    JSONObject body = (bodyJson == null || bodyJson.isEmpty()) ? new JSONObject() : new JSONObject(bodyJson);
                    JSONObject created = dbHelper.createChemical(body);
                    JSONObject data = new JSONObject();
                    data.put("chemical", created);
                    wrapper.put("status", 201);
                    wrapper.put("data", data);
                    return wrapper.toString();
                }

                if ("GET".equals(upperMethod) && "/api/history".equals(path)) {
                    String chemIdParam = uri.getQueryParameter("chemical_id");
                    Long chemId = (chemIdParam != null && !chemIdParam.isEmpty()) ? Long.parseLong(chemIdParam) : null;
                    List<JSONObject> list = dbHelper.listHistory(chemId, 80);
                    JSONArray arr = new JSONArray();
                    for (JSONObject item : list) arr.put(item);
                    JSONObject data = new JSONObject();
                    data.put("history", arr);
                    wrapper.put("status", 200);
                    wrapper.put("data", data);
                    return wrapper.toString();
                }

                Matcher stockMatch = stockPattern.matcher(path);
                if ("POST".equals(upperMethod) && stockMatch.matches()) {
                    long id = Long.parseLong(stockMatch.group(1));
                    JSONObject body = new JSONObject(bodyJson == null ? "{}" : bodyJson);
                    JSONObject updated = dbHelper.updateStock(id, body);
                    JSONObject data = new JSONObject();
                    data.put("chemical", updated);
                    wrapper.put("status", 200);
                    wrapper.put("data", data);
                    return wrapper.toString();
                }

                Matcher reportMatch = reportPattern.matcher(path);
                if ("GET".equals(upperMethod) && reportMatch.matches()) {
                    long id = Long.parseLong(reportMatch.group(1));
                    JSONObject data = dbHelper.getChemicalReport(id);
                    wrapper.put("status", 200);
                    wrapper.put("data", data);
                    return wrapper.toString();
                }

                Matcher chemMatch = chemPattern.matcher(path);
                if (chemMatch.matches()) {
                    long id = Long.parseLong(chemMatch.group(1));
                    if ("PUT".equals(upperMethod)) {
                        JSONObject body = new JSONObject(bodyJson == null ? "{}" : bodyJson);
                        JSONObject updated = dbHelper.updateChemical(id, body);
                        JSONObject data = new JSONObject();
                        data.put("chemical", updated);
                        wrapper.put("status", 200);
                        wrapper.put("data", data);
                        return wrapper.toString();
                    }
                    if ("DELETE".equals(upperMethod)) {
                        dbHelper.deleteChemical(id);
                        JSONObject data = new JSONObject();
                        data.put("deleted", id);
                        wrapper.put("status", 200);
                        wrapper.put("data", data);
                        return wrapper.toString();
                    }
                }

                wrapper.put("status", 404);
                wrapper.put("error", "Endpoint not found.");
            } catch (IllegalArgumentException e) {
                try {
                    wrapper.put("status", 400);
                    wrapper.put("error", e.getMessage());
                } catch (Exception ignored) {}
            } catch (IllegalStateException e) {
                try {
                    wrapper.put("status", 404);
                    wrapper.put("error", e.getMessage());
                } catch (Exception ignored) {}
            } catch (Exception e) {
                try {
                    wrapper.put("status", 500);
                    wrapper.put("error", e.getMessage());
                } catch (Exception ignored) {}
            }
            return wrapper.toString();
        }

        @JavascriptInterface
        public void exportInventoryPdf(String scope, String queryString) {
            try {
                Uri uri = Uri.parse("http://local/api/chemicals" + (queryString != null && !queryString.isEmpty() ? "?" + queryString : ""));
                List<JSONObject> chemicals;
                String scopeLabel;
                if ("filtered".equals(scope)) {
                    chemicals = dbHelper.listChemicals(
                            uri.getQueryParameter("name"),
                            uri.getQueryParameter("min_qty"),
                            uri.getQueryParameter("max_qty"),
                            uri.getQueryParameter("demand"),
                            uri.getQueryParameter("status"),
                            uri.getQueryParameter("sort")
                    );
                    scopeLabel = "Filtered Chemicals View";
                } else if ("all".equals(scope)) {
                    chemicals = dbHelper.listChemicals(null, null, null, null, null, "name_asc");
                    scopeLabel = "All Chemicals (Including Out of Stock)";
                } else {
                    chemicals = dbHelper.listChemicals(null, null, null, null, "available", "name_asc");
                    scopeLabel = "All Available Chemicals (Quantity > 0)";
                }

                String dateStr = new SimpleDateFormat("yyyy-MM-dd-HHmmss", Locale.US).format(new Date());
                File outFile = new File(new File(getCacheDir(), "reports"), "chem-lab-inventory-" + dateStr + ".pdf");
                LabPdfGenerator.generateInventoryPdf(outFile, chemicals, scopeLabel);
                runOnUiThread(() -> openOrSharePdf(outFile, "Open Inventory PDF Report"));
            } catch (Exception e) {
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "PDF error: " + e.getMessage(), Toast.LENGTH_LONG).show());
            }
        }

        @JavascriptInterface
        public void exportChemicalPdf(long chemId, boolean onlyTaken) {
            try {
                JSONObject chem = dbHelper.getChemical(chemId);
                if (chem == null) {
                    throw new IllegalStateException("Chemical not found.");
                }
                List<JSONObject> history = dbHelper.listHistory(chemId, 500);
                String slug = chem.optString("name", "chemical").replaceAll("[^a-zA-Z0-9_-]+", "-").toLowerCase(Locale.US);
                String dateStr = new SimpleDateFormat("yyyy-MM-dd-HHmmss", Locale.US).format(new Date());
                File outFile = new File(new File(getCacheDir(), "reports"), slug + "-usage-" + dateStr + ".pdf");
                LabPdfGenerator.generateChemicalUsagePdf(outFile, chem, history, onlyTaken);
                runOnUiThread(() -> openOrSharePdf(outFile, "Open Chemical Usage PDF"));
            } catch (Exception e) {
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "PDF error: " + e.getMessage(), Toast.LENGTH_LONG).show());
            }
        }
    }
}
