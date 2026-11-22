"""Xuất dữ liệu."""

from io import BytesIO

import pandas as pd
import streamlit as st

from ui.components import show_empty_state
from ui.helpers import (
    format_money,
    load_data,
    show_page_title,
    transaction_dataframe,
)
from ui.notifications import show_notification


def _build_csv_export(dataframe):
    return dataframe.to_csv(index=False).encode("utf-8-sig")


def _build_excel_export(dataframe):
    excel_buffer = BytesIO()

    with pd.ExcelWriter(
        excel_buffer,
        engine="openpyxl",
    ) as writer:
        dataframe.to_excel(
            writer,
            sheet_name="Giao dịch",
            index=False,
        )

        summary = pd.DataFrame([
            {
                "Chỉ tiêu": "Tổng thu nhập",
                "Số tiền": dataframe.loc[
                    dataframe["Loại"] == "Thu nhập",
                    "Số tiền",
                ].sum(),
            },
            {
                "Chỉ tiêu": "Tổng chi tiêu",
                "Số tiền": dataframe.loc[
                    dataframe["Loại"] == "Chi tiêu",
                    "Số tiền",
                ].sum(),
            },
        ])
        summary.to_excel(
            writer,
            sheet_name="Tổng quan",
            index=False,
        )

    return excel_buffer.getvalue()


def show_export():
    show_page_title(
        "Xuất dữ liệu",
        "Tải xuống dữ liệu giao dịch để lưu trữ và báo cáo.",
    )

    transactions, categories = load_data()

    if not transactions:
        show_empty_state(
            "Chưa có dữ liệu để xuất",
            "Thêm giao dịch trước khi tạo tệp CSV hoặc Excel.",
            icon="DownloadOutlined",
        )
        return

    df = transaction_dataframe(transactions, categories)

    income = df.loc[
        df["Loại"] == "Thu nhập",
        "Số tiền",
    ].sum()
    expense = df.loc[
        df["Loại"] == "Chi tiêu",
        "Số tiền",
    ].sum()
    summary_cols = st.columns(3)
    summary_cols[0].metric("Số giao dịch", f"{len(df):,}")
    summary_cols[1].metric("Tổng thu nhập", format_money(income))
    summary_cols[2].metric("Tổng chi tiêu", format_money(expense))

    st.subheader("Xem trước dữ liệu")
    st.dataframe(
        df,
        width="stretch",
        hide_index=True,
    )

    st.divider()
    col1, col2 = st.columns(2)
    csv_data = _build_csv_export(df)

    try:
        excel_data = _build_excel_export(df)
    except Exception as error:
        excel_data = None
        excel_error = error
    else:
        excel_error = None

    with col1:
        with st.container(border=True):
            st.subheader("Tệp CSV")
            st.caption(
                "Định dạng gọn nhẹ, phù hợp để mở bằng bảng tính."
            )
            csv_downloaded = st.download_button(
                label="Tải xuống CSV",
                data=csv_data,
                file_name="giao_dich_ca_nhan.csv",
                mime="text/csv",
                width="stretch",
            )
            if csv_downloaded:
                show_notification(
                    "success",
                    "File CSV đã sẵn sàng để tải xuống.",
                )

    with col2:
        if excel_error:
            st.error(f"Không thể tạo file Excel: {excel_error}")
        else:
            with st.container(border=True):
                st.subheader("Báo cáo Excel")
                st.caption(
                    "Bao gồm giao dịch và bảng tổng hợp thu chi."
                )
                excel_downloaded = st.download_button(
                    label="Tải xuống Excel",
                    data=excel_data,
                    file_name="bao_cao_chi_tieu.xlsx",
                    mime=(
                        "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet"
                    ),
                    width="stretch",
                )
                if excel_downloaded:
                    show_notification(
                        "success",
                        "File Excel đã sẵn sàng để tải xuống.",
                    )
