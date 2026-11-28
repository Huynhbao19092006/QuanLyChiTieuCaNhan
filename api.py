
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from typing import Literal, Optional
import hashlib
import os
import secrets
import smtplib
from email.message import EmailMessage

from fastapi import (
    FastAPI,
    Depends,
    File,
    HTTPException,
    Response,
    status,
    Security,
    Query,
    UploadFile,
)

from fastapi.security import (
    OAuth2PasswordRequestForm,
    SecurityScopes,
)

from pydantic import BaseModel, EmailStr, Field
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import Session, select
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database import engine, create_db_and_tables
from models import Budget, PasswordResetToken, User, Category, Transaction

from auth import (
    oauth2_scheme,
    verify_password,
    hash_password,
    create_access_token,
    decode_access_token,
)

from config import ACCESS_TOKEN_EXPIRE_MINUTES
from services.auth_service import register_user


# =====================================================
# 1. KHỞI TẠO FASTAPI
# =====================================================

app = FastAPI(
    title="Personal Expense Management API",
    description=(
        "API quản lý chi tiêu cá nhân, "
        "JWT Authentication và OAuth2 Scopes."
    ),
    version="3.0.0",
)

AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_MAX_PIXELS = 20_000_000
AVATAR_SIZE = (512, 512)
AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}


# =====================================================
# 2. KẾT NỐI DATABASE
# =====================================================

def get_db():
    with Session(engine) as session:
        yield session


@app.on_event("startup")
def startup_event():
    create_db_and_tables()


# =====================================================
# 3. SCHEMAS - NGƯỜI DÙNG
# =====================================================

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserRead(BaseModel):
    id: int
    username: str
    email: EmailStr
    has_avatar: bool = False


class UserUpdate(BaseModel):
    email: EmailStr


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=20)
    new_password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str


def _normalize_avatar_image(image_data):
    try:
        with Image.open(BytesIO(image_data)) as image:
            if image.format not in AVATAR_FORMATS:
                raise HTTPException(
                    status_code=415,
                    detail="Chỉ hỗ trợ ảnh JPEG, PNG hoặc WebP.",
                )
            if image.width * image.height > AVATAR_MAX_PIXELS:
                raise HTTPException(
                    status_code=413,
                    detail="Kích thước ảnh quá lớn.",
                )
            image.verify()

        with Image.open(BytesIO(image_data)) as image:
            image = ImageOps.exif_transpose(image)
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba_image = image.convert("RGBA")
                background = Image.new(
                    "RGBA",
                    rgba_image.size,
                    (255, 255, 255, 255),
                )
                image = Image.alpha_composite(
                    background,
                    rgba_image,
                ).convert("RGB")
            else:
                image = image.convert("RGB")

            image.thumbnail(AVATAR_SIZE, Image.Resampling.LANCZOS)
            normalized = BytesIO()
            image.save(
                normalized,
                format="WEBP",
                quality=85,
                method=6,
            )
            return normalized.getvalue()
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail="Tệp tải lên không phải ảnh hợp lệ.",
        ) from error


# =====================================================
# 4. SCHEMAS - DANH MỤC
# =====================================================

class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category_type: Literal["income", "expense"]


class CategoryRead(BaseModel):
    id: int
    name: str
    category_type: str


# =====================================================
# 5. SCHEMAS - GIAO DỊCH
# =====================================================

class TransactionCreate(BaseModel):
    category_id: int
    transaction_type: Literal["income", "expense"]
    amount: Decimal = Field(gt=0)
    description: str = Field(default="", max_length=500)
    transaction_date: date


# Cho phép cập nhật từng trường riêng lẻ
class TransactionUpdate(BaseModel):
    category_id: Optional[int] = None

    transaction_type: Optional[
        Literal["income", "expense"]
    ] = None

    amount: Optional[Decimal] = Field(
        default=None,
        gt=0,
    )

    description: Optional[str] = Field(
        default=None,
        max_length=500,
    )

    transaction_date: Optional[date] = None


class TransactionRead(BaseModel):
    id: int
    transaction_type: str
    amount: Decimal
    description: str
    transaction_date: date
    category_id: int


class BudgetCreate(BaseModel):
    category_id: int = Field(gt=0)
    year: int = Field(ge=2000, le=9999)
    month: int = Field(ge=1, le=12)
    amount: Decimal = Field(gt=0)


