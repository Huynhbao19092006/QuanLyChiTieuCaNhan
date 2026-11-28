"""Hàm hỗ trợ: định dạng, chuyển đổi dữ liệu API, tải dữ liệu, biểu đồ."""

import html
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from api_client import (
    get_categories_api,
    get_transactions_api,
)


def format_money(value):
    """Định dạng tiền Việt Nam."""
    try:
        return f"{float(value):,.0f} đ"
    except (ValueError, TypeError, InvalidOperation):
        return "0 đ"


def get_user_value(field):
    """Lấy thông tin người dùng."""
    user = st.session_state.get("user")

    if user is None:
        return None

    if isinstance(user, dict):
        return user.get(field)

    return getattr(user, field, None)


def get_user_id():
    return get_user_value("id")


def parse_api_date(value):
    """Chuyển ngày từ API thành datetime.date."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    value = str(value)

    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        ).date()
    except ValueError:
        return date.fromisoformat(value[:10])


def normalize_transaction_type(value):
    """Chuẩn hóa loại giao dịch/danh mục về income hoặc expense."""
    normalized = str(value).strip().casefold()
    aliases = {
        "income": "income",
        "thu nhập": "income",
        "thu nhap": "income",
        "expense": "expense",
        "chi tiêu": "expense",
        "chi tieu": "expense",
    }
    return aliases.get(normalized)


def convert_category(item):
    """Chuyển dữ liệu danh mục API thành object."""
    category_type = normalize_transaction_type(
        item["category_type"]
    )
    if category_type is None:
        raise ValueError(
            f"Loại danh mục không hợp lệ: {item['category_type']}"
        )

    return SimpleNamespace(
        id=int(item["id"]),
        name=str(item["name"]),
        category_type=category_type,
    )


def convert_transaction(item):
    """Chuyển dữ liệu giao dịch API thành object."""
    transaction_type = normalize_transaction_type(
        item["transaction_type"]
    )
    if transaction_type is None:
        raise ValueError(
            f"Loại giao dịch không hợp lệ: {item['transaction_type']}"
        )

    return SimpleNamespace(
        id=int(item["id"]),
        category_id=int(item["category_id"]),
        transaction_type=transaction_type,
        amount=Decimal(str(item["amount"])),
        description=item.get("description") or "",
        transaction_date=parse_api_date(item["transaction_date"]),
    )


def get_api_error(result):
    """Lấy thông báo lỗi từ API."""
    if isinstance(result, dict):
        return result.get("detail", str(result))

    return str(result)


def load_data():
    """
    Lấy giao dịch và danh mục thông qua FastAPI.
    Không truy cập SQLite trực tiếp từ Streamlit.
    """
    if not st.session_state.get("access_token"):
        return [], []

    skeleton_placeholder = None
    user_id = get_user_id()
    if (
        user_id is not None
        and st.session_state.get("_data_skeleton_user_id") != user_id
    ):
        st.session_state["_data_skeleton_user_id"] = user_id
        skeleton_placeholder = st.empty()
        skeleton_placeholder.markdown(
            """
            <div class="data-loading-skeleton" aria-hidden="true">
                <div class="skeleton-grid">
                    <div class="skeleton-shimmer skeleton-card"></div>
                    <div class="skeleton-shimmer skeleton-card"></div>
                    <div class="skeleton-shimmer skeleton-card"></div>
                    <div class="skeleton-shimmer skeleton-card"></div>
                </div>
                <div class="skeleton-shimmer skeleton-panel"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    try:
        raw_transactions = get_transactions_api()
        raw_categories = get_categories_api()
    finally:
        if skeleton_placeholder is not None:
            skeleton_placeholder.empty()

    transaction_error = None
    category_error = None

    if raw_transactions is None:
        transaction_error = (
            "Không thể tải giao dịch từ API. "
            "Vui lòng kiểm tra kết nối và đăng nhập lại nếu cần."
        )
        transactions = []
    else:
        try:
            transactions = [
                convert_transaction(item)
                for item in raw_transactions
            ]
        except (KeyError, TypeError, ValueError, InvalidOperation) as error:
            transaction_error = f"Dữ liệu giao dịch không hợp lệ: {error}"
            transactions = []

    if raw_categories is None:
        category_error = (
            "Không thể tải danh mục từ API. "
            "Không thể xác định danh mục phù hợp cho giao dịch."
        )
        categories = []
    else:
        try:
            categories = [
                convert_category(item)
                for item in raw_categories
            ]
        except (KeyError, TypeError, ValueError, InvalidOperation) as error:
            category_error = f"Dữ liệu danh mục không hợp lệ: {error}"
            categories = []

    st.session_state["transactions"] = transactions
    st.session_state["categories"] = categories
    st.session_state["category_counts"] = {
        "income": sum(
            item.category_type == "income"
            for item in categories
        ),
        "expense": sum(
            item.category_type == "expense"
            for item in categories
        ),
    }
    st.session_state["transaction_load_error"] = transaction_error
    st.session_state["category_load_error"] = category_error

    if transaction_error:
        st.error(transaction_error)
    if category_error:
        st.error(category_error)

    return transactions, categories


