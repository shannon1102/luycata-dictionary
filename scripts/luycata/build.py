#!/usr/bin/env python3
"""
Dựng Luycata Dictionary: dictionary_en_vi.db (bản gốc của Skypedia, không sửa)
+ mục từ biên soạn mới trong data/luycata → dist/luycata_en_vi.db và dist/json/.

    python3 scripts/luycata/build.py

Chỉ dùng thư viện chuẩn. Cùng đầu vào thì JSON giống từng byte; SQLite giống
từng byte khi cùng phiên bản thư viện SQLite.

Quy tắc làm sạch và gộp giống scripts/dictionary/build_dictionary.py của website
Luycata: đổi quy tắc ở một bên thì sửa cả bên kia.

Dữ liệu: CC BY-SA 4.0, xem ATTRIBUTION.md.
"""
import argparse
import collections
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Tăng khi đổi cấu trúc chunk. Đổi nội dung thì contentHash tự đổi, không cần sửa số này.
VERSION = 2
MAX_SENSES = 16
# Câu ví dụ lặp lại từ ngần này lần (sau khi thay từ tra bằng "_") là câu sinh theo khuôn.
TEMPLATE_MIN = 10

# Mã của nguồn → mã dùng trong app (nhãn ở src/lib/sage-words/part-of-speech.ts).
# Lưu ý: nguồn dùng P = đại từ, E = giới từ.
SOURCE_POS = {
    "N": "N", "noun": "N", "n": "N", "name": "N",
    "V": "V", "verb": "V",
    "A": "A", "adj": "A",
    "D": "D", "adv": "D",
    "E": "P", "P": "PRON", "pron": "PRON", "C": "C", "O": "INT", "M": "NUM",
    "Z": "AFFIX", "prefix": "AFFIX",
    "S": "PHR", "phrase": "PHR", "idiom": "IDIOM",
    "abbrev": "ABBR", "X": None,
}
CURATED_POS = {
    "N", "V", "A", "D", "P", "C", "PRON", "DET", "NUM", "INT", "AUX",
    "PHR", "IDIOM", "ABBR", "AFFIX",
}
CURATED_ALIAS = {
    "ADJ": "A", "ADV": "D", "PREP": "P", "CONJ": "C", "NOUN": "N", "VERB": "V",
    "INTERJ": "INT", "ART": "DET", "MODAL": "AUX",
}
# Cụm từ và thành ngữ xếp sau các nghĩa của chính từ đó.
LATE_POS = {"PHR", "IDIOM"}

VERB_FORM_RE = re.compile(
    r"^\W*(?:dạng |động từ |thì )*(?:quá khứ|phân từ|hiện tại phân từ|chia ở ngôi|ngôi thứ)[^.;]*? của ",
    re.I,
)


def bucket(key):
    return key[0] if "a" <= key[0] <= "z" else "0"


def norm(text):
    """Chuẩn hoá để so trùng: bỏ hoa/thường, dấu câu đầu cuối, khoảng trắng thừa."""
    text = unicodedata.normalize("NFC", text).lower()
    return re.sub(r"\s+", " ", text).strip(" .,;:!…")


def clean(text):
    text = unicodedata.normalize("NFC", text or "")
    return re.sub(r"\s+", " ", text).strip().lstrip(",; ").strip()


def templates_of(word, example):
    """Các khuôn của một câu: thay mọi chỗ, và thay riêng từng chỗ có từ tra."""
    sent = re.sub(r"\s+", " ", example.lower()).strip()
    pat = re.compile(r"(?<!\w)" + re.escape(word.lower()) + r"(?!\w)")
    hits = list(pat.finditer(sent))
    forms = {pat.sub("_", sent)}
    if len(hits) > 1:
        forms |= {sent[: m.start()] + "_" + sent[m.end():] for m in hits}
    return {re.sub(r"\ban _", "a _", f) for f in forms}


def bad_infinitive(word, vi, example):
    """'He learned to went the tool.': dạng đã chia lại đứng sau to / trợ động từ."""
    m = VERB_FORM_RE.match(vi)
    if not m:
        return False
    base = re.match(r"[\"'“(]*([A-Za-z'-]+)", vi[m.end():])
    if base and base.group(1).lower() == word.lower():
        return False  # cut – cut – cut
    aux = r"(?:to|will|can|could|must|should|would|may|might|please|did|didn['’]t|don['’]t)"
    return re.search(r"\b" + aux + r" " + re.escape(word) + r"(?!\w)", example, re.I) is not None


