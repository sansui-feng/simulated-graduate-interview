#!/bin/zsh
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ $# -eq 0 ]]; then
    set -- --interactive
fi
python3 -B -X utf8 start.py "$@" || { echo "启动失败，检查 Python 3.10+ 和提示信息"; read -r; }
