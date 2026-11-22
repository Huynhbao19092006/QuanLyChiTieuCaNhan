"""Thống kê và phân tích."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit_antd_components as sac

from ui.components import show_empty_state
from ui.helpers import (
    format_money,
    load_data,
    show_page_title,
    transaction_dataframe,
)


CHART_COLORS = {
    "Thu nhập": "#39a77b",
    "Chi tiêu": "#df527f",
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


def _build_cashflow_chart(filtered_df, period):
    totals, order = _group_cashflow_by_period(filtered_df, period)

    figure = go.Figure()
    for label, color in CHART_COLORS.items():
        figure.add_trace(go.Bar(
            x=order,
            y=totals[label],
            name=label,
            marker={"color": color, "cornerradius": 7},
            hovertemplate=(
                "%{x}<br>%{y:,.0f} đ<extra>" + label + "</extra>"
            ),
        ))

    figure.update_layout(
        barmode="group",
        title={
            "text": f"Thu nhập và chi tiêu theo {period.lower()}",
            "x": 0.02,
            "xanchor": "left",
        },
        height=390,
        margin={"l": 16, "r": 16, "t": 58, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#514852"},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "x": 0,
        },
        hovermode="x unified",
    )
    figure.update_xaxes(
        categoryorder="array",
        categoryarray=order,
        showgrid=False,
        linecolor="#eee7eb",
    )
    figure.update_yaxes(
        title_text="VNĐ",
        tickformat=",.0f",
        gridcolor="#f0ebee",
        zerolinecolor="#e8e0e5",
    )
    return figure


def _build_cashflow_trend_chart(filtered_df, period):
    totals, order = _group_cashflow_by_period(filtered_df, period)
    figure = go.Figure()
    for label, color in CHART_COLORS.items():
        figure.add_trace(go.Scatter(
            x=order,
            y=totals[label],
            name=label,
            mode="lines+markers",
            line={"color": color, "width": 3, "shape": "spline"},
            marker={
                "size": 7,
                "line": {"color": "#ffffff", "width": 2},
            },
            hovertemplate=(
                "%{x}<br>%{y:,.0f} đ<extra>" + label + "</extra>"
            ),
        ))

    figure.update_layout(
        title={
            "text": f"Xu hướng thu chi theo {period.lower()}",
            "x": 0.02,
            "xanchor": "left",
        },
        height=360,
        margin={"l": 16, "r": 16, "t": 58, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#514852"},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "x": 0,
        },
        hovermode="x unified",
    )
    figure.update_xaxes(
        categoryorder="array",
        categoryarray=order,
        showgrid=False,
        linecolor="#eee7eb",
    )
    figure.update_yaxes(
        title_text="VNĐ",
        tickformat=",.0f",
        gridcolor="#f0ebee",
        zerolinecolor="#e8e0e5",
    )
    return figure


def _build_category_chart(expense_df):
    category_totals = (
        expense_df.groupby("Danh mục")["Số tiền"]
        .sum()
        .sort_values(ascending=False)
    )
    figure = go.Figure(go.Pie(
        labels=category_totals.index.tolist(),
        values=category_totals.values.tolist(),
        hole=0.62,
        sort=False,
        textinfo="percent",
        textposition="inside",
        textfont={"color": "#ffffff", "size": 12},
        marker={
            "colors": [
                "#df527f",
                "#f0bf5b",
                "#9a7bd1",
                "#55a8a0",
                "#ed8e63",
                "#79a9dc",
                "#c875a2",
                "#75b88b",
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
            "text": "Cơ cấu chi tiêu theo danh mục",
            "x": 0.02,
            "xanchor": "left",
        },
        height=390,
        margin={"l": 16, "r": 16, "t": 58, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#514852"},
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
                f"<b>{category_totals.sum():,.0f} đ</b>"
                "<br><span style='font-size:11px'>Đã chi</span>"
            ),
            "x": 0.5,
            "y": 0.5,
            "showarrow": False,
            "font": {"color": "#514852", "size": 15},
        }],
    )
    return figure


def show_statistics():
    show_page_title(
        "Thống kê và phân tích",
        "Phân tích thu nhập, chi tiêu theo thời gian và danh mục.",
    )

    transactions, categories = load_data()
    if not transactions:
        show_empty_state(
            "Chưa có dữ liệu thống kê",
            "Thêm giao dịch để xem biểu đồ và phân tích tài chính.",
            icon="BarChartOutlined",
        )
        return

    df = transaction_dataframe(transactions, categories)
    df["Ngày"] = pd.to_datetime(df["Ngày"], errors="coerce")
    df = df.dropna(subset=["Ngày"])
    if df.empty:
        st.warning("Không có dữ liệu ngày hợp lệ để thống kê.")
        return

    with st.container(border=True):
        st.subheader("Khoảng thời gian")
        date_cols = st.columns([1, 1, 1.1])
        with date_cols[0]:
            start_date = st.date_input(
                "Từ ngày",
                value=df["Ngày"].min().date(),
                key="statistics_start_date",
            )
        with date_cols[1]:
            end_date = st.date_input(
                "Đến ngày",
                value=df["Ngày"].max().date(),
                key="statistics_end_date",
            )
        with date_cols[2]:
            period = sac.segmented(
                ["Ngày", "Tuần", "Tháng"],
                index=2,
                label="Gom nhóm theo",
                size="sm",
                color="#df527f",
                use_container_width=True,
                key="statistics_period",
            )

    if start_date > end_date:
        st.error("Ngày bắt đầu không được lớn hơn ngày kết thúc.")
        return

    filtered_df = df[
        (df["Ngày"].dt.date >= start_date)
        & (df["Ngày"].dt.date <= end_date)
    ].copy()
    if filtered_df.empty:
        show_empty_state(
            "Không có giao dịch trong khoảng này",
            "Không có giao dịch trong khoảng thời gian này. "
            "Hãy chọn khoảng thời gian khác.",
            icon="FileSearchOutlined",
        )
        return

    income = filtered_df.loc[
        filtered_df["Loại"] == "Thu nhập",
        "Số tiền",
    ].sum()
    expense = filtered_df.loc[
        filtered_df["Loại"] == "Chi tiêu",
        "Số tiền",
    ].sum()
    balance = income - expense

    metric_cols = st.columns(3)
    metric_cols[0].metric("Tổng thu nhập", format_money(income))
    metric_cols[1].metric("Tổng chi tiêu", format_money(expense))
    metric_cols[2].metric("Chênh lệch thu - chi", format_money(balance))

    expense_df = filtered_df[filtered_df["Loại"] == "Chi tiêu"]
    trend_col, category_col = st.columns([1.45, 1])
    with trend_col:
        with st.container(border=True):
            st.plotly_chart(
                _build_cashflow_trend_chart(filtered_df, period),
                use_container_width=True,
                config={"displayModeBar": False},
            )
    with category_col:
        with st.container(border=True):
            if not expense_df.empty:
                st.plotly_chart(
                    _build_category_chart(expense_df),
                    use_container_width=True,
                    config={"displayModeBar": False},
                )
            else:
                st.info(
                    "Chưa có khoản chi tiêu nào trong thời gian này."
                )

    with st.container(border=True):
        st.plotly_chart(
            _build_cashflow_chart(filtered_df, period),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    with st.expander("Xem số liệu thu chi từng tháng"):
        monthly = filtered_df.copy()
        monthly["Tháng"] = monthly["Ngày"].dt.to_period("M")
        monthly_totals = monthly.pivot_table(
            index="Tháng",
            columns="Loại",
            values="Số tiền",
            aggfunc="sum",
            fill_value=0,
        ).reindex(columns=["Thu nhập", "Chi tiêu"], fill_value=0)
        monthly_totals["Chênh lệch"] = (
            monthly_totals["Thu nhập"] - monthly_totals["Chi tiêu"]
        )
        monthly_totals.index = [
            f"{period.month:02d}/{period.year}"
            for period in monthly_totals.index
        ]
        monthly_totals.index.name = "Tháng"
        monthly_totals = monthly_totals.rename(
            columns={
                "Thu nhập": "Tổng thu nhập (VNĐ)",
                "Chi tiêu": "Tổng chi tiêu (VNĐ)",
                "Chênh lệch": "Chênh lệch (VNĐ)",
            }
        )
        st.dataframe(
            monthly_totals.reset_index(),
            width="stretch",
            hide_index=True,
        )

    st.subheader("Nhận xét tài chính")
    with st.container(border=True):
        if income > 0:
            ratio = expense / income * 100
            st.metric(
                "Tỷ lệ chi tiêu trên thu nhập",
                f"{ratio:.1f}%",
            )
            st.progress(min(ratio / 100, 1.0))

            if ratio > 100:
                st.error(
                    "Chi tiêu đang vượt quá thu nhập "
                    "trong khoảng thời gian đã chọn."
                )
            elif ratio >= 80:
                st.warning(
                    "Chi tiêu đang chiếm phần lớn thu nhập. "
                    "Bạn nên cân nhắc kiểm soát các khoản chưa cần thiết."
                )
            else:
                st.success(
                    "Chi tiêu đang thấp hơn thu nhập. "
                    "Bạn có thể cân nhắc dành phần chênh lệch "
                    "cho tiết kiệm hoặc các mục tiêu tài chính."
                )
        else:
            st.info(
                "Không có thu nhập trong khoảng thời gian này "
                "nên chưa thể đánh giá tỷ lệ chi tiêu trên thu nhập."
            )
