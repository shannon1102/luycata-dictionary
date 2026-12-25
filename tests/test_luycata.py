"""python3 -m unittest discover -s tests -v"""
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/luycata"))
import build  # noqa: E402

BASE = ROOT / "dictionary_en_vi.db"
DATA = ROOT / "data/luycata"


def digests(folder):
    return {
        str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*")) if p.is_file()
    }


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.out = Path(cls.tmp.name) / "a"
        cls.problems = []
        cls.stats = build.build(BASE, DATA, DATA / "wordlists", cls.out, cls.problems)
        cls.db = sqlite3.connect(cls.out / "luycata_en_vi.db")
        cls.addClassCleanup(cls.db.close)
        cls.json = {}
        for path in (cls.out / "json/chunks").glob("*.json"):
            cls.json.update(json.loads(path.read_text(encoding="utf-8"))["e"])

    def senses(self, word):
        return self.db.execute(
            """SELECT s.pos, s.definition_vi, s.source FROM senses s
               JOIN entries e ON e.id = s.entry_id WHERE e.key = ? ORDER BY s.position""",
            (word,),
        ).fetchall()

    def test_no_problems(self):
        self.assertEqual(self.problems, [])

    def test_common_words_have_main_senses(self):
        expected = {
            "run": ({"V", "N"}, ["chạy"]),
            "bank": ({"N"}, ["ngân hàng", "bờ"]),
            "light": ({"N", "V", "A"}, ["nhẹ", "ánh sáng"]),
            "his": ({"DET", "PRON"}, ["của anh ấy"]),
        }
        for word, (pos, meanings) in expected.items():
            with self.subTest(word=word):
                rows = self.senses(word)
                self.assertLessEqual(pos, {r[0] for r in rows})
                text = " | ".join(r[1] for r in rows).lower()
                for meaning in meanings:
                    self.assertIn(meaning, text)
                self.assertEqual(rows[0][2], "luycata")

    def test_source_tags_and_order(self):
        self.assertEqual({r[2] for r in self.senses("run")}, {"luycata", "upstream"})
        written = set(build.load_curated(DATA, [])[0])
        tagged = {r[0] for r in self.db.execute(
            "SELECT e.key FROM entries e JOIN senses s ON s.entry_id = e.id WHERE s.source = 'luycata'"
        )}
        self.assertEqual(tagged, written)
        wrong = self.db.execute(
            """SELECT count(*) FROM senses a JOIN senses b
               ON a.entry_id = b.entry_id AND b.position = a.position + 1
               WHERE a.source = 'upstream' AND b.source = 'luycata'"""
        ).fetchone()[0]
        self.assertEqual(wrong, 0)

    def test_note_and_extra_examples(self):
        entry_id, note = self.db.execute(
            "SELECT id, note FROM entries WHERE key = 'analyse'"
        ).fetchone()
        self.assertTrue(note)
        rows = self.db.execute(
            "SELECT example, example_vi FROM extra_examples WHERE entry_id = ?", (entry_id,)
        ).fetchall()
        self.assertTrue(rows and all(en and vi for en, vi in rows))

    def test_json_matches_sqlite(self):
        self.assertEqual(len(self.json), self.stats["words"])
        for word in ("run", "analyse", "monday", "give up"):
            entry = self.json[word]
            self.assertLessEqual(set(entry), {"w", "ipa", "c", "s"})
            got = [(s[0], s[1]) for s in entry["s"]]
            self.assertTrue(got)
            self.assertEqual(got, [r[:2] for r in self.senses(word)][: len(got)])
        manifest = json.loads((self.out / "json/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["wordCount"], len(self.json))

    def test_deterministic_and_base_untouched(self):
        before = hashlib.sha256(BASE.read_bytes()).hexdigest()
        other = Path(self.tmp.name) / "b"
        stats = build.build(BASE, DATA, DATA / "wordlists", other, [])
        self.assertEqual(stats, self.stats)
        self.assertEqual(digests(other), digests(self.out))
        self.assertEqual(hashlib.sha256(BASE.read_bytes()).hexdigest(), before)


class CheckTest(unittest.TestCase):
    def check(self, core, awl="{}"):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (("core", core), ("awl", awl)):
                (Path(tmp) / name).mkdir()
                (Path(tmp) / name / "a.json").write_text(text, encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-X", "utf8", ROOT / "scripts/luycata/check.py", "--data", tmp],
                capture_output=True, encoding="utf-8",
            )
            return run.returncode, run.stdout + run.stderr

    def test_valid(self):
        code, out = self.check(
            '{"cat":[["N","con mèo","The cat is asleep.","Con mèo đang ngủ."]],"Bob":null}',
            '{"vary":{"s":[["V","thay đổi","Prices vary."]],"ex":[["Ages vary.","Tuổi khác nhau."]],"note":"Đi với in."}}',
        )
        self.assertEqual(code, 0, out)

    def test_errors(self):
        bad = {
            "từ loại lạ": '{"cat":[["Q","con mèo","The cat is asleep."]]}',
            "dấu kết thúc": '{"cat":[["N","con mèo","The cat is asleep"]]}',
            "trùng khoá": '{"cat":[["N","con mèo","A cat."]],"cat":[["N","mèo","My cat."]]}',
            "câu ví dụ lặp lại": '{"cat":[["N","con mèo","A cat."],["N","mèo","A cat."]]}',
            "phải là [từ loại": '{"cat":[["N","con mèo"]]}',
            "không đọc được": '{"cat":',
        }
        for message, core in bad.items():
            with self.subTest(message=message):
                code, out = self.check(core)
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)

    def test_missing_translation(self):
        code, out = self.check(
            "{}", '{"vary":{"s":[["V","thay đổi","Prices vary."]],"ex":[["Ages vary.",""]],"note":"Đi với in."}}'
        )
        self.assertEqual(code, 1, out)
        self.assertIn("bản dịch: thiếu nội dung", out)


if __name__ == "__main__":
    unittest.main()