def load_curated(data_dir, problems):
    """{từ: {"s": [[pos, vi, ex?, exVi?]], "ex": [[en, vi]], "note": str}}, số file."""
    curated = {}
    files = 0
    paths = [p for name in ("core", "awl") for p in sorted((data_dir / name).glob("*.json"))]
    for path in paths:
        rel = f"{path.parent.name}/{path.name}"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("gốc phải là object")
        except (ValueError, OSError) as err:
            problems.append(f"{rel}: bỏ qua cả file, {err}")
            continue
        files += 1
        for word, value in data.items():
            key = re.sub(r"\s+", " ", word).strip().lower()
            if value is None:
                continue  # từ cố ý không biên soạn (tên riêng, viết tắt)
            extra = value if isinstance(value, dict) else {}
            senses = extra.get("s") if isinstance(value, dict) else value
            if not key or not isinstance(senses, list):
                problems.append(f"{rel}: '{word}' không có danh sách nghĩa")
                continue
            item = curated.setdefault(key, {"s": [], "ex": [], "note": ""})
            out = item["s"]
            for sense in senses:
                if (
                    not isinstance(sense, list)
                    or len(sense) < 2
                    or not all(isinstance(x, str) for x in sense[:2])
                    or not clean(sense[1])
                ):
                    problems.append(f"{rel}: '{word}' có nghĩa sai dạng: {sense!r}")
                    continue
                pos = sense[0].strip().upper()
                pos = CURATED_ALIAS.get(pos, pos)
                if pos not in CURATED_POS:
                    problems.append(f"{rel}: '{word}' dùng từ loại lạ '{sense[0]}'")
                    continue
                vi = clean(sense[1])
                if any(o[0] == pos and norm(o[1]) == norm(vi) for o in out):
                    continue
                ex = clean(sense[2]) if len(sense) > 2 and isinstance(sense[2], str) else ""
                ex_vi = clean(sense[3]) if len(sense) > 3 and isinstance(sense[3], str) else ""
                row = [pos, vi]
                if ex:
                    row.append(ex)
                    if ex_vi:
                        row.append(ex_vi)
                out.append(row)
            for pair in extra.get("ex") or []:
                if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
                    item["ex"].append([clean(pair[0]), clean(pair[1])])
                else:
                    problems.append(f"{rel}: '{word}' có câu ví dụ sai dạng: {pair!r}")
            if isinstance(extra.get("note"), str) and clean(extra["note"]):
                item["note"] = clean(extra["note"])
    return {k: v for k, v in curated.items() if v["s"]}, files


def load_common_words(folder):
    """2 = nhóm từ GSL, 1 = nhóm từ AWL. Dùng xếp hạng gợi ý."""
    common = {}
    for name, level in (("awl", 1), ("gsl", 2)):
        path = folder / f"{name}_families.json"
        if not path.exists():
            continue
        for fam in json.loads(path.read_text(encoding="utf-8"))["families"]:
            common[fam["headword"].lower()] = level
            for member in fam.get("members", []):
                term = member["term"].lower()
                common[term] = max(common.get(term, 0), 1)
    return common


def load_source(db_path):
    db = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    ipa = {}
    for key, value in db.execute(
        """SELECT lower(trim(w.word)), p.ipa FROM pronunciations p JOIN words w ON w.id = p.word_id
           ORDER BY CASE COALESCE(p.region,'') WHEN 'US' THEN 0 WHEN 'UK' THEN 1 ELSE 2 END, p.ipa"""
    ):
        ipa.setdefault(key, value)

    words = {}
    for word, pos, vi, ex in db.execute(
        """SELECT w.word, d.pos, d.definition, wd.example
           FROM words w
           JOIN word_definitions wd ON w.id = wd.word_id
           JOIN definitions d ON wd.definition_id = d.id
           ORDER BY lower(w.word), w.word DESC, wd.id"""
    ):
        word = re.sub(r"\s+", " ", word).strip()
        vi = clean(vi)
        if not word or not norm(vi):
            continue
        key = word.lower()
        entry = words.setdefault(key, {"w": word, "s": []})
        if pos == "name" and key not in ("may", "march"):
            entry["w"] = word  # July, Monday
        code = SOURCE_POS.get(pos, pos)
        if key in ("the", "a", "an") and pos == "X":
            code = "DET"
        entry["s"].append((word, code, vi, clean(ex)))
    db.close()
    return words, ipa


def round_robin(core, rest):
    """Xen kẽ từ loại để không từ loại nào bị cắt hết khi chạm giới hạn."""
    order = []
    for sense in core + rest:
        if sense[0] not in order:
            order.append(sense[0])
    queues = {pos: collections.deque() for pos in order}
    for sense in rest:
        queues[sense[0]].append(sense)
    result = []
    for group in (
        [p for p in order if p not in LATE_POS],
        [p for p in order if p in LATE_POS],
    ):
        while any(queues[p] for p in group):
            result += [queues[p].popleft() for p in group if queues[p]]
    return result