class BudgetUpdate(BaseModel):
    amount: Decimal = Field(gt=0)


class BudgetRead(BaseModel):
    id: int
    category_id: int
    category_name: str
    year: int
    month: int
    amount: Decimal


# =====================================================
# 6. HÀM CHUẨN HÓA DỮ LIỆU
# =====================================================

def transaction_to_dict(transaction: Transaction):
    return {
        "id": transaction.id,
        "transaction_type": transaction.transaction_type,
        "amount": transaction.amount,
        "description": transaction.description or "",
        "transaction_date": transaction.transaction_date,
        "category_id": transaction.category_id,
    }


def category_to_dict(category: Category):
    return {
        "id": category.id,
        "name": category.name,
        "category_type": category.category_type,
    }


def budget_to_dict(budget: Budget, category: Category):
    return {
        "id": budget.id,
        "category_id": budget.category_id,
        "category_name": category.name,
        "year": budget.year,
        "month": budget.month,
        "amount": budget.amount,
    }


# =====================================================
# 7. ĐĂNG KÝ TÀI KHOẢN
# =====================================================

@app.post(
    "/users/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    tags=["user"],
)
def create_user(
    user_data: UserCreate,
    session: Session = Depends(get_db),
):
    username = user_data.username.strip()
    email = str(user_data.email).strip().lower()

    if not username:
        raise HTTPException(
            status_code=400,
            detail="Tên đăng nhập không được để trống.",
        )

    try:
        success, result = register_user(
            session,
            username,
            email,
            user_data.password,
        )

        if not success:
            raise HTTPException(
                status_code=409,
                detail=result,
            )

        user = session.exec(
            select(User).where(User.username == username)
        ).first()

        if user is None:
            raise HTTPException(
                status_code=500,
                detail="Không thể tạo tài khoản.",
            )

        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
        }

    except IntegrityError:
        session.rollback()

        raise HTTPException(
            status_code=409,
            detail="Tên đăng nhập hoặc email đã được sử dụng.",
        )


# =====================================================
# 8. ĐĂNG NHẬP - JWT
# =====================================================

@app.post(
    "/token",
    response_model=Token,
    tags=["authentication"],
)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_db),
):
    identifier = form_data.username.strip()

    user = session.exec(
        select(User).where(
            (User.username == identifier)
            | (User.email == identifier.lower())
        )
    ).first()

    if (
        user is None
        or not verify_password(
            form_data.password,
            user.password_hash,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    allowed_scopes = {
        "me",
        "transactions",
        "categories",
        "budgets",
    }

    if not set(form_data.scopes).issubset(allowed_scopes):
        raise HTTPException(
            status_code=400,
            detail="Scope không hợp lệ.",
        )

    access_token = create_access_token(
        data={
            "sub": user.username,
            "scopes": form_data.scopes,
        },
        expires_delta=timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# =====================================================
# 9. XÁC THỰC JWT VÀ OAUTH2 SCOPES
# =====================================================

def get_current_user(
    security_scopes: SecurityScopes,
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_db),
):
    authenticate_value = "Bearer"

    if security_scopes.scopes:
        authenticate_value = (
            f'Bearer scope="{security_scopes.scope_str}"'
        )

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Không thể xác thực thông tin đăng nhập.",
        headers={"WWW-Authenticate": authenticate_value},
    )

    payload = decode_access_token(token)

    if payload is None:
        raise credentials_exception

    username = payload.get("sub")
    scopes = payload.get("scopes", [])

    if (
        not username
        or not isinstance(scopes, list)
        or not all(isinstance(scope, str) for scope in scopes)
    ):
        raise credentials_exception

    user = session.exec(
        select(User).where(User.username == username)
    ).first()

    if user is None:
        raise credentials_exception

    for scope in security_scopes.scopes:
        if scope not in scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có đủ quyền truy cập.",
            )

    return user


# =====================================================
# 10. LẤY THÔNG TIN TÀI KHOẢN
# =====================================================

@app.get(
    "/users/me",
    response_model=UserRead,
    tags=["user"],
)
def read_users_me(
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "has_avatar": current_user.avatar_data is not None,
    }


# =====================================================
# 11. CẬP NHẬT EMAIL TÀI KHOẢN
# =====================================================

