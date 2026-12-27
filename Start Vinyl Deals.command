#!/bin/bash
# Double-click to start. The first run sets up Python inside this folder.
# Messages are in Brazilian Portuguese, for the person using the app.
NAME="Alex"
UV_VERSION="0.14.0"  # the tested version of the tool that downloads Python
cd "$(dirname "$0")" || exit 1
clear

if ! .venv/bin/python -c "" 2>/dev/null; then
  echo "Oi, $NAME! Preparando o app pela primeira vez."
  echo "Isso pode levar um ou dois minutos. Não feche esta janela."
  echo
  # On a Mac without developer tools, python3 only opens an install prompt, so check first.
  if xcode-select -p >/dev/null 2>&1 && python3 -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>/dev/null; then
    python3 -m venv --clear .venv
  else
    export UV_UNMANAGED_INSTALL="$PWD/.runtime" UV_PYTHON_INSTALL_DIR="$PWD/.runtime/python" UV_CACHE_DIR="$PWD/.runtime/cache"
    echo "$NAME, baixando o Python para dentro desta pasta..."
    curl -LsSf https://astral.sh/uv/$UV_VERSION/install.sh | sh >/dev/null 2>&1
    .runtime/uv venv --quiet --clear --python 3.13 --python-preference only-managed .venv
  fi
  if ! .venv/bin/python -c "" 2>/dev/null; then
    echo
    echo "$NAME, a instalação não funcionou."
    echo "Verifique sua conexão com a internet e abra o app de novo."
    read -r -p "Pressione Enter para fechar."
    exit 1
  fi
  echo "Tudo certo, $NAME! Abrindo o app..."
fi
exec .venv/bin/python -m app.server --open
