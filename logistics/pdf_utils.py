from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


def _draw_wrapped_text(c, text, x, y, max_width, font_name="Helvetica", font_size=9, leading=12):
    c.setFont(font_name, font_size)
    lines = []
    for paragraph in str(text).splitlines():
        lines.extend(simpleSplit(paragraph, font_name, font_size, max_width) or [""])
    for line in lines:
        c.drawString(x, y, line)
        y -= leading
    return y


def generate_dispatch_pdf(dispatch):
    """
    Generates a single 1-page A4 PDF with a 24mm outer border:
      - Top Section: Archive Copy
      - Middle Open Space: Room for physical JRS Express waybill sticker
      - Bottom Foot: Dashed cut-off line directly above the FROM -> TO Mail Attachment sticker
    """
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    page_w, page_h = A4

    dt_str = dispatch.dispatch_datetime.strftime("%b %d, %Y %I:%M %p")

    pad = 24 * mm  # 24mm margin on all 4 sides
    full_inner_w = page_w - (2 * pad)
    text_max_w = full_inner_w - 12 * mm

    box_top = page_h - pad
    box_bottom = pad
    box_height = box_top - box_bottom

    # Outer Border framing the entire single page
    c.setStrokeColor(colors.black)
    c.setLineWidth(1.5)
    c.rect(pad, box_bottom, full_inner_w, box_height)

    # ==========================================================
    # TOP SECTION: ARCHIVE COPY
    # ==========================================================
    c.setFillColor(colors.HexColor("#0f172a"))
    c.rect(pad, box_top - 13 * mm, full_inner_w, 13 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(pad + 6 * mm, box_top - 8.5 * mm, f"DISPATCH ID: {dispatch.dispatch_code}")
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(page_w - pad - 6 * mm, box_top - 8.5 * mm, f"ARCHIVE COPY ({dispatch.courier_partner})")

    c.setFillColor(colors.black)
    wy = box_top - 21 * mm

    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(pad + 6 * mm, wy, "RECIPIENT:")
    wy -= 5.5 * mm
    wy = _draw_wrapped_text(
        c, dispatch.recipient_name_snapshot, pad + 6 * mm, wy, text_max_w, "Helvetica-Bold", 12, 15
    )
    if dispatch.recipient_contact_snapshot:
        wy = _draw_wrapped_text(
            c, f"Contact No.: {dispatch.recipient_contact_snapshot}", pad + 6 * mm, wy, text_max_w, "Helvetica-Bold", 10, 13
        )
    wy -= 1 * mm
    wy = _draw_wrapped_text(
        c, dispatch.recipient_address_snapshot, pad + 6 * mm, wy, text_max_w, "Helvetica", 10, 13
    )

    wy -= 4 * mm
    c.setLineWidth(0.7)
    c.line(pad + 6 * mm, wy, page_w - pad - 6 * mm, wy)
    wy -= 6 * mm

    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(pad + 6 * mm, wy, f"Bill No.: {dispatch.bill_no}")
    wy -= 5 * mm
    c.drawString(pad + 6 * mm, wy, f"Policy No.: {dispatch.policy_no}")
    c.setFont("Helvetica", 9.5)
    c.drawRightString(page_w - pad - 6 * mm, wy, dt_str)

    # ==========================================================
    # BOTTOM FOOT: MAIL ATTACHMENT STICKER + CUT-OFF LINE ABOVE IT
    # ==========================================================
    equal_font = "Helvetica"
    equal_size = 10
    equal_leading = 13.5

    def _split_lines(text):
        out = []
        for p in str(text).splitlines():
            out.extend(simpleSplit(p, equal_font, equal_size, text_max_w) or [""])
        return out

    from_name_lines = _split_lines(f"FROM: {dispatch.sender_name}")
    from_addr_lines = _split_lines(dispatch.sender_address)
    to_name_lines = _split_lines(f"TO: {dispatch.recipient_name_snapshot}")
    to_contact_lines = _split_lines(f"Contact: {dispatch.recipient_contact_snapshot}") if dispatch.recipient_contact_snapshot else []
    to_addr_lines = _split_lines(dispatch.recipient_address_snapshot)

    total_lines = (
        len(from_name_lines)
        + len(from_addr_lines)
        + len(to_name_lines)
        + len(to_contact_lines)
        + len(to_addr_lines)
    )
    sticker_height = (total_lines * equal_leading) + 18 * mm
    cut_y = box_bottom + sticker_height

    # Large centered gray note in the open middle space
    mid_space_y = (wy + cut_y) / 2.0
    c.setFillColor(colors.HexColor("#cbd5e1"))
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(page_w / 2.0, mid_space_y - 6, "ATTACH WAYBILL HERE")

    # Dashed cut-off line directly above the bottom Mail Attachment sticker
    c.setDash(4, 4)
    c.setStrokeColor(colors.grey)
    c.setLineWidth(0.8)
    c.line(pad, cut_y, page_w - pad, cut_y)
    c.setDash()
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.grey)
    c.drawRightString(page_w - pad - 3 * mm, cut_y + 1.5 * mm, "CUT HERE (MAIL ATTACHMENT BELOW)")

    # Draw FROM -> TO anchored cleanly down to the foot of the border
    c.setFillColor(colors.black)
    by = cut_y - 7 * mm

    by = _draw_wrapped_text(
        c, f"FROM: {dispatch.sender_name}", pad + 6 * mm, by, text_max_w, equal_font, equal_size, equal_leading
    )
    by = _draw_wrapped_text(
        c, dispatch.sender_address, pad + 6 * mm, by, text_max_w, equal_font, equal_size, equal_leading
    )

    by -= 2 * mm
    c.setLineWidth(0.6)
    c.line(pad + 6 * mm, by, page_w - pad - 6 * mm, by)
    by -= 5.5 * mm

    by = _draw_wrapped_text(
        c, f"TO: {dispatch.recipient_name_snapshot}", pad + 6 * mm, by, text_max_w, equal_font, equal_size, equal_leading
    )
    if dispatch.recipient_contact_snapshot:
        by = _draw_wrapped_text(
            c, f"Contact: {dispatch.recipient_contact_snapshot}", pad + 6 * mm, by, text_max_w, equal_font, equal_size, equal_leading
        )
    by = _draw_wrapped_text(
        c, dispatch.recipient_address_snapshot, pad + 6 * mm, by, text_max_w, equal_font, equal_size, equal_leading
    )

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
