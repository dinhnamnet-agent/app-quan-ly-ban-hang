from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = os.environ.get("VERCEL") == "1"
DATA_DIR = Path("/tmp") if IS_VERCEL else (BASE_DIR / "data")
BACKUP_DIR = DATA_DIR / "backups"
BUNDLED_DB_PATH = BASE_DIR / "data" / "sales_app.db"
DEFAULT_DB_PATH = (Path("/tmp") / "sales_app.db") if IS_VERCEL else BUNDLED_DB_PATH
SCHEMA_PATH = Path(__file__).resolve().parent / "db" / "schema.sql"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

DEFAULT_GSHEET_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1LKdWjwCvfVYj4GwV5o5YsWa3_5tVIVmDOroUhDGhvQ0/edit?usp=sharing"
)

ALLOWED_CATEGORIES = [
    "Điện tử",
    "Gia dụng",
    "Thời trang",
    "Sách",
    "Làm đẹp",
    "Thực phẩm",
]

ALLOWED_UNITS = ["Cái", "Đôi", "Quyển", "Hộp", "Thỏi", "Chai", "Gói"]
ALLOWED_GENDERS = ["Nam", "Nữ", "Khác"]
ALLOWED_SEGMENTS = ["Mới", "Quay lại", "VIP"]
ALLOWED_REGIONS = ["Bắc", "Trung", "Nam"]
ALLOWED_CHANNELS = ["Shopee", "TikTok Shop", "Lazada", "Tiki", "Website"]
ALLOWED_TRAFFIC_SOURCES = [
    "Ads Google",
    "Ads Meta",
    "Direct",
    "Email",
    "KOL",
    "Organic",
]

CITY_REGION_MAP = {
    "Hà Nội": "Bắc",
    "Hải Phòng": "Bắc",
    "Đà Nẵng": "Trung",
    "Huế": "Trung",
    "Nha Trang": "Trung",
    "Quy Nhơn": "Trung",
    "TP.HCM": "Nam",
    "Cần Thơ": "Nam",
    "Biên Hòa": "Nam",
    "Vũng Tàu": "Nam",
}

DEFAULT_CAMPAIGNS = [
    ("Không chiến dịch", None, "Đơn hàng không áp dụng chương trình khuyến mãi"),
    ("Black Friday", "BF2025", "Chương trình ưu đãi Black Friday"),
    ("Brand Awareness", "WELCOME", "Chiến dịch nhận diện thương hiệu & chào khách mới"),
    ("Flash Sale cuối tuần", "WEEKEND15", "Flash Sale ưu đãi cuối tuần"),
    ("Sale 11.11", "DOUBLE11", "Siêu hội mua sắm ngày đôi 11.11"),
    ("Sale 12.12", "DOUBLE12", "Siêu hội mua sắm ngày đôi 12.12"),
    ("Sinh nhật shop", "BIRTHDAY", "Ưu đãi mừng sinh nhật cửa hàng"),
    ("Tết 2026 Sale", "TET2026", "Chương trình khuyến mãi Tết 2026"),
]


def get_db_path() -> Path:
    env_path = os.environ.get("SALES_APP_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH
