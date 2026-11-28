"""Xuất dữ liệu."""

from io import BytesIO
import os

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from ui.helpers import (
    load_data,
    show_page_title,
    transaction_dataframe,
)
from ui.notifications import show_notification
from ui.icons import icon
from ui.shadcn import empty, money, records_table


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


def _register_pdf_font():
    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    font_path = next(
        (path for path in font_candidates if os.path.exists(path)),
        None,
    )
    if font_path:
        pdfmetrics.registerFont(TTFont("VnSans", font_path))
        return "VnSans"
    return "Helvetica"


def _build_pdf_export(dataframe):
    pdf_buffer = BytesIO()
    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=landscape(A4),
        rightMargin=24,
        leftMargin=24,
        topMargin=24,
        bottomMargin=24,
    )
    font_name = _register_pdf_font()
    styles = getSampleStyleSheet()
    styles["Title"].fontName = font_name
    styles["Normal"].fontName = font_name

    income = dataframe.loc[
        dataframe["Loại"] == "Thu nhập",
        "Số tiền",
    ].sum()
    expense = dataframe.loc[
        dataframe["Loại"] == "Chi tiêu",
        "Số tiền",
    ].sum()

    elements = [
        Paragraph("BÁO CÁO CHI TIÊU CÁ NHÂN", styles["Title"]),
        Spacer(1, 12),
        Paragraph(
            f"Tổng thu nhập: {money(income)}  |  "
            f"Tổng chi tiêu: {money(expense)}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    table_data = [["Ngày", "Loại", "Danh mục", "Số tiền", "Mô tả"]]
    for _, row in dataframe.sort_values("Ngày", ascending=False).head(100).iterrows():
        table_data.append([
            row["Ngày"].strftime("%d/%m/%Y"),
            str(row["Loại"]),
            str(row["Danh mục"]),
            money(row["Số tiền"]),
            str(row["Mô tả"] or "—"),
        ])

    table = Table(table_data, repeatRows=1, colWidths=[70, 75, 130, 110, 300])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#f8fafc"),
        ]),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
    ]))
    elements.append(table)
    document.build(elements)
    return pdf_buffer.getvalue()


def show_export():
    show_page_title(
        "Xuất dữ liệu",
        "Tải xuống dữ liệu giao dịch để lưu trữ và báo cáo.",
    )

    transactions, categories = load_data()

    if not transactions:
        empty(
            "Chưa có dữ liệu để xuất",
            "Thêm giao dịch trước khi tạo tệp CSV hoặc Excel.",
            key="export_empty",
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
    with summary_cols[0]:
        ui.metric_card("Số giao dịch", f"{len(df):,}".replace(",", "."),
                       description=f"Từ {df['Ngày'].min():%d/%m/%Y} đến {df['Ngày'].max():%d/%m/%Y}",
                       key="exp_m_count")
    with summary_cols[1]:
        ui.metric_card("Tổng thu nhập", money(income), description="Sẽ có trong báo cáo", key="exp_m_income")
    with summary_cols[2]:
        ui.metric_card("Tổng chi tiêu", money(expense), description="Sẽ có trong báo cáo", key="exp_m_expense")

    col1, col2, col3 = st.columns(3, gap="medium")
    csv_data = _build_csv_export(df)

    try:
        excel_data = _build_excel_export(df)
    except Exception as error:
        excel_data = None
        excel_error = error
    else:
        excel_error = None

    try:
        pdf_data = _build_pdf_export(df)
    except Exception as error:
        pdf_data = None
        pdf_error = error
    else:
        pdf_error = None

    with col1:
        with st.container(border=True, key="card-exp-csv"):
            st.markdown('<div class="export-option"><span class="export-icon">' + icon('file-text', 22) + '</span><div>'
                        '<h3>Tệp CSV</h3><p>Gọn nhẹ, mở được bằng Excel/Google Sheets '
                        'và nhập lại vào ứng dụng.</p></div></div>', unsafe_allow_html=True)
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
            with st.container(border=True, key="card-exp-xlsx"):
                st.markdown('<div class="export-option"><span class="export-icon export-icon--green">' + icon('file-spreadsheet', 22) + '</span><div>'
                            '<h3>Báo cáo Excel</h3><p>Gồm 2 sheet: danh sách giao dịch và '
                            'bảng tổng hợp thu – chi.</p></div></div>', unsafe_allow_html=True)
                excel_downloaded = st.download_button(
                    label="Tải xuống Excel",
                    type="primary",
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

    with col3:
        if pdf_error:
                st.error(f"Không thể tạo file PDF: {pdf_error}")
        else:
                with st.container(border=True, key="card-exp-pdf"):
                    st.markdown(
                        '<div class="export-option"><span class="export-icon">'
                        + icon("file-text", 22)
                        + "</span><div><h3>Báo cáo PDF</h3>"
                        "<p>Xuất tối đa 100 giao dịch mới nhất kèm tổng thu – chi.</p>"
                        "</div></div>",
                        unsafe_allow_html=True,
                    )
                    pdf_downloaded = st.download_button(
                        label="Tải xuống PDF",
                        type="primary",
                        data=pdf_data,
                        file_name="bao_cao_chi_tieu.pdf",
                        mime="application/pdf",
                        width="stretch",
                    )
                    if pdf_downloaded:
                        show_notification(
                            "success",
                            "File PDF đã sẵn sàng để tải xuống.",
                        )

    with st.container(border=True, key="card-exp-preview"):
        st.markdown('<div class="section-head"><h3>Xem trước dữ liệu</h3>'
                    f'<p>{len(df)} dòng, đúng các cột sẽ được xuất</p></div>',
                    unsafe_allow_html=True)
        preview = df.sort_values("Ngày", ascending=False)
        records_table(
            [
                {
                    "date": row["Ngày"].strftime("%d/%m/%Y"),
                    "type": row["Loại"],
                    "cat": row["Danh mục"],
                    "amount": money(row["Số tiền"]),
                    "desc": row["Mô tả"] or "—",
                }
                for _, row in preview.iterrows()
            ],
            [("date", "Ngày", "left"), ("type", "Loại", "left"), ("cat", "Danh mục", "left"),
             ("desc", "Mô tả", "left"), ("amount", "Số tiền", "right")],
            key="exp_preview",
            max_height=420,
        )
