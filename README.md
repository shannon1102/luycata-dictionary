# Luycata Dictionary

Từ điển Anh–Việt mở cho người Việt học tiếng Anh. Phát triển bởi VanSE ([Luycata](https://luycata.lovevibee.cloud)).

Dự án **dựa trên** [english-vietnamese-dictionary](https://github.com/skypediacode/english-vietnamese-dictionary) của Skypedia, vốn dựa trên [MinhQND Dictionary](https://github.com/minhqnd/dictionary), Wiktionary và các nguồn mở khác. Các tác giả đó không tham gia hay bảo trợ dự án này. Ghi công đầy đủ: [ATTRIBUTION.md](ATTRIBUTION.md).

Tiếng Việt | [English](README.en.md)

## Có gì mới so với bản gốc

- **Nghĩa viết mới cho từ thông dụng**, xếp nghĩa hay gặp lên đầu, mỗi nghĩa có câu ví dụ riêng; nhiều câu có bản dịch.
- **Từ học thuật (AWL)** có thêm câu ví dụ kèm bản dịch và ghi chú cách dùng.
- **Lọc dữ liệu gốc khi dựng**: bỏ nghĩa trùng, bỏ câu ví dụ sinh theo khuôn, thống nhất mã từ loại.
- **Ghi nguồn từng nghĩa**: `luycata` là phần viết mới, `upstream` là phần của bản gốc.

Số liệu hiện tại nằm trong [stats-luycata.json](stats-luycata.json), do script dựng ghi ra.

## Chất lượng: điều cần biết

Các mục từ mới do **AI soạn nháp**, sau đó kiểm tra bằng script và xem mẫu. **Chưa có người duyệt hết từng mục**, nên vẫn có thể có nghĩa sai hoặc câu dịch chưa tự nhiên. Phần từ bản gốc cũng chưa được dự án này duyệt lại. Nếu thấy lỗi, xin mở issue.

## Dựng và kiểm tra

Chỉ cần Python 3.10 trở lên, không cài thêm thư viện.

```bash
python3 scripts/luycata/check.py            # kiểm tra file mục từ
python3 -m unittest discover -s tests -v    # test
python3 scripts/luycata/build.py            # dựng vào dist/
```

Kết quả trong `dist/` (không commit, dành cho GitHub Releases, phát hành kèm `LICENSE` và `ATTRIBUTION.md`):

| File | Nội dung |
| --- | --- |
| `luycata_en_vi.db` | SQLite đầy đủ: mọi nghĩa, nguồn, ghi chú, câu ví dụ thêm |
| `json/manifest.json`, `json/chunks/*.json` | Bản website Luycata dùng, mỗi từ tối đa 16 nghĩa (nhiều hơn nếu phần viết mới đã vượt số đó) |

Mức độ phổ biến của từ dùng danh sách GSL và AWL. Hai danh sách này của tác giả khác nên không nằm trong repo; thiếu chúng thì vẫn dựng được, nhưng độ phổ biến chỉ còn mức 0 và 1. Đặt `gsl_families.json` và `awl_families.json` vào `data/luycata/wordlists/` nếu có.

Người bảo trì chép mục từ mới từ repo website bằng `scripts/luycata/sync_from.sh <đường dẫn repo website>`.

## Định dạng dữ liệu

### Mục từ biên soạn

`data/luycata/core/*.json`: mỗi từ là danh sách nghĩa `[từ loại, nghĩa, ví dụ, bản dịch ví dụ (tuỳ chọn)]`. `null` là từ cố ý không biên soạn.

```json
{"cat": [["N", "con mèo", "The cat is asleep.", "Con mèo đang ngủ."]], "Bob": null}
```

`data/luycata/awl/*.json`: `s` là nghĩa như trên, `ex` là câu ví dụ kèm bản dịch, `note` là ghi chú cách dùng.

```json
{"vary": {"s": [["V", "thay đổi", "Prices vary."]], "ex": [["Ages vary.", "Tuổi khác nhau."]], "note": "Danh từ là variation."}}
```

Mã từ loại: `N` danh từ, `V` động từ, `A` tính từ, `D` trạng từ, `P` giới từ, `C` liên từ, `PRON` đại từ, `DET` từ hạn định, `NUM` số từ, `INT` thán từ, `AUX` trợ động từ, `PHR` cụm từ, `IDIOM` thành ngữ, `ABBR` viết tắt, `AFFIX` phụ tố.

### SQLite

| Bảng | Cột |
| --- | --- |
| `entries` | `id`, `key` (chữ thường, để tra), `word`, `ipa`, `commonness` (0–2), `note` |
| `senses` | `entry_id`, `position`, `pos`, `definition_vi`, `example`, `example_vi`, `source` |
| `extra_examples` | `entry_id`, `position`, `example`, `example_vi` |
| `meta` | `key`, `value`: phiên bản dữ liệu, nguồn, giấy phép |

```sql
SELECT s.pos, s.definition_vi, s.example, s.source
FROM entries e JOIN senses s ON s.entry_id = e.id
WHERE e.key = 'run' ORDER BY s.position;
```

### JSON

Chia file theo chữ cái đầu, `0.json` cho phần còn lại. Mỗi file: `{"v": 2, "e": {"run": {"w": "run", "ipa": "…", "c": 2, "s": [["V", "chạy", "…"]]}}}`. `ipa` và `c` có thể vắng mặt; từ loại là `null` khi nguồn không rõ.

## Các phần giữ nguyên từ bản gốc

- `dictionary_en_vi.db`: dữ liệu nền, **không sửa**. Cấu trúc ở [schema.sql](schema.sql), số liệu ở [stats.md](stats.md).
- [`web/`](web/README.md) và [`core/`](core/README.md): trang tra cứu của Skypedia, vẫn chạy được trên máy và chỉ đọc dữ liệu nền, chưa có phần viết mới. Các địa chỉ web ghi trong đó là của Skypedia, không phải của Luycata.

## Lộ trình

1. Trạng thái duyệt cho từng mục: nháp, đã kiểm tra, đã có người duyệt.
2. Kết hợp từ (collocation) cho từ thông dụng.
3. Trình độ CEFR, chỉ từ nguồn có giấy phép phù hợp hoặc tự đánh giá.
4. Lỗi người Việt hay mắc cho nhiều từ hơn.

## Đóng góp và giấy phép

Cách sửa nghĩa, thêm từ: [CONTRIBUTING.md](CONTRIBUTING.md). Lịch sử thay đổi: [CHANGELOG.md](CHANGELOG.md).

Toàn bộ repo theo [CC BY-SA 4.0](LICENSE): được dùng lại, kể cả thương mại, nếu ghi công, nêu rõ thay đổi và giữ cùng giấy phép cho bản phái sinh.

## English

Luycata Dictionary is an open English–Vietnamese dictionary for Vietnamese learners, developed by VanSE (Luycata) and based on Skypedia's dictionary, whose authors do not endorse it. The new entries were drafted by AI and checked by script and by sampling; people have not reviewed all of them. Licensed under CC BY-SA 4.0. More in [README.en.md](README.en.md).
