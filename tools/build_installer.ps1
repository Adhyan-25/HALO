$ErrorActionPreference = 'Stop'
if (!$env:HALO_DESKTOP_VERSION) {
    $env:HALO_DESKTOP_VERSION = python -c "from app_version import VERSION; print(VERSION)"
}
if ($env:HALO_DESKTOP_VERSION -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid desktop version' }

$asset = 'https://github.com/magnitudedev/magnitude/releases/download/%40magnitudedev/cli%400.3.29/magnitude-icn-base-windows-x64-msvc.tar.gz'
curl.exe -fsSL --retry 3 $asset -o build/magnitude.tar.gz
if ($LASTEXITCODE) { throw 'Magnitude download failed' }
python tools/stage_magnitude.py build/magnitude.tar.gz
if ($LASTEXITCODE) { throw 'Magnitude failed verification' }

$llama = 'https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-win-vulkan-x64.zip'
curl.exe -fsSL --retry 3 $llama -o build/llama.zip
if ($LASTEXITCODE) { throw 'llama.cpp download failed' }
python tools/stage_llama.py build/llama.zip
if ($LASTEXITCODE) { throw 'llama.cpp failed verification' }

curl.exe -fsSL --retry 3 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -o build/WebView2.exe
if ($LASTEXITCODE) { throw 'WebView2 bootstrapper download failed' }
$signature = Get-AuthenticodeSignature build/WebView2.exe
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=Microsoft Corporation,') {
    throw 'WebView2 bootstrapper signature failed verification'
}

& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /Qp tools\halo.iss
if ($LASTEXITCODE) { throw 'Installer build failed' }
$hash = (Get-FileHash dist/HALO-Setup.exe -Algorithm SHA256).Hash.ToLowerInvariant()
Add-Content dist/SHA256SUMS.txt "$hash  HALO-Setup.exe" -Encoding utf8