@app.put(
    "/users/me",
    response_model=UserRead,
    tags=["user"],
)
def update_my_profile(
    user_data: UserUpdate,
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
    session: Session = Depends(get_db),
):
    new_email = str(user_data.email).strip().lower()

    existing_user = session.exec(
        select(User).where(
            User.email == new_email,
            User.id != current_user.id,
        )
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email đã được sử dụng bởi tài khoản khác.",
        )

    current_user.email = new_email

    try:
        session.add(current_user)
        session.commit()
        session.refresh(current_user)

    except IntegrityError:
        session.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email đã tồn tại.",
        )

    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "has_avatar": current_user.avatar_data is not None,
    }


@app.get(
    "/users/me/avatar",
    tags=["user"],
)
def read_my_avatar(
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
):
    if not current_user.avatar_data:
        raise HTTPException(
            status_code=404,
            detail="Tài khoản chưa có ảnh đại diện.",
        )

    return Response(
        content=current_user.avatar_data,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store"},
    )


@app.put(
    "/users/me/avatar",
    tags=["user"],
)
async def update_my_avatar(
    avatar: UploadFile = File(...),
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
    session: Session = Depends(get_db),
):
    if avatar.content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp",
    }:
        raise HTTPException(
            status_code=415,
            detail="Chỉ hỗ trợ ảnh JPEG, PNG hoặc WebP.",
        )

    image_data = await avatar.read(AVATAR_MAX_BYTES + 1)
    if len(image_data) > AVATAR_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Ảnh đại diện không được lớn hơn 2 MB.",
        )

    normalized_image = _normalize_avatar_image(image_data)
    current_user.avatar_data = normalized_image

    try:
        session.add(current_user)
        session.commit()
        session.refresh(current_user)
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail="Không thể lưu ảnh đại diện.",
        ) from error

    return Response(
        content=current_user.avatar_data,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store"},
    )


@app.delete(
    "/users/me/avatar",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["user"],
)
def delete_my_avatar(
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
    session: Session = Depends(get_db),
):
    if current_user.avatar_data is not None:
        current_user.avatar_data = None

        try:
            session.add(current_user)
            session.commit()
        except SQLAlchemyError as error:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="Không thể xóa ảnh đại diện.",
            ) from error

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =====================================================
# 12. ĐỔI MẬT KHẨU
# =====================================================

@app.post(
    "/users/me/change-password",
    tags=["user"],
)
def change_my_password(
    payload: PasswordChange,
    current_user: User = Security(
        get_current_user,
        scopes=["me"],
    ),
    session: Session = Depends(get_db),
):
    if not verify_password(
        payload.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=400,
            detail="Mật khẩu hiện tại không chính xác.",
        )

    if verify_password(
        payload.new_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=400,
            detail="Mật khẩu mới phải khác mật khẩu hiện tại.",
        )

    current_user.password_hash = hash_password(
        payload.new_password
    )

    session.add(current_user)
    session.commit()

    return {
        "message": (
            "Đổi mật khẩu thành công. "
            "Vui lòng đăng nhập lại."
        )
    }


# =====================================================
# 13. QUÊN VÀ ĐẶT LẠI MẬT KHẨU
# =====================================================

def _password_reset_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _send_password_reset_email(email: str, reset_url: str) -> None:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_username).strip()

    if not smtp_host or not smtp_username or not smtp_password or not smtp_from:
        raise RuntimeError(
            "Chưa cấu hình SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD và SMTP_FROM."
        )

    message = EmailMessage()
    message["Subject"] = "Đặt lại mật khẩu - Personal Finance"
    message["From"] = smtp_from
    message["To"] = email
    message.set_content(
        "Bạn vừa yêu cầu đặt lại mật khẩu.\n\n"
        f"Mở liên kết sau để đặt lại mật khẩu:\n{reset_url}\n\n"
        "Liên kết hết hạn sau 30 phút.\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua email này."
    )
    message.add_alternative(
        f"""
        <html>
          <body style="font-family:Arial,sans-serif;color:#1b2540">
            <h2>Đặt lại mật khẩu</h2>
            <p>Bạn vừa yêu cầu đặt lại mật khẩu cho tài khoản Personal Finance.</p>
            <p>
              <a href="{reset_url}"
                 style="display:inline-block;padding:12px 18px;background:#5b8cff;color:white;
                        text-decoration:none;border-radius:8px;font-weight:bold">
                Đặt lại mật khẩu
              </a>
            </p>
            <p>Liên kết hết hạn sau 30 phút.</p>
            <p>Nếu bạn không yêu cầu, hãy bỏ qua email này.</p>
          </body>
        </html>
        """,
        subtype="html",
    )

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(smtp_username, smtp_password)
        smtp.send_message(message)


