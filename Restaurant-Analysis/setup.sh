#!/usr/bin/env bash
# Setup for Linux and macOS. Run it from a terminal with:  bash setup.sh
# It does the same as setup.bat does on Windows.

cd "$(dirname "$0")" || exit 1

echo "============================================"
echo "  Restaurant Analysis - setup"
echo "============================================"
echo

# ---- 1. Find Python ----
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "Python was not found. Install it first, then run setup.sh again:"
    echo "  macOS:          brew install python      (or download it from https://www.python.org/downloads/)"
    echo "  Ubuntu/Debian:  sudo apt install python3 python3-venv python3-pip"
    exit 1
fi

echo "Using Python:"
"$PY" --version
echo

# ---- 2. Create the virtual environment ----
if [ ! -x "venv/bin/python" ]; then
    echo "Creating virtual environment in \"venv\"..."
    if ! "$PY" -m venv venv; then
        echo
        echo "The virtual environment could not be created."
        echo "On Ubuntu/Debian run:  sudo apt install python3-venv   and then run setup.sh again."
        exit 1
    fi
fi
VPY="venv/bin/python"

"$VPY" -m pip install --upgrade pip

# ---- 3. If there is an NVIDIA GPU, install the GPU build of PyTorch ----
# A Mac has no NVIDIA GPU, so this part is skipped there.
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    if ! "$VPY" -c "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)" >/dev/null 2>&1; then
        echo
        echo "NVIDIA GPU found. Installing the GPU build of PyTorch (about 2.6 GB, this takes a while)..."
        "$VPY" -m pip install --no-cache-dir --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu126 \
            || echo "GPU build could not be installed. Continuing with the CPU build."
    fi
fi

# ---- 4. Install everything else ----
echo
echo "Installing dependencies from requirements.txt..."
if ! "$VPY" -m pip install -r requirements.txt; then
    echo
    echo "Setup failed. Read the error above, fix it, and run setup.sh again."
    exit 1
fi

echo
if ! "$VPY" -c "import torch, ultralytics, cv2; print('ultralytics', ultralytics.__version__, '| torch', torch.__version__, '| opencv', cv2.__version__); print('GPU available:', torch.cuda.is_available())"; then
    echo
    echo "Setup failed. Read the error above, fix it, and run setup.sh again."
    exit 1
fi

echo
echo "============================================"
echo "  Setup complete."
echo "  Run a part with:  venv/bin/python phase_1/01_yolo_basics.py"
echo "============================================"
