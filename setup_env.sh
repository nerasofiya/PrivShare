#!/usr/bin/env bash
set -e

echo "=== PrivShare P0-1: Local Ubuntu Dev Environment Setup ==="

# 1. Update apt and install system dependencies (Python venv, pip, MySQL server, Node/npm)
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip mysql-server nodejs npm curl

# 2. Create project folder structure (backend-first layout)
mkdir -p privshare/backend/app/{api,core,models,services}
mkdir -p privshare/data/synthetic
mkdir -p privshare/frontend

# 3. Create & activate Python virtual environment
python3 -m venv privshare/backend/.venv
source privshare/backend/.venv/bin/activate

# 4. Upgrade pip & install Python backend + NLP + data packages
pip install --upgrade pip
pip install -r requirements.txt

# 5. Download spaCy English NER model (en_core_web_sm)
python -m spacy download en_core_web_sm

# 6. Initialize React.js frontend skeleton (ready for Phase 4)
if [ ! -f "privshare/frontend/package.json" ]; then
  npm create vite@latest privshare/frontend -- --template react
  cd privshare/frontend && npm install && cd ../..
fi

# 7. Ensure MySQL service is running locally
sudo service mysql start || true

echo "=== Setup Complete! Run 'python verify_env.py' inside privshare/backend/.venv to verify. ==="