def category_name(category_id, categories):
    """Tìm tên danh mục theo ID."""
    for category in categories:
        if category.id == category_id:
            return category.name

    return "Không xác định"


def category_visual(name, category_type):
    """Return a display icon and accent color without changing stored data."""
    normalized_name = str(name).strip().casefold()
    # (từ khóa, tên icon Lucide trong ui/icons.py, màu nhấn)
    visual_rules = [
        (("ăn", "food", "cafe", "cà phê", "nhà hàng", "chợ"), "utensils", "#0e5c4f"),
        (("xe", "xăng", "di chuyển", "transport", "grab"), "motorbike", "#0e5c4f"),
        (("mua sắm", "shopping", "quần áo"), "shopping-bag", "#0e5c4f"),
        (("nhà", "hóa đơn", "điện", "nước", "phòng"), "house", "#0e5c4f"),
        (("sức khỏe", "y tế", "health", "thuốc"), "heart-pulse", "#0e5c4f"),
        (("giải trí", "du lịch", "entertainment", "phim"), "gamepad-2", "#0e5c4f"),
        (("học bổng", "scholarship"), "graduation-cap", "#0e5c4f"),
        (("học", "sách", "khóa học", "education"), "book-open", "#0e5c4f"),
        (("lương", "salary"), "briefcase-business", "#0e5c4f"),
        (("làm thêm", "freelance", "part-time"), "laptop", "#0e5c4f"),
        (("thưởng", "bonus", "được cho", "quà"), "gift", "#0e5c4f"),
    ]

    for keywords, icon, color in visual_rules:
        if any(keyword in normalized_name for keyword in keywords):
            return icon, color

    if category_type == "income":
        return "wallet", "#0e5c4f"
    return "receipt", "#0e5c4f"


def category_label(category):
    """Nhãn hiển thị có ID để phân biệt danh mục trùng tên."""
    category_type_label = (
        "Thu nhập"
        if category.category_type == "income"
        else "Chi tiêu"
    )
    return (
        f"{category.name} · {category_type_label} "
        f"(#{category.id})"
    )


def category_lookup_by_id_and_type(categories):
    """Lập ánh xạ danh mục theo cả ID và loại."""
    return {
        (category.id, category.category_type): category
        for category in categories
    }


def get_category_options(categories, transaction_type=None):
    """Lọc danh mục theo loại giao dịch."""
    if transaction_type is None:
        return categories

    return [
        category
        for category in categories
        if normalize_transaction_type(category.category_type)
        == transaction_type
    ]


def filter_transactions_by_type(transactions, transaction_type):
    """Lọc giao dịch theo loại chuẩn hóa từ API."""
    if transaction_type not in ("income", "expense"):
        raise ValueError("Loại giao dịch không hợp lệ.")

    return [
        item
        for item in transactions
        if normalize_transaction_type(item.transaction_type)
        == transaction_type
    ]


def transaction_dataframe(transactions, categories):
    """Chuyển giao dịch thành DataFrame."""
    rows = []

    for item in transactions:
        rows.append({
            "Ngày": item.transaction_date,
            "Loại": (
                "Thu nhập"
                if item.transaction_type == "income"
                else "Chi tiêu"
            ),
            "Danh mục": category_name(item.category_id, categories),
            "Số tiền": float(item.amount),
            "Mô tả": item.description or "",
        })

    return pd.DataFrame(
        rows,
        columns=["Ngày", "Loại", "Danh mục", "Số tiền", "Mô tả"],
    )


