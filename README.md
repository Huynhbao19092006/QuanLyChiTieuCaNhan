# 💰 QUẢN LÝ CHI TIÊU CÁ NHÂN

## 1. Giới thiệu

Phần mềm Quản lý chi tiêu cá nhân giúp người dùng theo dõi thu nhập, chi tiêu và quản lý tài chính cá nhân một cách thuận tiện.

Dự án được xây dựng bằng Python, sử dụng Streamlit để phát triển giao diện và FastAPI để xây dựng hệ thống API.

## 2. Công nghệ sử dụng

- **Python:** Ngôn ngữ lập trình chính.
- **Streamlit:** Xây dựng giao diện người dùng.
- **streamlit-antd-components:** Thành phần điều hướng theo Ant Design.
- **FastAPI:** Xây dựng REST API.
- **SQLModel / SQLAlchemy:** Quản lý dữ liệu.
- **PostgreSQL (Neon):** Lưu trữ dữ liệu trực tuyến.
- **SQLite:** Cơ sở dữ liệu sử dụng khi phát triển local.
- **Pandas / Altair:** Xử lý dữ liệu và trực quan hóa thống kê.
- **Pillow:** Kiểm tra, thu nhỏ và chuẩn hóa ảnh đại diện.
- **GitHub:** Quản lý mã nguồn.

## 3. Chức năng chính

- Đăng ký và đăng nhập tài khoản.
- Quản lý thông tin tài khoản và ảnh đại diện.
- Quản lý danh mục thu nhập và chi tiêu.
- Thêm, sửa, xóa giao dịch.
- Theo dõi lịch sử giao dịch.
- Thống kê thu nhập, chi tiêu và số dư.
- Trực quan hóa dữ liệu bằng biểu đồ.
- Theo dõi ngân sách theo danh mục và xu hướng chi tiêu hàng tháng.
- Nhập dữ liệu từ CSV.
- Xuất dữ liệu sang Excel.
- Quản lý dữ liệu thông qua API.

## 4. Cấu trúc dự án

```text
QuanLyChiTieuCaNhan/
│
├── api.py
├── api_client.py
├── config.py
├── database.py
├── main.py
├── app.py
├── models.py
├── requirements.txt
├── .gitignore
├── README.md
│
├── services/
│   ├── auth_service.py
│   ├── budget_service.py
│   ├── category_service.py
│   ├── data_service.py
│   ├── export_service.py
│   ├── statistics_service.py
│   └── transaction_service.py
│
├── utils/
│   ├── formatters.py
│   ├── api_errors.py
│   ├── page_context.py
│   ├── session.py
│   ├── ui_helpers.py
│   └── validators.py
│
├── components/
│   └── auth_sun_moon/
│       ├── index.html
│       ├── style.css
│       ├── main.js
│       └── __init__.py
│
├── ui/
│   ├── views/
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── transactions.py
│   │   ├── categories.py
│   │   ├── budget.py
│   │   ├── statistics.py
│   │   ├── profile.py
│   │   └── export.py
│   ├── helpers.py
│   ├── layout.py
│   ├── notifications.py
│   ├── session.py
│   └── styles.py
│
├── styles/
│   ├── style.css
│   ├── auth.css
│   ├── transactions.css
│   ├── income.css
│   ├── categories.css
│   ├── statistics.css
│   ├── export.css
│   └── profile.css
│
├── data/
│
└── venv/
```

`main.py` là entry point chính của Streamlit. `app.py` là launcher tương thích
chuyển tiếp tới `main.py`, nên có thể khởi chạy ứng dụng từ một trong hai tệp.
`legacy_ui.py` chỉ còn là marker tương thích; giao diện hiện tại nằm trong
`ui/`, với các dịch vụ và tiện ích dùng chung trong `services/` và `utils/`.

## 5. Cài đặt dự án

### Bước 1: Clone repository

```bash
git clone https://github.com/Huynhbao19092006/QuanLyChiTieuCaNhan.git
```

### Bước 2: Di chuyển vào thư mục dự án

```bash
cd QuanLyChiTieuCaNhan
```

### Bước 3: Tạo môi trường ảo

Windows:

```powershell
python -m venv venv
venv\Scripts\activate
```

### Bước 4: Cài đặt thư viện

```bash
pip install -r requirements.txt
```

## 6. Cấu hình môi trường

Tạo file `.env` tại thư mục gốc dự án.

Ví dụ:

```env
ENVIRONMENT=development
SECRET_KEY=your_secret_key_here
DATABASE_URL=
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Lưu ý:

- Khi sử dụng PostgreSQL, điền chuỗi kết nối Neon vào `DATABASE_URL`.
- Không chia sẻ file `.env` hoặc đưa thông tin bí mật lên GitHub.
- Khi triển khai production, cần cấu hình biến môi trường riêng trên máy chủ.

## 7. Khởi chạy chương trình

### Khởi chạy FastAPI

```bash
python -m uvicorn api:app --reload
```

Khi API khởi động, ứng dụng tự thêm cột ảnh đại diện còn thiếu vào bảng
`user`; đây là migration bổ sung, không xóa dữ liệu hiện có. Ảnh tải lên
được giới hạn 2 MB, kiểm tra nội dung và chuẩn hóa thành WebP tối đa 512 px.

API:

```text
http://127.0.0.1:8000
```

Tài liệu API:

```text
http://127.0.0.1:8000/docs
```

### Khởi chạy Streamlit

Mở một Terminal khác:

```bash
streamlit run main.py
```

Giao diện:

```text
http://localhost:8501
```

## 8. Tác giả

**Dự án:** Quản lý chi tiêu cá nhân

**Ngôn ngữ:** Python

**Mục đích:** Hỗ trợ quản lý thu nhập, chi tiêu và theo dõi tình hình tài chính cá nhân.

---

© 2026 Quản lý chi tiêu cá nhân.