@app.post("/auth/password-reset/request", tags=["auth"])
def request_password_reset(
    payload: PasswordResetRequest,
    session: Session = Depends(get_db),
):
    user = session.exec(
        select(User).where(User.email == payload.email.strip().lower())
    ).first()

    if user:
        token = secrets.token_urlsafe(32)
        token_hash = _password_reset_token_hash(token)

        old_tokens = session.exec(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
        ).all()
        for old_token in old_tokens:
            old_token.used_at = datetime.now(timezone.utc)

        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
        session.add(reset_token)
        session.commit()

        app_base_url = os.getenv(
            "APP_BASE_URL",
            "http://127.0.0.1:8501",
        ).strip().rstrip("/")
        reset_url = f"{app_base_url}/?reset_token={token}"

        try:
            _send_password_reset_email(user.email, reset_url)
        except (RuntimeError, smtplib.SMTPException, OSError) as error:
            reset_token.used_at = datetime.now(timezone.utc)
            session.add(reset_token)
            session.commit()
            raise HTTPException(
                status_code=503,
                detail=f"Không thể gửi email đặt lại mật khẩu: {error}",
            )

    return {
        "message": (
            "Nếu email tồn tại trong hệ thống, "
            "chúng tôi đã gửi hướng dẫn đặt lại mật khẩu."
        )
    }


@app.post("/auth/password-reset/confirm", tags=["auth"])
def confirm_password_reset(
    payload: PasswordResetConfirm,
    session: Session = Depends(get_db),
):
    token_hash = _password_reset_token_hash(payload.token)
    reset_token = session.exec(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
        )
    ).first()

    if not reset_token or reset_token.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="Liên kết đặt lại mật khẩu không hợp lệ hoặc đã được sử dụng.",
        )

    expires_at = reset_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        reset_token.used_at = datetime.now(timezone.utc)
        session.add(reset_token)
        session.commit()
        raise HTTPException(
            status_code=400,
            detail="Liên kết đặt lại mật khẩu đã hết hạn.",
        )

    user = session.get(User, reset_token.user_id)
    if not user:
        raise HTTPException(
            status_code=400,
            detail="Liên kết đặt lại mật khẩu không hợp lệ.",
        )

    user.password_hash = hash_password(payload.new_password)
    reset_token.used_at = datetime.now(timezone.utc)
    session.add(user)
    session.add(reset_token)
    session.commit()

    return {"message": "Đặt lại mật khẩu thành công. Vui lòng đăng nhập lại."}


# =====================================================
# 13. KIỂM TRA DANH MỤC THUỘC NGƯỜI DÙNG
# =====================================================

def get_owned_category(
    session: Session,
    category_id: int,
    user_id: int,
):
    return session.exec(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == user_id,
        )
    ).first()


# =====================================================
# 14. LẤY DANH SÁCH DANH MỤC
# =====================================================

@app.get(
    "/categories",
    response_model=list[CategoryRead],
    tags=["categories"],
)
def read_categories(
    current_user: User = Security(
        get_current_user,
        scopes=["categories"],
    ),
    session: Session = Depends(get_db),
):
    categories = session.exec(
        select(Category)
        .where(Category.user_id == current_user.id)
        .order_by(Category.id.desc())
    ).all()

    return [
        category_to_dict(item)
        for item in categories
    ]


# =====================================================
# 15. THÊM DANH MỤC
# =====================================================

@app.post(
    "/categories",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    tags=["categories"],
)
def create_category(
    category_data: CategoryCreate,
    current_user: User = Security(
        get_current_user,
        scopes=["categories"],
    ),
    session: Session = Depends(get_db),
):
    name = category_data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Tên danh mục không được để trống.",
        )

    existing = session.exec(
        select(Category).where(
            Category.user_id == current_user.id,
            Category.name == name,
            Category.category_type == category_data.category_type,
        )
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Danh mục này đã tồn tại.",
        )

    category = Category(
        user_id=current_user.id,
        name=name,
        category_type=category_data.category_type,
    )

    session.add(category)
    session.commit()
    session.refresh(category)

    return category_to_dict(category)