def budget_usage_rows(budgets, transactions, year, month):
    """Combine monthly budgets with matching expense totals."""
    spent_by_category = {}

    for transaction in transactions:
        transaction_date = transaction.transaction_date
        if (
            transaction.transaction_type == "expense"
            and transaction_date.year == year
            and transaction_date.month == month
        ):
            spent_by_category[transaction.category_id] = (
                spent_by_category.get(
                    transaction.category_id,
                    Decimal("0"),
                )
                + transaction.amount
            )

    rows = []
    for budget in budgets:
        amount = Decimal(str(budget["amount"]))
        spent = spent_by_category.get(
            budget["category_id"],
            Decimal("0"),
        )
        rows.append({
            "id": budget["id"],
            "category_id": budget["category_id"],
            "category_name": budget["category_name"],
            "amount": amount,
            "spent": spent,
            "remaining": amount - spent,
            "percentage": (
                float(spent / amount * 100)
                if amount > 0
                else 0
            ),
        })

    return rows


def _monthly_cashflow_totals(
    transactions,
    categories,
    year=None,
    month=None,
    month_count=6,
):
    df = transaction_dataframe(transactions, categories)
    df["Ngày"] = pd.to_datetime(df["Ngày"], errors="coerce")
    df = df.dropna(subset=["Ngày"])

    if df.empty:
        return None

    latest_data_period = df["Ngày"].dt.to_period("M").max()
    selected_period = (
        pd.Period(year=year, month=month, freq="M")
        if year is not None and month is not None
        else latest_data_period
    )
    end_period = min(selected_period, latest_data_period)
    periods = pd.period_range(
        end=end_period,
        periods=month_count,
        freq="M",
    )
    df["Tháng"] = df["Ngày"].dt.to_period("M")
    df = df[df["Tháng"].isin(periods)]
    if df.empty:
        return None

    monthly = (
        df.pivot_table(
            index="Tháng",
            columns="Loại",
            values="Số tiền",
            aggfunc="sum",
            fill_value=0,
        )
        .reindex(index=periods, fill_value=0)
        .reindex(columns=["Thu nhập", "Chi tiêu"], fill_value=0)
    )
    labels = [period.strftime("%m/%Y") for period in periods]
    return monthly, labels


def _cashflow_figure_layout(figure, height, title):
    figure.update_layout(
        title={"text": title, "x": 0.02, "xanchor": "left"},
        height=height,
        margin={"l": 16, "r": 16, "t": 56, "b": 16},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#374151"},
        transition={"duration": 620, "easing": "cubic-in-out"},
        hoverlabel={
            "bgcolor": "rgba(248, 250, 255, .98)",
            "bordercolor": "rgba(139, 92, 246, .5)",
            "font": {"color": "#374151"},
        },
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "x": 0,
        },
        hovermode="x unified",
    )
    figure.update_xaxes(
        showgrid=False,
        linecolor="#e5e7eb",
        tickfont={"color": "#6b7280"},
    )
    figure.update_yaxes(
        gridcolor="#e5e7eb",
        zerolinecolor="#d1d5db",
        tickformat=",.0f",
        tickfont={"color": "#6b7280"},
        title_text="VNĐ",
    )
    return figure


def build_monthly_cashflow_chart(
    transactions,
    categories,
    year=None,
    month=None,
):
    """Build an interactive line chart for the latest six months."""
    monthly_data = _monthly_cashflow_totals(
        transactions,
        categories,
        year,
        month,
    )
    if monthly_data is None:
        return None

    monthly, labels = monthly_data
    figure = go.Figure()
    series = [
        ("Thu nhập", "#15803d", "rgba(21, 128, 61, .10)"),
        ("Chi tiêu", "#dc2626", "rgba(220, 38, 38, .10)"),
    ]
    for label, color, fill_color in series:
        figure.add_trace(go.Scatter(
            x=labels,
            y=monthly[label].astype(float).tolist(),
            name=label,
            mode="lines+markers",
            line={"color": color, "width": 3, "shape": "spline"},
            fill="tozeroy",
            fillcolor=fill_color,
            marker={"size": 7, "line": {"color": "#ffffff", "width": 2}},
            hovertemplate=(
                "%{x}<br>%{y:,.0f} đ<extra>" + label + "</extra>"
            ),
        ))

    return _cashflow_figure_layout(
        figure,
        height=330,
        title="Xu hướng thu nhập và chi tiêu",
    )


