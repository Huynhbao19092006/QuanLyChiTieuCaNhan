"""Thống kê và phân tích."""

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui

from ui.helpers import (
    load_data,
    show_page_title,
    transaction_dataframe,
)
from ui.shadcn import empty, millions, money, palette, records_table, tone


CHART_COLORS = {
    "Thu nhập": "#15803d",
    "Chi tiêu": "#dc2626",
}

def _group_cashflow_by_period(filtered_df, period):
    chart_df = filtered_df[
        ["Ngày", "Loại", "Số tiền"]
    ].sort_values("Ngày").copy()
    if period == "Ngày":
        chart_df["Kỳ"] = chart_df["Ngày"].dt.strftime("%d/%m/%Y")
    elif period == "Tuần":
        chart_df["Kỳ"] = chart_df["Ngày"].dt.to_period("W").apply(
            lambda value: value.start_time.strftime("%d/%m/%Y")
        )
    else:
        chart_df["Kỳ"] = chart_df["Ngày"].dt.to_period("M").apply(
            lambda value: value.strftime("%m/%Y")
        )

    order = chart_df["Kỳ"].drop_duplicates().tolist()
    totals = chart_df.pivot_table(
        index="Kỳ",
        columns="Loại",
        values="Số tiền",
        aggfunc="sum",
        fill_value=0,
    )
    totals = totals.reindex(
        index=order,
        columns=list(CHART_COLORS),
        fill_value=0,
    )
    return totals, order