# =====================================================
# 16. SỬA DANH MỤC
# =====================================================

@app.put(
    "/categories/{category_id}",
    response_model=CategoryRead,
    tags=["categories"],
)
def update_category(
    category_id: int,
    category_data: CategoryCreate,
    current_user: User = Security(
        get_current_user,
        scopes=["categories"],
    ),
    session: Session = Depends(get_db),
):
    category = get_owned_category(
        session,
        category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy danh mục.",
        )

    if category_data.category_type != category.category_type:
        linked_budget = session.exec(
            select(Budget).where(
                Budget.category_id == category_id,
                Budget.user_id == current_user.id,
            )
        ).first()

        if linked_budget:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Không thể đổi loại danh mục đang có ngân sách. "
                    "Hãy xóa ngân sách trước."
                ),
            )

    name = category_data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Tên danh mục không được để trống.",
        )

    existing = session.exec(
        select(Category).where(
            Category.user_id == current_user.id,
            Category.name == name,
            Category.category_type == category_data.category_type,
            Category.id != category_id,
        )
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Danh mục này đã tồn tại.",
        )

    category.name = name
    category.category_type = category_data.category_type

    session.add(category)
    session.commit()
    session.refresh(category)

    return category_to_dict(category)


# =====================================================
# 17. XÓA DANH MỤC
# =====================================================

@app.delete(
    "/categories/{category_id}",
    tags=["categories"],
)
def delete_category(
    category_id: int,
    current_user: User = Security(
        get_current_user,
        scopes=["categories"],
    ),
    session: Session = Depends(get_db),
):
    category = get_owned_category(
        session,
        category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy danh mục.",
        )

    linked_budget = session.exec(
        select(Budget).where(
            Budget.category_id == category_id,
            Budget.user_id == current_user.id,
        )
    ).first()

    if linked_budget:
        raise HTTPException(
            status_code=400,
            detail=(
                "Không thể xóa danh mục đang có ngân sách. "
                "Hãy xóa ngân sách trước."
            ),
        )

    linked_transaction = session.exec(
        select(Transaction).where(
            Transaction.category_id == category_id,
            Transaction.user_id == current_user.id,
        )
    ).first()

    if linked_transaction:
        raise HTTPException(
            status_code=400,
            detail=(
                "Không thể xóa danh mục đang có giao dịch. "
                "Hãy chuyển hoặc xóa các giao dịch liên quan trước."
            ),
        )

    session.delete(category)
    session.commit()

    return {
        "message": "Xóa danh mục thành công."
    }


def get_owned_budget(
    session: Session,
    budget_id: int,
    user_id: int,
):
    return session.exec(
        select(Budget).where(
            Budget.id == budget_id,
            Budget.user_id == user_id,
        )
    ).first()


@app.get(
    "/budgets",
    response_model=list[BudgetRead],
    tags=["budgets"],
)
def read_budgets(
    year: int = Query(ge=2000, le=9999),
    month: int = Query(ge=1, le=12),
    current_user: User = Security(
        get_current_user,
        scopes=["budgets"],
    ),
    session: Session = Depends(get_db),
):
    budgets = session.exec(
        select(Budget)
        .where(
            Budget.user_id == current_user.id,
            Budget.year == year,
            Budget.month == month,
        )
        .order_by(Budget.category_id)
    ).all()

    if not budgets:
        return []

    category_ids = {budget.category_id for budget in budgets}
    categories = session.exec(
        select(Category).where(
            Category.user_id == current_user.id,
            Category.id.in_(category_ids),
        )
    ).all()
    category_by_id = {
        category.id: category
        for category in categories
    }

    return [
        budget_to_dict(budget, category_by_id[budget.category_id])
        for budget in budgets
        if budget.category_id in category_by_id
    ]


