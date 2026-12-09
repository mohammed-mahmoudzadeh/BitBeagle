#!/usr/bin/env bash
# save_tree_files.sh
# Dumps all project text files into multiple chunked output files under /tmp,
# so that each chunk stays small enough for DeepSeek to read fully.
#
# Usage: run from project root.  ./save_tree_files.sh
#
# Output:
#   /tmp/bitbeagle_files/part_001.txt
#   /tmp/bitbeagle_files/part_002.txt
#   ...
#   /tmp/bitbeagle_files/MANIFEST.txt   (index of what's in each part)

set -euo pipefail

ROOT="$(pwd)"
OUTDIR="/tmp/bitbeagle_files"
FILES_LIST="/tmp/bitbeagle_files.list"

# Max bytes per output chunk.  DeepSeek can only read ~36% of a 335 KB file
# (~120 KB) in a single pass, so we target ~100 KB per part with margin.
MAX_BYTES=$((100 * 1024))   # 100 KB per part

# Reset output directory
rm -rf "$OUTDIR"
mkdir -p "$OUTDIR"

# Build the file list.  Prune excluded directories early so find does not
# waste time walking .git / node_modules / venv trees.
find . \
  \( -name .git -o -name .venv -o -name __pycache__ \
     -o -name build -o -name build-back -o -name dist \
     -o -name '*.egg-info' -o -name node_modules -o -name .flet \) -prune -o \
  -type f \
  ! -name '*.pyc'  ! -name '*.apk' \
  ! -name '*.png'  ! -name '*.jpg'  ! -name '*.jpeg' \
  ! -name '*.ico'  ! -name '*.gif'  ! -name '*.webp' \
  ! -name '*.woff' ! -name '*.woff2' ! -name '*.ttf' \
  ! -name '*.pdf' \
  ! -name 'save_tree_files.sh' \
  -print | sed 's|^\./||' | sort > "$FILES_LIST"

TOTAL_FILES=$(wc -l < "$FILES_LIST")
echo "Found $TOTAL_FILES files" >&2

# Write a small global header into the manifest
MANIFEST="$OUTDIR/MANIFEST.txt"
{
  echo "# BitBeagle file dump - manifest"
  echo "# Root: $ROOT"
  echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# Total files: $TOTAL_FILES"
  echo "# Max bytes per part: $MAX_BYTES"
  echo
} > "$MANIFEST"

# Iterate files and pack them into chunks, starting a new part whenever the
# next file would push the current part over MAX_BYTES.
part_num=0
part_size=0
current_file=""

open_new_part() {
  part_num=$((part_num + 1))
  current_file=$(printf "%s/part_%03d.txt" "$OUTDIR" "$part_num")
  part_size=0
  {
    echo "# BitBeagle file dump - part $(printf "%03d" "$part_num")"
    echo "# Root: $ROOT"
    echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo
  } > "$current_file"
  part_size=$(wc -c < "$current_file")
  echo "PART $(printf "%03d" "$part_num"): $current_file" >> "$MANIFEST"
}

open_new_part

while IFS= read -r f; do
  [ -f "$ROOT/$f" ] || continue

  file_size=$(wc -c < "$ROOT/$f")

  # If this single file is bigger than a whole part, still try to include it
  # in a dedicated part so nothing is silently dropped.
  # (A very large file will be split across parts by byte offset below.)
  if [ "$file_size" -gt "$MAX_BYTES" ]; then
    # Flush current part info first
    echo "  - $f  (oversized, split)" >> "$MANIFEST"

    # Split this one file across parts using dd-like byte windows.
    offset=0
    while [ "$offset" -lt "$file_size" ]; do
      remaining=$((file_size - offset))
      if [ "$remaining" -gt "$MAX_BYTES" ]; then
        take=$MAX_BYTES
      else
        take=$remaining
      fi

      # Ensure the current part has enough room; start a fresh part if needed.
      if [ "$part_size" -ge "$MAX_BYTES" ] || [ $((part_size + 200)) -ge "$MAX_BYTES" ]; then
        open_new_part
      fi

      {
        echo "========================================================================"
        echo "FILE: $f  (bytes $offset..$((offset + take - 1)) of $file_size)"
        echo "========================================================================"
        dd if="$ROOT/$f" bs=1 skip="$offset" count="$take" 2>/dev/null
        echo
      } >> "$current_file"

      part_size=$(wc -c < "$current_file")
      offset=$((offset + take))
    done
    continue
  fi

  # Normal file: check if it fits in the current part; if not, start a new one.
  if [ $((part_size + file_size + 200)) -gt "$MAX_BYTES" ]; then
    open_new_part
  fi

  {
    echo "========================================================================"
    echo "FILE: $f"
    echo "========================================================================"
    cat "$ROOT/$f"
    echo
  } >> "$current_file"

  part_size=$(wc -c < "$current_file")
  echo "  - $f" >> "$MANIFEST"
done < "$FILES_LIST"

echo "Wrote $part_num part(s) to: $OUTDIR" >&2
echo "Manifest: $MANIFEST" >&2
ls -lh "$OUTDIR" | sed 's/^/  /' >&2