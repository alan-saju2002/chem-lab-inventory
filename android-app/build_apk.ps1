$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$AndroidDir = $PSScriptRoot
$BuildDir = Join-Path $AndroidDir "build"
$AssetsDir = Join-Path $AndroidDir "assets"
$GenDir = Join-Path $BuildDir "gen"
$ClassesDir = Join-Path $BuildDir "classes"
$ResFlatDir = Join-Path $BuildDir "res_flat"
$DexDir = Join-Path $BuildDir "dex"

$JbrHome = "C:\Program Files\Android\Android Studio\jbr"
$JbrBin = Join-Path $JbrHome "bin"
$env:JAVA_HOME = $JbrHome
$env:PATH = "$JbrBin;$env:PATH"
$Javac = Join-Path $JbrBin "javac.exe"
$Keytool = Join-Path $JbrBin "keytool.exe"

$SdkDir = Join-Path $env:LOCALAPPDATA "Android\Sdk"
$BuildTools = Join-Path $SdkDir "build-tools\36.0.0"
$PlatformJar = Join-Path $SdkDir "platforms\android-36\android.jar"

$Aapt2 = Join-Path $BuildTools "aapt2.exe"
$D8 = Join-Path $BuildTools "d8.bat"
$Zipalign = Join-Path $BuildTools "zipalign.exe"
$Apksigner = Join-Path $BuildTools "apksigner.bat"

# Clean build directory
if (Test-Path $BuildDir) { Remove-Item -Recurse -Force $BuildDir }
New-Item -ItemType Directory -Force -Path $AssetsDir, $GenDir, $ClassesDir, $ResFlatDir, $DexDir | Out-Null

# 1. Sync web UI assets for Android file:///android_asset/
$StaticDir = Join-Path $RootDir "static"
$IndexHtml = Get-Content -Raw -Encoding UTF8 (Join-Path $StaticDir "index.html")
$IndexHtml = $IndexHtml.Replace('href="/static/styles.css"', 'href="styles.css"').Replace('src="/static/app.js"', 'src="app.js"')
[System.IO.File]::WriteAllText((Join-Path $AssetsDir "index.html"), $IndexHtml, (New-Object System.Text.UTF8Encoding($false)))
Copy-Item -Force (Join-Path $StaticDir "styles.css") (Join-Path $AssetsDir "styles.css")
Copy-Item -Force (Join-Path $StaticDir "app.js") (Join-Path $AssetsDir "app.js")

# 2. Compile resources with aapt2
& $Aapt2 compile --dir (Join-Path $AndroidDir "res") -o (Join-Path $ResFlatDir "resources.zip")
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }

$BaseApk = Join-Path $BuildDir "base.apk"
& $Aapt2 link `
    -o $BaseApk `
    --manifest (Join-Path $AndroidDir "AndroidManifest.xml") `
    -I $PlatformJar `
    --java $GenDir `
    -A $AssetsDir `
    --min-sdk-version 24 `
    --target-sdk-version 35 `
    (Join-Path $ResFlatDir "resources.zip")
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

# 3. Compile Java sources
$JavaFiles = @(Get-ChildItem -Recurse -Filter "*.java" -Path (Join-Path $AndroidDir "src"), $GenDir | ForEach-Object { $_.FullName })
& $Javac --release 11 -encoding UTF-8 -classpath $PlatformJar -d $ClassesDir @JavaFiles
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

# 4. Convert .class files to classes.dex with d8
$ClassFiles = @(Get-ChildItem -Recurse -Filter "*.class" -Path $ClassesDir | ForEach-Object { $_.FullName })
& $D8 --min-api 24 --lib $PlatformJar --output $DexDir @ClassFiles
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

# 5. Package classes.dex into base.apk
python -c "import zipfile; z = zipfile.ZipFile(r'$BaseApk', 'a'); z.write(r'$DexDir\classes.dex', 'classes.dex', zipfile.ZIP_DEFLATED); z.close()"
if ($LASTEXITCODE -ne 0) { throw "Failed to add classes.dex to APK" }

# 6. Align APK
$AlignedApk = Join-Path $BuildDir "aligned.apk"
& $Zipalign -p -f 4 $BaseApk $AlignedApk
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

# 7. Ensure debug keystore exists and sign APK
$Keystore = Join-Path $AndroidDir "debug.keystore"
if (-not (Test-Path $Keystore)) {
    & $Keytool -genkeypair `
        -v `
        -keystore $Keystore `
        -storepass android `
        -alias androiddebugkey `
        -keypass android `
        -keyalg RSA `
        -keysize 2048 `
        -validity 10000 `
        -dname "CN=ChemStock Lab,O=Chemistry Lab,C=US"
    if ($LASTEXITCODE -ne 0) { throw "keytool failed" }
}

$OutApk = Join-Path $RootDir "ChemStockLab.apk"
& $Apksigner sign `
    --ks $Keystore `
    --ks-pass pass:android `
    --key-pass pass:android `
    --ks-key-alias androiddebugkey `
    --out $OutApk `
    $AlignedApk
if ($LASTEXITCODE -ne 0) { throw "apksigner sign failed" }

& $Apksigner verify --verbose $OutApk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed" }

Write-Host "APK built and verified successfully: $OutApk"
