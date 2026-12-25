# Đóng góp cho Luycata Dictionary

Cảm ơn bạn đã giúp từ điển tốt hơn. Có thể mở issue để báo lỗi, hoặc gửi pull request.

## Bản quyền

- **Không chép từ từ điển có bản quyền** (Oxford, Cambridge, Longman, Lạc Việt, các trang tra từ...), kể cả khi đã sửa vài chữ hoặc dịch lại câu ví dụ của họ.
- Chỉ gửi nội dung bạn tự viết hoặc có giấy phép tương thích, và nêu rõ nguồn.
- Nếu dùng AI để soạn, hãy nói rõ trong pull request và tự đọc lại từng mục.
- Mọi đóng góp được phát hành theo [CC BY-SA 4.0](LICENSE).

## Báo lỗi dữ liệu

Mở issue theo mẫu "Dictionary data correction": ghi từ, nội dung hiện tại và đề xuất sửa.

## Sửa hoặc thêm mục từ

1. Sửa trong `data/luycata/core/` hoặc `data/luycata/awl/`. Định dạng ở [README](README.md#định-dạng-dữ-liệu). Mỗi từ chỉ có ở một file.
2. Muốn sửa nghĩa của một từ chỉ có trong bản gốc thì viết mục mới cho từ đó. **Không sửa `dictionary_en_vi.db`**: đó là dữ liệu nền của Skypedia. Lỗi của dữ liệu nền cũng nên báo cho [bản gốc](https://github.com/skypediacode/english-vietnamese-dictionary).
3. Chạy trước khi gửi:

```bash
python3 scripts/luycata/check.py
python3 -m unittest discover -s tests -v
```

## Cách viết

- Nghĩa hay gặp nhất đứng đầu. Nghĩa ngắn, tự nhiên, không có dấu chấm ở cuối.
- Mỗi nghĩa có một câu ví dụ đầy đủ, đời thường, dùng đúng nghĩa đó. Nên kèm bản dịch.
- Không dùng lại một câu ví dụ cho hai nghĩa của cùng một từ; tránh dùng chung giữa hai từ.

## Sửa script

Quy tắc gộp trong `scripts/luycata/build.py` phải khớp với script dựng của website Luycata. Chỉ dùng thư viện chuẩn của Python, và giữ kết quả dựng lặp lại được.

`web/` và `core/` là mã của Skypedia, hướng dẫn chạy ở [web/README.md](web/README.md). Cải tiến cho phần này nên gửi về bản gốc.