def build_monthly_comparison_chart(
    transactions,
    categories,
    year=None,
    month=None,
):
    """Build an interactive grouped bar chart for monthly totals."""
    monthly_data = _monthly_cashflow_totals(
        transactions,
        categories,
        year,
        month,
    )
    if monthly_data is None:
        return None

    monthly, labels = monthly_data
    figure = go.Figure()
    for label, color in (
        ("Thu nhập", "#15803d"),
        ("Chi tiêu", "#dc2626"),
    ):
        figure.add_trace(go.Bar(
            x=labels,
            y=monthly[label].astype(float).tolist(),
            name=label,
            marker={"color": color, "cornerradius": 7},
            hovertemplate=(
                "%{x}<br>%{y:,.0f} đ<extra>" + label + "</extra>"
            ),
        ))

    figure.update_layout(barmode="group")
    return _cashflow_figure_layout(
        figure,
        height=310,
        title="So sánh thu nhập và chi tiêu theo tháng",
    )


def build_expense_category_chart(
    transactions,
    categories,
    year,
    month,
):
    """Build a monthly donut chart grouped by expense category."""
    totals = {}

    for transaction in transactions:
        transaction_date = transaction.transaction_date
        if (
            transaction.transaction_type != "expense"
            or transaction_date.year != year
            or transaction_date.month != month
        ):
            continue

        name = category_name(transaction.category_id, categories)
        totals[name] = totals.get(name, Decimal("0")) + transaction.amount

    if not totals:
        return None

    chart_data = pd.DataFrame([
        {
            "Danh mục": name,
            "Số tiền": float(amount),
        }
        for name, amount in sorted(
            totals.items(),
            key=lambda item: item[1],
            reverse=True,
        )
    ])
    palette = [
        "#0e5c4f",
        "#38bdf8",
        "#a78bfa",
        "#6366f1",
        "#fbbf24",
        "#c4b5fd",
        "#0ea5e9",
        "#fde68a",
    ]
    figure = go.Figure(go.Pie(
        labels=chart_data["Danh mục"],
        values=chart_data["Số tiền"],
        hole=0.66,
        sort=False,
        textinfo="percent",
        textposition="inside",
        textfont={"color": "#172033", "size": 12},
        marker={
            "colors": [
                palette[index % len(palette)]
                for index in range(len(chart_data))
            ],
            "line": {"color": "#ffffff", "width": 3},
        },
        hovertemplate=(
            "%{label}<br>%{value:,.0f} đ"
            "<br>%{percent}<extra></extra>"
        ),
    ))
    figure.update_layout(
        title={
            "text": f"Cơ cấu chi tiêu · {month:02d}/{year}",
            "x": 0.02,
            "xanchor": "left",
        },
        height=360,
        margin={"l": 8, "r": 8, "t": 58, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#374151"},
        transition={"duration": 620, "easing": "cubic-in-out"},
        hoverlabel={
            "bgcolor": "rgba(248, 250, 255, .98)",
            "bordercolor": "rgba(139, 92, 246, .5)",
            "font": {"color": "#374151"},
        },
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.02,
            "x": 0.5,
            "xanchor": "center",
        },
        uniformtext={"minsize": 10, "mode": "hide"},
        annotations=[{
            "text": (
                f"<b>{chart_data['Số tiền'].sum():,.0f} đ</b>"
                "<br><span style='font-size:11px'>Đã chi</span>"
            ),
            "x": 0.5,
            "y": 0.5,
            "showarrow": False,
            "font": {"color": "#29231f", "size": 15},
        }],
    )
    return figure


def parse_amount(value):
    """Kiểm tra số tiền hợp lệ."""
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("Số tiền không hợp lệ.")

    if not amount.is_finite():
        raise ValueError("Số tiền không hợp lệ.")

    if amount <= 0:
        raise ValueError("Số tiền phải lớn hơn 0.")

    return amount


def show_page_title(title, description):
    safe_title = html.escape(str(title))
    safe_description = html.escape(str(description))
    st.markdown(
        f"""
        <header class="page-heading">
            <div class="page-heading-copy">
                <span class="page-eyebrow">QUẢN LÝ TÀI CHÍNH</span>
                <h1>{safe_title}</h1>
                <p>{safe_description}</p>
            </div>
        </header>
        """,
        unsafe_allow_html=True,
    )