def merge(source, ipa, curated, common, stats):
    """Trả về [(key, entry)] theo thứ tự key; nghĩa Luycata đứng trước, chưa cắt giới hạn."""
    counts = collections.Counter()
    for entry in source.values():
        for word, _, _, ex in entry["s"]:
            if ex:
                counts.update(templates_of(word, ex))
    templates = {t for t, n in counts.items() if n >= TEMPLATE_MIN}
    stats["templatesDetected"] = len(templates)

    result = []
    for key in sorted(source.keys() | curated.keys()):
        src = source.get(key)
        item = curated.get(key, {"s": [], "ex": [], "note": ""})
        core = item["s"]
        if core:
            stats["luycataWords"] += 1
            stats["luycataWordsAbsentFromUpstream"] += src is None
        seen = {(s[0], norm(s[1])) for s in core}
        seen_text = {norm(s[1]) for s in core}
        rest = []
        for word, pos, vi, ex in src["s"] if src else []:
            stats["upstreamSensesRead"] += 1
            text = norm(vi)
            if (pos, text) in seen or (pos is None and text in seen_text):
                stats["duplicateSensesDropped"] += 1
                continue
            seen.add((pos, text))
            seen_text.add(text)
            if ex and templates_of(word, ex) & templates:
                stats["templateExamplesRemoved"] += 1
                ex = ""
            elif ex and bad_infinitive(word, vi, ex):
                stats["badInfinitiveExamplesRemoved"] += 1
                ex = ""
            rest.append([pos, vi, ex] if ex else [pos, vi])
        result.append((key, {
            "w": src["w"] if src else key,
            "ipa": ipa.get(key),
            "c": max(common.get(key, 0), 1 if core else 0),
            "core": core,
            "rest": round_robin(core, rest),
            "ex": item["ex"],
            "note": item["note"],
        }))
    return result


