"""產生期末繳交用的 ZIP：DB_Final_Group<組號>.zip（只用 Python 內建模組）。

用法（在專案根目錄執行）：
    python3 scripts/make_submission.py 07

會做的事：
- 打包「目前資料夾裡的檔案」，不需要先 git commit
- 排除會被扣分或不該繳交的東西：.venv、__pycache__、.env、node_modules、
  資料庫備份檔、.git、TA_requirements 等
- 保留 data/ 資料夾，但裡面不放任何檔案（規格要求）
- ZIP 內最上層是 DB_Final_Group<組號>/ 資料夾
- 最後印出 ZIP 內容，並檢查規格要求的檔案都在
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 任何一層路徑名稱符合就整個排除
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    "node_modules",
    ".idea",
    ".vscode",
    ".gstack",
    ".claude",
    "TA_requirements",  # 助教發的規格文件，不是程式碼
}
EXCLUDED_FILES = {".env", ".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip", ".sql.gz", ".dump", ".backup", ".bak"}

# 規格第七節：根目錄必須有的東西
REQUIRED = ["README.md", "schema/schema.sql", "docker-compose.yml"]


def should_skip(relative: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    if relative.name in EXCLUDED_FILES:
        return True
    if any(relative.name.endswith(suffix) for suffix in EXCLUDED_SUFFIXES):
        return True
    # data/ 底下的檔案一律不放（助教會自己放 CSV）
    return relative.parts[0] == "data"


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        print("用法：python3 scripts/make_submission.py <組號>，例如 07")
        sys.exit(1)

    group = sys.argv[1].zfill(2)
    top = f"DB_Final_Group{group}"
    output = ROOT / f"{top}.zip"

    files = sorted(
        path
        for path in ROOT.rglob("*")
        if path.is_file() and not should_skip(path.relative_to(ROOT))
    )

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(path, f"{top}/{path.relative_to(ROOT).as_posix()}")
        # 空資料夾要明確寫一個目錄項目，否則解壓縮後 data/ 會不見
        zf.writestr(f"{top}/data/", "")

    names = zipfile.ZipFile(output).namelist()
    for name in names:
        print(name)

    missing = [item for item in REQUIRED if f"{top}/{item}" not in names]
    data_files = [
        n for n in names if n.startswith(f"{top}/data/") and n != f"{top}/data/"
    ]
    size_mb = output.stat().st_size / 1024 / 1024
    print(f"\n已產生 {output.name}（{len(names)} 個項目，{size_mb:.2f} MB）")
    if missing or data_files:
        print("錯誤：缺少", missing, "或 data/ 不是空的", data_files)
        sys.exit(1)
    print("檢查通過：必要檔案都在，data/ 是空的。")


if __name__ == "__main__":
    main()
