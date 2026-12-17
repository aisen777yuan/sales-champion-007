#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if command -v python3 >/dev/null 2>&1; then
  python3 install.py
else
  echo '需要 Python 3.9+。也可以让 Codex 按安装使用说明直接复制 skill 文件夹。'
fi
read '?按回车关闭窗口…'