@app.post(
    "/budgets",
    response_model=BudgetRead,
    status_code=status.HTTP_201_CREATED,
    tags=["budgets"],
)
def create_budget(
    budget_data: BudgetCreate,
    current_user: User = Security(
        get_current_user,
        scopes=["budgets"],
    ),
    session: Session = Depends(get_db),
):
    category = get_owned_category(
        session,
        budget_data.category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy danh mục.",
        )

    if category.category_type != "expense":
        raise HTTPException(
            status_code=400,
            detail="Ngân sách chỉ áp dụng cho danh mục chi tiêu.",
        )

    existing_budget = session.exec(
        select(Budget).where(
            Budget.user_id == current_user.id,
            Budget.category_id == budget_data.category_id,
            Budget.year == budget_data.year,
            Budget.month == budget_data.month,
        )
    ).first()

    if existing_budget:
        raise HTTPException(
            status_code=409,
            detail="Danh mục này đã có ngân sách trong tháng đã chọn.",
        )

    budget = Budget(
        user_id=current_user.id,
        category_id=budget_data.category_id,
        year=budget_data.year,
        month=budget_data.month,
        amount=budget_data.amount,
    )
    session.add(budget)

    try:
        session.commit()
        session.refresh(budget)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="Danh mục này đã có ngân sách trong tháng đã chọn.",
        )

    return budget_to_dict(budget, category)


@app.put(
    "/budgets/{budget_id}",
    response_model=BudgetRead,
    tags=["budgets"],
)
def update_budget(
    budget_id: int,
    budget_data: BudgetUpdate,
    current_user: User = Security(
        get_current_user,
        scopes=["budgets"],
    ),
    session: Session = Depends(get_db),
):
    budget = get_owned_budget(
        session,
        budget_id,
        current_user.id,
    )

    if budget is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy ngân sách.",
        )

    category = get_owned_category(
        session,
        budget.category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy danh mục cho ngân sách.",
        )

    budget.amount = budget_data.amount
    session.add(budget)
    session.commit()
    session.refresh(budget)

    return budget_to_dict(budget, category)


@app.delete(
    "/budgets/{budget_id}",
    tags=["budgets"],
)
def delete_budget(
    budget_id: int,
    current_user: User = Security(
        get_current_user,
        scopes=["budgets"],
    ),
    session: Session = Depends(get_db),
):
    budget = get_owned_budget(
        session,
        budget_id,
        current_user.id,
    )

    if budget is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy ngân sách.",
        )

    session.delete(budget)
    session.commit()

    return {"message": "Xóa ngân sách thành công."}


# =====================================================
# 18. LẤY DANH SÁCH GIAO DỊCH
# =====================================================

@app.get(
    "/transactions",
    response_model=list[TransactionRead],
    tags=["transactions"],
)
def read_transactions(
    current_user: User = Security(
        get_current_user,
        scopes=["transactions"],
    ),
    session: Session = Depends(get_db),
    date_from: Optional[date] = Query(
        default=None,
        description="Ngày bắt đầu",
    ),
    date_to: Optional[date] = Query(
        default=None,
        description="Ngày kết thúc",
    ),
    transaction_type: Optional[
        Literal["income", "expense"]
    ] = Query(default=None),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=400,
            detail="Ngày bắt đầu không được lớn hơn ngày kết thúc.",
        )

    statement = select(Transaction).where(
        Transaction.user_id == current_user.id
    )

    if date_from:
        statement = statement.where(
            Transaction.transaction_date >= date_from
        )

    if date_to:
        statement = statement.where(
            Transaction.transaction_date <= date_to
        )

    if transaction_type:
        statement = statement.where(
            Transaction.transaction_type == transaction_type
        )

    statement = statement.order_by(
        Transaction.transaction_date.desc()
    )

    transactions = session.exec(statement).all()

    return [
        transaction_to_dict(item)
        for item in transactions
    ]


# =====================================================
# 19. THÊM GIAO DỊCH
# =====================================================

@app.post(
    "/transactions",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    tags=["transactions"],
)
def create_transaction(
    transaction_data: TransactionCreate,
    current_user: User = Security(
        get_current_user,
        scopes=["transactions"],
    ),
    session: Session = Depends(get_db),
):
    category = get_owned_category(
        session,
        transaction_data.category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Danh mục không tồn tại hoặc không thuộc tài khoản.",
        )

    if category.category_type != transaction_data.transaction_type:
        raise HTTPException(
            status_code=400,
            detail="Loại giao dịch không khớp với danh mục.",
        )

    transaction = Transaction(
        user_id=current_user.id,
        category_id=transaction_data.category_id,
        transaction_type=transaction_data.transaction_type,
        amount=transaction_data.amount,
        description=transaction_data.description.strip(),
        transaction_date=transaction_data.transaction_date,
    )

    session.add(transaction)
    session.commit()
    session.refresh(transaction)

    return transaction_to_dict(transaction)