def show_statistics():
    show_page_title(
        "Thống kê và phân tích",
        "Phân tích thu nhập, chi tiêu theo thời gian và danh mục.",
    )

    transactions, categories = load_data()
    if not transactions:
        empty(
            "Chưa có dữ liệu thống kê",
            "Thêm giao dịch để xem biểu đồ và phân tích tài chính.",
            key="stat_empty",
        )
        return

    # 1. Chuẩn hóa dữ liệu bằng pandas
    df = transaction_dataframe(transactions, categories)
    df["Ngày"] = pd.to_datetime(df["Ngày"], errors="coerce")
    df = df.dropna(subset=["Ngày"])
    if df.empty:
        st.warning("Không có dữ liệu ngày hợp lệ để thống kê.")
        return

    # 2. Bộ lọc thời gian
    date_cols = st.columns([1, 1, 1.3])
    with date_cols[0]:
        start_date = st.date_input(
            "Từ ngày",
            format="DD/MM/YYYY",
            value=df["Ngày"].min().date(),
            key="statistics_start_date",
        )
    with date_cols[1]:
        end_date = st.date_input(
            "Đến ngày",
            format="DD/MM/YYYY",
            value=df["Ngày"].max().date(),
            key="statistics_end_date",
        )
    with date_cols[2]:
        st.markdown('<p class="field-label">Gom nhóm theo</p>', unsafe_allow_html=True)
        period = ui.tabs(["Ngày", "Tuần", "Tháng"], value="Tháng", key="statistics_period")

    if start_date > end_date:
        st.error("Ngày bắt đầu không được lớn hơn ngày kết thúc.")
        return

    filtered_df = df[
        (df["Ngày"].dt.date >= start_date)
        & (df["Ngày"].dt.date <= end_date)
    ].copy()
    if filtered_df.empty:
        empty(
            "Không có giao dịch trong khoảng này",
            "Hãy chọn khoảng thời gian khác.",
            key="stat_range_empty",
        )
        return

    # 3. Chỉ số tổng hợp
    income = filtered_df.loc[filtered_df["Loại"] == "Thu nhập", "Số tiền"].sum()
    expense = filtered_df.loc[filtered_df["Loại"] == "Chi tiêu", "Số tiền"].sum()
    balance = income - expense
    ratio = expense / income * 100 if income > 0 else None

    metric_cols = st.columns(4)
    with metric_cols[0]:
        ui.metric_card("Tổng thu nhập", money(income),
                       description=f"{(filtered_df['Loại'] == 'Thu nhập').sum()} khoản thu", key="stat_m_income")
    with metric_cols[1]:
        ui.metric_card("Tổng chi tiêu", money(expense),
                       description=f"{(filtered_df['Loại'] == 'Chi tiêu').sum()} khoản chi", key="stat_m_expense")
    with metric_cols[2]:
        ui.metric_card("Chênh lệch thu – chi", money(balance),
                       description="Dương là đang tiết kiệm được", key="stat_m_balance")
    with metric_cols[3]:
        ui.metric_card("Tỷ lệ chi / thu", f"{ratio:.1f}%" if ratio is not None else "—",
                       description="Nên giữ dưới 80%", key="stat_m_ratio")

    # 4. Biểu đồ dòng tiền theo kỳ
    totals, order = _group_cashflow_by_period(filtered_df, period)
    flow_df = pd.DataFrame({
        "Kỳ": order,
        "Thu nhập": [millions(v) for v in totals["Thu nhập"]],
        "Chi tiêu": [millions(v) for v in totals["Chi tiêu"]],
    })
    balance_df = pd.DataFrame({
        "Kỳ": order,
        "Số dư tích lũy": [millions(v) for v in (totals["Thu nhập"] - totals["Chi tiêu"]).cumsum()],
    })

    chart_cols = st.columns([1.4, 1], gap="medium")
    with chart_cols[0], palette("cashflow", "stat"):
        ui.bar_chart(
            flow_df,
            x="Kỳ",
            y={"Thu nhập": "Thu nhập", "Chi tiêu": "Chi tiêu"},
            title=f"Dòng tiền theo {period.lower()}",
            description="Đơn vị: triệu đồng",
            key="stat_flow",
        )
    with chart_cols[1], palette("trend", "stat"):
        ui.area_chart(
            balance_df,
            x="Kỳ",
            y={"Số dư tích lũy": "Số dư tích lũy"},
            title="Số dư tích lũy",
            description="Thu trừ chi, cộng dồn theo thời gian (triệu đồng)",
            key="stat_balance",
        )

    # 5. Chi tiêu theo danh mục + nhận xét
    expense_df = filtered_df[filtered_df["Loại"] == "Chi tiêu"]
    by_category = (
        expense_df.groupby("Danh mục")["Số tiền"].sum().sort_values(ascending=False)
    )

    cat_cols = st.columns([1.4, 1], gap="medium")
    with cat_cols[0]:
        if by_category.empty:
            empty("Chưa có khoản chi", "Không có chi tiêu trong khoảng này.", key="stat_cat_empty")
        else:
            with palette("category", "stat"):
                ui.bar_chart(
                    pd.DataFrame({
                        "Danh mục": by_category.index,
                        "Chi tiêu": [millions(v) for v in by_category.values],
                    }),
                    x="Danh mục",
                    y={"Chi tiêu": "Chi tiêu"},
                    title="Chi tiêu theo danh mục",
                    description="Đơn vị: triệu đồng",
                    key="stat_by_cat",
                )
    with cat_cols[1], st.container(border=True, key="card-stat-insight"):
        st.markdown('<div class="section-head"><h3>Nhận xét tài chính</h3>'
                    '<p>Tự động sinh từ dữ liệu đã lọc</p></div>', unsafe_allow_html=True)
        if ratio is None:
            empty("Chưa có thu nhập",
                  "Không có thu nhập trong khoảng này nên chưa đánh giá được tỷ lệ chi tiêu.",
                  key="stat_no_income")
        else:
            if ratio > 100:
                level, title, text = "danger", "Chi tiêu vượt thu nhập", "Hãy xem lại các khoản chưa cần thiết."
            elif ratio >= 80:
                level, title, text = "warning", "Chi tiêu chiếm phần lớn thu nhập", "Nên kiểm soát các khoản chi lớn."
            else:
                level, title, text = "success", "Tài chính đang lành mạnh", "Có thể dành phần chênh lệch cho tiết kiệm."
            with tone(level, "stat_ratio"):
                ui.progress(min(ratio, 100), label=f"Tỷ lệ chi trên thu: {ratio:.1f}%", key="stat_ratio_bar")
            ui.alert(title, text, variant="destructive" if level == "danger" else "default", key="stat_alert")
        if not by_category.empty:
            top_name, top_value = by_category.index[0], by_category.iloc[0]
            ui.alert(
                f"Chi nhiều nhất: {top_name}",
                f"{money(top_value)} — chiếm {top_value / expense * 100:.1f}% tổng chi.",
                key="stat_top",
            )
            months = max(1, len(filtered_df["Ngày"].dt.to_period("M").unique()))
            ui.alert(
                "Chi trung bình mỗi tháng",
                f"{money(expense / months)} trong {months} tháng đã chọn.",
                key="stat_avg",
            )

    # 6. Bảng số liệu theo tháng
    monthly = filtered_df.copy()
    monthly["Tháng"] = monthly["Ngày"].dt.to_period("M")
    monthly_totals = monthly.pivot_table(
        index="Tháng",
        columns="Loại",
        values="Số tiền",
        aggfunc="sum",
        fill_value=0,
    ).reindex(columns=["Thu nhập", "Chi tiêu"], fill_value=0)
    monthly_totals["Chênh lệch"] = monthly_totals["Thu nhập"] - monthly_totals["Chi tiêu"]

    with st.container(border=True, key="card-stat-table"):
        st.markdown('<div class="section-head"><h3>Số liệu thu chi từng tháng</h3></div>',
                    unsafe_allow_html=True)
        records_table(
            [
                {
                    "month": f"{p.month:02d}/{p.year}",
                    "income": money(row["Thu nhập"]),
                    "expense": money(row["Chi tiêu"]),
                    "diff": money(row["Chênh lệch"]),
                    "rate": (
                        f"{(row['Thu nhập'] - row['Chi tiêu']) / row['Thu nhập'] * 100:.0f}%"
                        if row["Thu nhập"] else "—"
                    ),
                }
                for p, row in monthly_totals.iterrows()
            ],
            [("month", "Tháng", "left"), ("income", "Thu nhập", "right"),
             ("expense", "Chi tiêu", "right"), ("diff", "Chênh lệch", "right"),
             ("rate", "Tỷ lệ tiết kiệm", "right")],
            key="stat_monthly_table",
        )