def write_json(entries, out_dir, stats):
    """Đúng định dạng website Luycata đọc; mỗi từ tối đa MAX_SENSES nghĩa."""
    chunks = {}
    for key, e in entries:
        senses = (e["core"] + e["rest"])[: max(MAX_SENSES, len(e["core"]))]
        stats["jsonSenses"] += len(senses)
        stats["jsonSensesCutByCap"] += len(e["core"]) + len(e["rest"]) - len(senses)
        out = {"w": e["w"]}
        if e["ipa"] is not None:
            out["ipa"] = e["ipa"]
        if e["c"]:
            out["c"] = e["c"]
        out["s"] = senses
        chunks.setdefault(bucket(key), {})[key] = out

    chunk_dir = out_dir / "chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    for old in chunk_dir.glob("*.json"):
        old.unlink()
    digest = hashlib.sha256()
    listing = {}
    for b in sorted(chunks):
        payload = json.dumps(
            {"v": VERSION, "e": chunks[b]}, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        digest.update(b.encode() + payload)
        (chunk_dir / f"{b}.json").write_bytes(payload)
        listing[b] = {"file": f"{b}.json", "words": len(chunks[b]), "bytes": len(payload)}
    manifest = {
        "version": VERSION,
        "assetVersion": f"{VERSION}-{digest.hexdigest()[:8]}",
        "source": "Luycata Dictionary, based on skypediacode/english-vietnamese-dictionary",
        "license": "CC-BY-SA-4.0",
        "wordCount": sum(c["words"] for c in listing.values()),
        "chunks": listing,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    stats["jsonBytes"] = sum(c["bytes"] for c in listing.values())
    return manifest["assetVersion"]


SCHEMA = """
-- Mỗi mục từ một dòng. key: chữ thường, dùng để tra. word: dạng hiển thị (Monday).
CREATE TABLE entries (
  id INTEGER PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  word TEXT NOT NULL,
  ipa TEXT,
  commonness INTEGER NOT NULL,   -- 2 = từ đầu nhóm GSL, 1 = thuộc nhóm GSL/AWL hoặc Luycata đã biên soạn, 0 = còn lại
  note TEXT                      -- lưu ý cách dùng, tiếng Việt (Luycata)
);
-- Các nghĩa theo position (từ 1). source: 'luycata' (viết mới) hoặc 'upstream' (Skypedia).
CREATE TABLE senses (
  entry_id INTEGER NOT NULL REFERENCES entries(id),
  position INTEGER NOT NULL,
  pos TEXT,                      -- mã từ loại, NULL khi nguồn không rõ
  definition_vi TEXT NOT NULL,
  example TEXT,
  example_vi TEXT,
  source TEXT NOT NULL CHECK (source IN ('luycata', 'upstream')),
  PRIMARY KEY (entry_id, position)
) WITHOUT ROWID;
-- Câu ví dụ thêm, có bản dịch, không gắn với một nghĩa cụ thể (Luycata).
CREATE TABLE extra_examples (
  entry_id INTEGER NOT NULL REFERENCES entries(id),
  position INTEGER NOT NULL,
  example TEXT NOT NULL,
  example_vi TEXT NOT NULL,
  PRIMARY KEY (entry_id, position)
) WITHOUT ROWID;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
"""

META = {
    "name": "Luycata Dictionary",
    "developer": "VanSE (Luycata), https://luycata.lovevibee.cloud",
    "based_on": "Skypedia, https://github.com/skypediacode/english-vietnamese-dictionary; "
    "MinhQND Dictionary, https://github.com/minhqnd/dictionary; Wiktionary and others",
    "changes": "New senses, examples and notes added first; duplicate senses and template "
    "examples removed; part-of-speech codes normalised. See ATTRIBUTION.md.",
    "license": "CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/",
}


def write_sqlite(entries, path, asset_version, stats):
    """Bản đầy đủ: không cắt số nghĩa, có nguồn từng nghĩa, ghi chú và ví dụ thêm."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("PRAGMA page_size=4096; PRAGMA journal_mode=DELETE;" + SCHEMA)
    for entry_id, (key, e) in enumerate(entries, 1):
        db.execute(
            "INSERT INTO entries VALUES (?,?,?,?,?,?)",
            (entry_id, key, e["w"], e["ipa"], e["c"], e["note"] or None),
        )
        tagged = [(s, "luycata") for s in e["core"]] + [(s, "upstream") for s in e["rest"]]
        for i, (s, origin) in enumerate(tagged, 1):
            db.execute(
                "INSERT INTO senses VALUES (?,?,?,?,?,?,?)",
                (entry_id, i, *(s + [None, None])[:4], origin),
            )
            stats[f"{origin}Senses"] += 1
            stats[f"{origin}SensesWithExample"] += len(s) > 2
            stats["sensesWithTranslatedExample"] += len(s) > 3
        for i, pair in enumerate(e["ex"], 1):
            db.execute("INSERT INTO extra_examples VALUES (?,?,?,?)", (entry_id, i, *pair))
        stats["extraExamples"] += len(e["ex"])
        stats["notes"] += bool(e["note"])
        stats["wordsWithIpa"] += e["ipa"] is not None
    db.executemany(
        "INSERT INTO meta VALUES (?,?)", sorted({**META, "data_version": asset_version}.items())
    )
    db.commit()
    db.execute("VACUUM")
    db.close()


def build(base, data_dir, wordlists, out_dir, problems):
    """Dựng cả hai bản, trả về số liệu (không có thời gian để kết quả lặp lại được)."""
    stats = collections.Counter()
    curated, stats["luycataFiles"] = load_curated(data_dir, problems)
    common = load_common_words(wordlists)
    source, ipa = load_source(base)
    entries = merge(source, ipa, curated, common, stats)
    asset_version = write_json(entries, out_dir / "json", stats)
    write_sqlite(entries, out_dir / "luycata_en_vi.db", asset_version, stats)
    stats["words"] = len(entries)
    stats["senses"] = stats["luycataSenses"] + stats["upstreamSenses"]
    return {
        "dataVersion": asset_version,
        "upstreamSha256": hashlib.sha256(base.read_bytes()).hexdigest(),
        "wordlistsUsed": bool(common),
        **dict(sorted(stats.items())),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--base", type=Path, default=ROOT / "dictionary_en_vi.db")
    ap.add_argument("--data", type=Path, default=ROOT / "data/luycata")
    ap.add_argument("--wordlists", type=Path, default=ROOT / "data/luycata/wordlists")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--stats", type=Path, default=ROOT / "stats-luycata.json")
    args = ap.parse_args()
    if not args.base.exists():
        sys.exit(f"Không thấy SQLite gốc: {args.base}")

    problems = []
    stats = build(args.base, args.data, args.wordlists, args.out, problems)
    if problems:
        print(f"{len(problems)} lỗi dữ liệu, chạy scripts/luycata/check.py:", file=sys.stderr)
        for line in problems[:40]:
            print("  " + line, file=sys.stderr)
        sys.exit(1)
    if not stats["wordlistsUsed"]:
        print(
            f"Lưu ý: không có danh sách GSL/AWL ở {args.wordlists}; "
            "độ phổ biến chỉ còn mức 0 và 1.",
            file=sys.stderr,
        )
    args.stats.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    for name, value in stats.items():
        print(f"{name:34} {value:,}" if type(value) is int else f"{name:34} {value}")


if __name__ == "__main__":
    main()
