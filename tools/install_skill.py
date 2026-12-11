"""1-Click Installer cho Skill & Plugin 'App - quản lý bán hàng' trên Antigravity."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_SRC = REPO_ROOT / "skill" / "app-quan-ly-ban-hang"
PLUGIN_SRC = REPO_ROOT / "plugin" / "app-quan-ly-ban-hang"
CONFIG_ROOT = Path.home() / ".gemini" / "config"


def install_skill(force: bool = True) -> Path:
    if not SKILL_SRC.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy thư mục Skill nguồn: {SKILL_SRC}")
    dest = CONFIG_ROOT / "skills" / "app-quan-ly-ban-hang"
    if dest.exists():
        if not force:
            raise SystemExit(f"[CẢNH BÁO] Skill đã tồn tại tại: {dest} (dùng --force để ghi đè)")
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SKILL_SRC, dest)
    # Remove any BOM on SKILL.md just in case
    skill_md = dest / "SKILL.md"
    raw = skill_md.read_text(encoding="utf-8-sig")
    skill_md.write_text(raw, encoding="utf-8")
    return dest


def install_plugin(force: bool = True) -> Path:
    if not PLUGIN_SRC.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy thư mục Plugin nguồn: {PLUGIN_SRC}")
    dest = CONFIG_ROOT / "plugins" / "app-quan-ly-ban-hang"
    if dest.exists():
        if not force:
            raise SystemExit(f"[CẢNH BÁO] Plugin đã tồn tại tại: {dest} (dùng --force để ghi đè)")
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PLUGIN_SRC, dest)
    # Prevent duplicate skill collision if standalone global skill is already installed
    global_skill = CONFIG_ROOT / "skills" / "app-quan-ly-ban-hang"
    if global_skill.exists():
        shutil.rmtree(global_skill)
        print(f"[INFO] Đã gỡ bản Skill rời tại {global_skill} để tránh trùng với Plugin.")
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cài đặt Skill hoặc Plugin 'App - quản lý bán hàng' vào Antigravity."
    )
    parser.add_argument(
        "--mode",
        choices=["skill", "plugin"],
        default="skill",
        help="Chọn 'skill' (mặc định, cài Global Skill) hoặc 'plugin' (cài trọn gói Antigravity Plugin kèm Rules)",
    )
    args = parser.parse_args()

    if args.mode == "plugin":
        dest = install_plugin(force=True)
        print(f"[OK] Đã cài đặt Plugin 'App - quản lý bán hàng' tại: {dest}")
    else:
        dest = install_skill(force=True)
        print(f"[OK] Đã cài đặt Global Skill 'App - quản lý bán hàng' tại: {dest}")

    print("[NEXT] Mở Antigravity và gõ: 'Dùng skill App - quản lý bán hàng...' để kích hoạt ngay.")


if __name__ == "__main__":
    main()
