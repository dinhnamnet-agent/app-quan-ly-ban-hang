from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.config import (
    ALLOWED_GENDERS,
    ALLOWED_REGIONS,
    ALLOWED_SEGMENTS,
)


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    category: str = Field(..., min_length=1, max_length=100)
    unit: str = Field(..., min_length=1, max_length=50)
    cost_price: float = Field(..., ge=0)
    sale_price: float = Field(..., ge=0)
    stock_qty: int = Field(0, ge=0)
    is_active: int = Field(1, ge=0, le=1)

    @field_validator("sku", "name", "category", "unit")
    @classmethod
    def strip_text(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Không được để trống trường bắt buộc.")
        return val


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    category: Optional[str] = Field(None, min_length=1, max_length=100)
    unit: Optional[str] = Field(None, min_length=1, max_length=50)
    cost_price: Optional[float] = Field(None, ge=0)
    sale_price: Optional[float] = Field(None, ge=0)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class InventoryAdjustRequest(BaseModel):
    change_type: Literal["NHAP_KHO", "BAN_HANG", "HOAN_TRA", "DIEU_CHINH"]
    qty_change: int = Field(..., description="Số lượng thay đổi")
    note: Optional[str] = Field(None, max_length=500)
    ref_order_code: Optional[str] = Field(None, max_length=50)


class CustomerCreate(BaseModel):
    customer_code: Optional[str] = Field(None, max_length=50)
    full_name: str = Field(..., min_length=1, max_length=200)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, max_length=200)
    gender: Optional[str] = None
    segment: str = Field("Mới")
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = None
    address: Optional[str] = Field(None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Họ tên khách hàng không được để trống.")
        return val

    @field_validator("phone", "email", "city", "address", "customer_code")
    @classmethod
    def empty_to_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        val = str(v).strip()
        if val not in ALLOWED_GENDERS:
            raise ValueError(f"Giới tính phải thuộc: {', '.join(ALLOWED_GENDERS)}")
        return val

    @field_validator("segment")
    @classmethod
    def validate_segment(cls, v: str) -> str:
        val = v.strip()
        if val not in ALLOWED_SEGMENTS:
            raise ValueError(f"Phân khúc phải thuộc: {', '.join(ALLOWED_SEGMENTS)}")
        return val

    @field_validator("region")
    @classmethod
    def validate_region(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        val = str(v).strip()
        if val not in ALLOWED_REGIONS:
            raise ValueError(f"Khu vực phải thuộc: {', '.join(ALLOWED_REGIONS)}")
        return val


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=200)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, max_length=200)
    gender: Optional[str] = None
    segment: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = None
    address: Optional[str] = Field(None, max_length=500)

    @field_validator("phone", "email", "city", "address")
    @classmethod
    def empty_to_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None


