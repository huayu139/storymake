#!/usr/bin/env python3
"""根目录分镜初始化便捷入口：转发至 .opencode/skill/story-workbench/scripts/beats_init.py"""
import subprocess
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / ".opencode/skill/story-workbench/scripts/beats_init.py"

if __name__ == "__main__":
    cmd = [sys.executable, str(TARGET), *sys.argv[1:]]
    sys.exit(subprocess.run(cmd).returncode)
