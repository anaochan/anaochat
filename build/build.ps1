# Gera o pacote distribuível do anãochat para Windows:
#   release\anaochat-windows-x64.zip  (anaochat.exe + motor llama.cpp Vulkan + LoRAs treinados)
# Uso (na raiz do repositório):  powershell -ExecutionPolicy Bypass -File build\build.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$LlamaBuild = "b12855"

# 1. ambiente Python
if (-not (Test-Path .venv)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { uv venv -p 3.12 .venv } else { py -3.12 -m venv .venv }
}
$Py = ".venv\Scripts\python.exe"
if (Get-Command uv -ErrorAction SilentlyContinue) { uv pip install -q -p .venv -r requirements.txt } else { cmd /c "$Py -m ensurepip >nul 2>&1"; & $Py -m pip install -q -r requirements.txt }

# 2. ícone e exe
& $Py build\fazer_icone.py
& $Py -m PyInstaller --noconfirm --clean --distpath dist --workpath build\work build\anaochat.spec
$Dist = "dist\anaochat"

# 3. motor llama.cpp (Vulkan: roda em GPU NVIDIA/AMD/Intel e cai pra CPU sozinho)
if (-not (Test-Path llama\llama-server.exe)) {
    $zip = "build\work\llama-vulkan.zip"
    Invoke-WebRequest "https://github.com/ggml-org/llama.cpp/releases/download/$LlamaBuild/llama-$LlamaBuild-bin-win-vulkan-x64.zip" -OutFile $zip
    Expand-Archive $zip -DestinationPath llama -Force
}
New-Item -ItemType Directory -Force "$Dist\llama" | Out-Null
Get-ChildItem llama | Where-Object { $_.Name -match '^(ggml.*\.dll|llama\.dll|llama-common\.dll|llama-server.*|mtmd\.dll|libomp\.dll|LICENSE.*)$' } |
    Copy-Item -Destination "$Dist\llama" -Force

# 4. LoRAs treinados (adapters\*.gguf, gerados por treino\)
New-Item -ItemType Directory -Force "$Dist\adapters" | Out-Null
Get-ChildItem adapters -Filter *.gguf -ErrorAction SilentlyContinue | Copy-Item -Destination "$Dist\adapters" -Force

# 5. garante que nada no pacote identifica quem gerou (usuário do Windows, pasta pessoal)
& $Py build\checar_rastros.py $Dist
if ($LASTEXITCODE -ne 0) { throw "Rastros pessoais no pacote; veja a lista acima." }

# 6. leia-me e zip
Copy-Item build\LEIA-ME.txt "$Dist\LEIA-ME.txt" -Force
Copy-Item LICENSE "$Dist\LICENSE.txt" -Force
New-Item -ItemType Directory -Force release | Out-Null
$out = "release\anaochat-windows-x64.zip"
if (Test-Path $out) { Remove-Item $out }
# zip via Python (o Compress-Archive do PowerShell 5 grava caminhos com "\" e quebra em outros extratores)
& $Py -c "import shutil; shutil.make_archive('release/anaochat-windows-x64', 'zip', 'dist', 'anaochat')"
"pronto: $out ($([math]::Round((Get-Item $out).Length / 1MB)) MB)"