class CampaignCreate(BaseModel):
    campaign_name: str = Field(..., min_length=1, max_length=150)
    voucher_code: Optional[str] = Field(None, max_length=60)
    description: Optional[str] = Field(None, max_length=500)
    is_active: int = Field(1, ge=0, le=1)

    @field_validator("campaign_name")
    @classmethod
    def clean_campaign_name(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Tên chiến dịch không được để trống.")
        return val

    @field_validator("voucher_code", "description")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None


class CampaignUpdate(BaseModel):
    campaign_name: Optional[str] = Field(None, min_length=1, max_length=150)
    voucher_code: Optional[str] = Field(None, max_length=60)
    description: Optional[str] = Field(None, max_length=500)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class OrderItemInput(BaseModel):
    sku: str = Field(..., min_length=1, max_length=50)
    quantity: int = Field(..., gt=0)
    unit_sale_price: Optional[float] = Field(None, ge=0)
    unit_cost_price: Optional[float] = Field(None, ge=0)
    discount_amount: float = Field(0.0, ge=0)
    discount_percent: Optional[float] = Field(None, ge=0, le=100)


class NewCustomerInline(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200)
    phone: Optional[str] = Field(None, max_length=30)
    address: Optional[str] = Field(None, max_length=500)
    city: Optional[str] = Field(None, max_length=100)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Họ tên khách hàng không được để trống.")
        return val

    @field_validator("phone", "address", "city")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None


class OrderCreate(BaseModel):
    order_code: Optional[str] = Field(None, max_length=50)
    order_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    customer_code: Optional[str] = Field(None, max_length=50)
    new_customer: Optional[NewCustomerInline] = None
    customer_segment_snapshot: Optional[str] = None
    shipping_city: str = Field(..., min_length=1, max_length=100)
    shipping_region: Optional[str] = None
    shipping_fee: float = Field(0.0, ge=0)
    channel: str = Field("Website", min_length=1, max_length=50)
    campaign_name: str = Field("Không chiến dịch", min_length=1, max_length=150)
    traffic_source: str = Field("Direct", min_length=1, max_length=60)
    voucher_code: Optional[str] = Field(None, max_length=60)
    rating: Optional[int] = Field(None, ge=1, le=5)
    note: Optional[str] = Field(None, max_length=1000)
    items: list[OrderItemInput] = Field(..., min_length=1)

    @field_validator("shipping_region")
    @classmethod
    def validate_region(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        val = str(v).strip()
        if val not in ALLOWED_REGIONS:
            raise ValueError(f"Khu vực giao hàng phải thuộc: {', '.join(ALLOWED_REGIONS)}")
        return val

    @field_validator("voucher_code", "note", "order_code", "customer_code")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None


class OrderUpdate(BaseModel):
    order_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    customer_code: str = Field(..., min_length=1, max_length=50)
    customer_segment_snapshot: Optional[str] = None
    shipping_city: str = Field(..., min_length=1, max_length=100)
    shipping_region: str = Field(...)
    shipping_fee: float = Field(0.0, ge=0)
    channel: str = Field(..., min_length=1, max_length=50)
    campaign_name: str = Field("Không chiến dịch", min_length=1, max_length=150)
    traffic_source: str = Field(..., min_length=1, max_length=60)
    voucher_code: Optional[str] = Field(None, max_length=60)
    rating: Optional[int] = Field(None, ge=1, le=5)
    note: Optional[str] = Field(None, max_length=1000)
    items: list[OrderItemInput] = Field(..., min_length=1)


class SettingsUpdate(BaseModel):
    auto_deduct_stock: Optional[bool] = None
    low_stock_threshold: Optional[int] = Field(None, ge=0, le=100000)
    default_gsheet_url: Optional[str] = None


class GoogleSheetImportRequest(BaseModel):
    url: str = Field(..., min_length=10)
    duplicate_mode: Literal["skip", "import_with_warning"] = "skip"


class CommitImportRequest(BaseModel):
    preview_id: str = Field(..., min_length=1)
    duplicate_mode: Literal["skip", "import_with_warning"] = "skip"


class ApiError(BaseModel):
    detail: str
    extra: Optional[dict[str, Any]] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def clean_user(cls, v: str) -> str:
        val = v.strip().lower()
        if not val:
            raise ValueError("Vui lòng nhập tên đăng nhập.")
        return val


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    full_name: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["admin", "staff"] = "staff"
    email: Optional[str] = Field(None, max_length=200)
    phone: Optional[str] = Field(None, max_length=30)
    is_active: int = Field(1, ge=0, le=1)

    @field_validator("username")
    @classmethod
    def norm_username(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("full_name")
    @classmethod
    def clean_fullname(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Họ tên nhân viên không được để trống.")
        return val

    @field_validator("email", "phone")
    @classmethod
    def opt_str(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=150)
    role: Optional[Literal["admin", "staff"]] = None
    email: Optional[str] = Field(None, max_length=200)
    phone: Optional[str] = Field(None, max_length=30)
    is_active: Optional[int] = Field(None, ge=0, le=1)
    new_password: Optional[str] = Field(None, min_length=6, max_length=128)

    @field_validator("email", "phone")
    @classmethod
    def opt_str(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        return val or None

