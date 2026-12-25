#!/usr/bin/env python3
"""
Kiểm tra các file mục từ trong data/luycata. Có lỗi thì thoát mã 1.

    python3 scripts/luycata/check.py [--data THƯ_MỤC] [--strict]

--strict: coi cảnh báo (một câu ví dụ dùng cho nhiều từ, mã từ loại viết khác) là lỗi.
"""
import argparse
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

from build import CURATED_ALIAS, CURATED_POS, ROOT, norm

SENTENCE_END = re.compile(r"[.?!…][\"'”’)]*$")


class Pairs(list):
    """Object JSON giữ nguyên thứ tự và khoá trùng, phân biệt được với mảng."""


class Checker:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.keys = {}
        self.examples = collections.defaultdict(list)
        self.stats = collections.Counter()

    def text(self, where, value, sentence):
        """Lỗi trình bày chung của một chuỗi."""
        if not isinstance(value, str) or not value.strip():
            self.errors.append(f"{where}: thiếu nội dung")
            return False
        if value != value.strip() or re.search(r"\s\s|[\t\n\r]", value):
            self.errors.append(f"{where}: thừa khoảng trắng: {value!r}")
        if value != unicodedata.normalize("NFC", value):
            self.errors.append(f"{where}: chưa ở dạng Unicode NFC: {value!r}")
        if re.search(r"\s[,.;:?!](?!\.)", value):
            self.errors.append(f"{where}: có khoảng trắng trước dấu câu: {value!r}")
        if value.count("(") != value.count(")"):
            self.errors.append(f"{where}: ngoặc không khớp: {value!r}")
        if sentence and not SENTENCE_END.search(value):
            self.errors.append(f"{where}: câu thiếu dấu kết thúc: {value!r}")
        if sentence and value.lstrip("\"'“‘(")[:1].islower():
            self.errors.append(f"{where}: câu chưa viết hoa đầu câu: {value!r}")
        if not sentence and re.search(r"(?<!\.)\.$|[,;:]$", value):
            self.errors.append(f"{where}: nghĩa không kết thúc bằng dấu câu: {value!r}")
        return True

    def senses(self, where, senses):
        if not isinstance(senses, list) or isinstance(senses, Pairs) or not senses:
            self.errors.append(f"{where}: không có danh sách nghĩa")
            return
        seen = set()
        for i, sense in enumerate(senses, 1):
            at = f"{where} nghĩa {i}"
            if not isinstance(sense, list) or len(sense) not in (3, 4):
                self.errors.append(f"{at}: phải là [từ loại, nghĩa, ví dụ, bản dịch?]: {sense!r}")
                continue
            pos, vi, example = sense[:3]
            if not isinstance(pos, str) or pos not in CURATED_POS | CURATED_ALIAS.keys():
                self.errors.append(f"{at}: từ loại lạ {pos!r}")
            elif pos in CURATED_ALIAS:
                self.warnings.append(f"{at}: nên viết '{CURATED_ALIAS[pos]}' thay cho '{pos}'")
                pos = CURATED_ALIAS[pos]
            if self.text(f"{at}, nghĩa tiếng Việt", vi, False):
                if (str(pos), norm(vi)) in seen:
                    self.errors.append(f"{at}: trùng nghĩa {vi!r}")
                seen.add((str(pos), norm(vi)))
            if self.text(f"{at}, ví dụ", example, True):
                self.examples[norm(example)].append(where)
            self.stats["nghĩa"] += 1
            if len(sense) == 4 and self.text(f"{at}, bản dịch ví dụ", sense[3], True):
                self.stats["nghĩa có ví dụ được dịch"] += 1

    def awl(self, where, value):
        if not isinstance(value, dict) or set(value) != {"s", "ex", "note"}:
            self.errors.append(f"{where}: phải là object có đúng s, ex, note")
            return
        self.senses(where, value["s"])
        if not isinstance(value["ex"], list) or not value["ex"]:
            self.errors.append(f"{where}: ex phải là danh sách câu ví dụ")
        else:
            for i, pair in enumerate(value["ex"], 1):
                at = f"{where} ex {i}"
                if not isinstance(pair, list) or len(pair) != 2:
                    self.errors.append(f"{at}: phải là [câu tiếng Anh, bản dịch]: {pair!r}")
                    continue
                if self.text(f"{at}, câu tiếng Anh", pair[0], True):
                    self.examples[norm(pair[0])].append(where)
                self.text(f"{at}, bản dịch", pair[1], True)
        self.text(f"{where} note", value["note"], True)

    def file(self, path, kind):
        rel = f"{kind}/{path.name}"
        try:
            # Giữ object ở dạng cặp để thấy khoá trùng mà json.loads thường nuốt mất.
            pairs = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=Pairs)
        except (ValueError, OSError) as err:
            self.errors.append(f"{rel}: không đọc được: {err}")
            return
        if not isinstance(pairs, Pairs):
            self.errors.append(f"{rel}: gốc phải là object")
            return
        self.stats["file"] += 1
        for word, value in pairs:
            where = f"{rel} '{word}'"
            key = re.sub(r"\s+", " ", word).strip().lower()
            if not key or word != re.sub(r"\s+", " ", word).strip():
                self.errors.append(f"{where}: khoá rỗng hoặc thừa khoảng trắng")
            if key in self.keys:
                self.errors.append(f"{where}: trùng khoá với {self.keys[key]}")
            self.keys.setdefault(key, rel)
            if value is None:
                self.stats["từ cố ý bỏ qua (null)"] += 1
                continue
            self.stats["từ"] += 1
            if isinstance(value, Pairs):
                fields = [name for name, _ in value]
                if len(fields) != len(set(fields)):
                    self.errors.append(f"{where}: trùng trường {fields}")
                value = dict(value)
            if kind == "awl":
                self.awl(where, value)
            else:
                self.senses(where, value)

    def run(self, data_dir):
        for kind in ("core", "awl"):
            for path in sorted((data_dir / kind).glob("*.json")):
                self.file(path, kind)
        if not self.stats["file"]:
            self.errors.append(f"{data_dir}: không có file mục từ nào")
        for text, places in sorted(self.examples.items()):
            if len(places) == 1:
                continue
            line = f"câu ví dụ lặp lại {text!r}: {', '.join(places)}"
            # Lặp trong cùng một từ là lỗi; hai từ dùng chung một câu thì chỉ nhắc.
            (self.errors if len(set(places)) < len(places) else self.warnings).append(line)
        return self


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data/luycata")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    checker = Checker().run(args.data)
    for line in checker.warnings:
        print("CẢNH BÁO " + line)
    for line in checker.errors:
        print("LỖI " + line)
    for name, value in checker.stats.items():
        print(f"{name}: {value:,}")
    print(f"{len(checker.errors)} lỗi, {len(checker.warnings)} cảnh báo")
    sys.exit(1 if checker.errors or (args.strict and checker.warnings) else 0)


if __name__ == "__main__":
    main()