# =====================================================
# 20. SỬA GIAO DỊCH
# =====================================================

@app.put(
    "/transactions/{transaction_id}",
    response_model=TransactionRead,
    tags=["transactions"],
)
def update_transaction(
    transaction_id: int,
    transaction_data: TransactionUpdate,
    current_user: User = Security(
        get_current_user,
        scopes=["transactions"],
    ),
    session: Session = Depends(get_db),
):
    # Tìm giao dịch thuộc tài khoản hiện tại
    transaction = session.exec(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id,
        )
    ).first()

    if transaction is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy giao dịch.",
        )

    # Chỉ lấy những trường được gửi lên
    updates = transaction_data.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Không có thông tin cần cập nhật.",
        )

    # Lấy giá trị mới hoặc giữ nguyên giá trị cũ
    new_category_id = updates.get(
        "category_id",
        transaction.category_id,
    )

    new_transaction_type = updates.get(
        "transaction_type",
        transaction.transaction_type,
    )

    # Kiểm tra quyền sở hữu danh mục
    category = get_owned_category(
        session,
        new_category_id,
        current_user.id,
    )

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Danh mục không tồn tại hoặc không thuộc tài khoản.",
        )

    # Kiểm tra loại giao dịch và danh mục
    if category.category_type != new_transaction_type:
        raise HTTPException(
            status_code=400,
            detail="Loại giao dịch không khớp với danh mục.",
        )

    # Cập nhật từng trường được gửi lên
    for field, value in updates.items():
        if field == "description":
            value = value.strip()

        setattr(transaction, field, value)

    # Lưu dữ liệu
    try:
        session.add(transaction)
        session.commit()
        session.refresh(transaction)

    except Exception:
        session.rollback()

        raise HTTPException(
            status_code=500,
            detail="Có lỗi xảy ra khi cập nhật giao dịch.",
        )

    return transaction_to_dict(transaction)


# =====================================================
# 21. XÓA GIAO DỊCH
# =====================================================

@app.delete(
    "/transactions/{transaction_id}",
    tags=["transactions"],
)
def delete_transaction(
    transaction_id: int,
    current_user: User = Security(
        get_current_user,
        scopes=["transactions"],
    ),
    session: Session = Depends(get_db),
):
    transaction = session.exec(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id,
        )
    ).first()

    if transaction is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy giao dịch.",
        )

    session.delete(transaction)
    session.commit()

    return {
        "message": "Xóa giao dịch thành công."
    }


# =====================================================
# 22. THỐNG KÊ THU CHI
# =====================================================

@app.get(
    "/statistics",
    tags=["statistics"],
)
def get_statistics(
    current_user: User = Security(
        get_current_user,
        scopes=["transactions"],
    ),
    session: Session = Depends(get_db),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=400,
            detail="Ngày bắt đầu không được lớn hơn ngày kết thúc.",
        )

    statement = select(Transaction).where(
        Transaction.user_id == current_user.id
    )

    if date_from:
        statement = statement.where(
            Transaction.transaction_date >= date_from
        )

    if date_to:
        statement = statement.where(
            Transaction.transaction_date <= date_to
        )

    transactions = session.exec(statement).all()

    total_income = Decimal("0")
    total_expense = Decimal("0")

    for item in transactions:
        if item.transaction_type == "income":
            total_income += item.amount

        elif item.transaction_type == "expense":
            total_expense += item.amount

    balance = total_income - total_expense

    return {
        "total_income": total_income,
        "total_expense": total_expense,
        "balance": balance,
        "transaction_count": len(transactions),
        "income_count": sum(
            1 for item in transactions
            if item.transaction_type == "income"
        ),
        "expense_count": sum(
            1 for item in transactions
            if item.transaction_type == "expense"
        ),
    }


# =====================================================
# 23. KIỂM TRA API VÀ DATABASE
# =====================================================

@app.get("/", tags=["system"])
def home():
    return {
        "message": "Personal Expense Management API",
        "status": "running",
        "version": "3.0.0",
    }


@app.get("/health", tags=["system"])
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed.",
        )
