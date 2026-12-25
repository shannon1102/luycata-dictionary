#!/usr/bin/env bash
# Chép mục từ biên soạn mới từ repo website Luycata (chỉ đọc ở phía nguồn).
#   scripts/luycata/sync_from.sh /đường/dẫn/ensage
# File cùng tên ở đây bị ghi đè; file chỉ có ở đây được giữ và liệt kê ra.
set -euo pipefail

src="${1:?Cách dùng: $0 <đường dẫn repo ensage>}"
root="$(cd "$(dirname "$0")/../.." && pwd)"
dest="$root/data/luycata"
shopt -s nullglob

copy() { # <thư mục nguồn> <thư mục đích>
  local files=("$1"/*.json) f
  if [ ${#files[@]} -eq 0 ]; then
    echo "Không có file JSON nào trong $1" >&2
    exit 1
  fi
  for f in "${files[@]}"; do # nguồn có thể đang được ghi dở
    python3 -m json.tool "$f" /dev/null || { echo "JSON hỏng, chưa chép nhóm này: $f" >&2; exit 1; }
  done
  mkdir -p "$2"
  cp "${files[@]}" "$2/"
  for f in "$2"/*.json; do
    [ -e "$1/$(basename "$f")" ] || echo "Chỉ có ở đây: $f"
  done
  echo "Đã chép ${#files[@]} file vào $2"
}

copy "$src/data/dictionary/core" "$dest/core"
copy "$src/data/awl-examples" "$dest/awl"

# Danh sách GSL/AWL chỉ để tính độ phổ biến, thuộc tác giả khác nên không commit (.gitignore).
lists="$src/public/sage-words/wordlists"
mkdir -p "$dest/wordlists"
for name in gsl awl; do
  if [ -f "$lists/${name}_families.json" ]; then
    cp "$lists/${name}_families.json" "$dest/wordlists/"
  else
    echo "Thiếu $lists/${name}_families.json, độ phổ biến sẽ kém chính xác" >&2
  fi
done
