#!/usr/bin/env bash
# save_tree_files.sh
# Reads all files listed in the tree output and concatenates them into /tmp/bitbeagle_files.txt

set -euo pipefail

ROOT="$(pwd)"                       # run from project root
OUT="/tmp/bitbeagle_files.txt"
FILES_LIST="/tmp/bitbeagle_files.list"

# Same exclusions as your tree command
EXCLUDES=(".git" ".venv" "__pycache__" "build" "build-back" "dist" "*.egg-info" "node_modules" ".flet" "*.pyc" "*.apk")

# Build the file list (portable: no dependency on `tree`)
# We use `find` to replicate tree's --dirsfirst traversal, then filter.
find . -type f \
  ! -path "*/.git/*" \
  ! -path "*/.venv/*" \
  ! -path "*/__pycache__/*" \
  ! -path "*/build/*" \
  ! -path "*/build-back/*" \
  ! -path "*/dist/*" \
  ! -path "*.egg-info/*" \
  ! -path "*/node_modules/*" \
  ! -path "*/.flet/*" \
  ! -name "*.pyc" \
  ! -name "*.apk" \
  ! -name "*.png" ! -name "*.jpg" ! -name "*.ico" \
  ! -name "save_tree_files.sh" \
  | sed 's|^\./||' \
  | sort > "$FILES_LIST"

echo "Found $(wc -l < "$FILES_LIST") files" >&2

# Write header
{
  echo "# BitBeagle file dump"
  echo "# Root: $ROOT"
  echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# Files: $(wc -l < "$FILES_LIST")"
  echo
} > "$OUT"

# Append each file with a clear separator and path header
while IFS= read -r f; do
  [ -f "$ROOT/$f" ] || continue
  {
    echo "========================================================================"
    echo "FILE: $f"
    echo "========================================================================"
    cat "$ROOT/$f"
    echo
  } >> "$OUT"
done < "$FILES_LIST"

echo "Saved to: $OUT" >&2
echo "Size: $(du -h "$OUT" | cut -f1)" >&2
