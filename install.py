#!/usr/bin/env python3
"""Install the bundled skill locally without network or overwriting existing skills."""
import argparse
import os
from pathlib import Path
import shutil
import sys

def install(skills_dir=None):
    source=Path(__file__).resolve().parent/'sales-champion-007'
    if not (source/'SKILL.md').is_file():
        raise ValueError('请先完整解压安装包，保持 install.py 与 sales-champion-007 文件夹同级。')
    target_root=Path(skills_dir).expanduser() if skills_dir else Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'skills'
    target=target_root/'sales-champion-007'
    if target.exists():
        raise FileExistsError('已有同名 skill，未覆盖：'+str(target)+'。更新前请先备份并将旧文件夹移出 skills 目录。')
    target_root.mkdir(parents=True,exist_ok=True)
    # Reserve destination; no dirs_exist_ok, so an existing skill is never overwritten.
    shutil.copytree(source,target,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store'))
    print('已安装：'+str(target.resolve()))
    print('下一轮对话可用；若列表尚未刷新，请重启 Codex。输入：使用 $sales-champion-007 帮我分析客户。')
    print('客户台账将在首次使用并确认业务员与团队后单独初始化；分发包没有客户数据。')
    return target

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--skills-dir',help='可选：自定义 skills 目录')
    a=p.parse_args()
    try:
        install(a.skills_dir)
    except (OSError,ValueError) as exc:
        print('安装未完成：'+str(exc),file=sys.stderr)
        sys.exit(1)
