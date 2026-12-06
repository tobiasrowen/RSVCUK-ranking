"""PDF generation for the RSVCUK ranking calculator."""

import textwrap
from datetime import date


def build_rankings_pdf(
    ranking,
    event_count,
    period_start,
    period_end,
    recent_events,
    score_breakdowns,
    rank_positions=None
):
    """Build a PDF containing the leaderboard and per-event score breakdowns."""

    def pdf_text(value):
        encoded = str(value).replace("\r", " ").replace("\n", " ").encode("cp1252")
        escaped = bytearray(b"(")
        for character in encoded:
            if character in b"()\\":
                escaped.extend(b"\\")
                escaped.append(character)
            elif character < 32 or character > 126:
                escaped.extend(f"\\{character:03o}".encode("ascii"))
            else:
                escaped.append(character)
        escaped.extend(b")")
        return bytes(escaped)

    prepared_rows = []
    for index, (crew, points) in enumerate(ranking, 1):
        rank = (
            rank_positions.get(crew, index)
            if rank_positions is not None
            else index
        )
        crew_lines = textwrap.wrap(
            str(crew),
            width=58,
            break_long_words=True,
            break_on_hyphens=False
        ) or [""]
        row_height = len(crew_lines) * 12 + 6
        prepared_rows.append((rank, crew_lines, points, row_height))

    pages = []
    page_rows = []
    y = 704
    for row in prepared_rows:
        if page_rows and y - row[3] < 60:
            pages.append(page_rows)
            page_rows = []
            y = 704
        page_rows.append(row)
        y -= row[3]
    pages.append(page_rows)

    breakdown_pages = []
    for crew, total in ranking:
        crew_rows = []
        y = 700
        for event in recent_events:
            result = score_breakdowns[crew].get(event["name"])
            event_lines = textwrap.wrap(
                event["name"],
                width=34,
                break_long_words=True,
                break_on_hyphens=False
            ) or [""]
            row_height = max(14, len(event_lines) * 11)
            if crew_rows and y - row_height < 60:
                breakdown_pages.append((crew, total, crew_rows))
                crew_rows = []
                y = 700

            crew_rows.append((event, result, event_lines, y, row_height))
            y -= row_height

        breakdown_pages.append((crew, total, crew_rows))

    total_page_count = len(pages) + len(breakdown_pages)
    period_summary = (
        f"Generated: {date.today().isoformat()} | Events: {event_count} | "
        f"Period: {period_start.isoformat()} to {period_end.isoformat()}"
    )
    page_contents = []
    for page_number, rows in enumerate(pages, 1):
        commands = [
            f"BT /F1 18 Tf 50 790 Td {pdf_text('RSVCUK National Rankings').decode('ascii')} Tj ET",
            (
                f"BT /F1 10 Tf 50 765 Td "
                f"{pdf_text(period_summary).decode('ascii')} "
                "Tj ET"
            ),
            f"BT /F1 10 Tf 55 735 Td {pdf_text('Rank').decode('ascii')} Tj ET",
            f"BT /F1 10 Tf 108 735 Td {pdf_text('Crew').decode('ascii')} Tj ET",
            f"BT /F1 10 Tf 480 735 Td {pdf_text('Total Points').decode('ascii')} Tj ET",
            "50 724 m 545 724 l S"
        ]

        y = 704
        for rank, crew_lines, points, row_height in rows:
            commands.append(
                f"BT /F1 10 Tf 55 {y} Td {pdf_text(rank).decode('ascii')} Tj ET"
            )
            for line_number, crew_line in enumerate(crew_lines):
                commands.append(
                    f"BT /F1 10 Tf 108 {y - line_number * 12} Td "
                    f"{pdf_text(crew_line).decode('ascii')} Tj ET"
                )
            commands.append(
                f"BT /F1 10 Tf 500 {y} Td {pdf_text(points).decode('ascii')} Tj ET"
            )
            y -= row_height

        commands.append(
            f"BT /F1 9 Tf 50 38 Td "
            f"{pdf_text(f'Page {page_number} of {total_page_count}').decode('ascii')} Tj ET"
        )
        page_contents.append("\n".join(commands).encode("ascii"))

    summary_page_count = len(page_contents)
    for breakdown_page_number, (crew, total, rows) in enumerate(
        breakdown_pages,
        1
    ):
        commands = [
            f"BT /F1 16 Tf 50 790 Td {pdf_text(f'Score Breakdown: {crew}').decode('ascii')} Tj ET",
            (
                f"BT /F1 10 Tf 50 765 Td "
                f"{pdf_text(f'Total points: {total} | Events in ranking period: {event_count}').decode('ascii')} "
                "Tj ET"
            ),
            f"BT /F1 9 Tf 55 735 Td {pdf_text('Event').decode('ascii')} Tj ET",
            f"BT /F1 9 Tf 285 735 Td {pdf_text('Date').decode('ascii')} Tj ET",
            f"BT /F1 9 Tf 350 735 Td {pdf_text('Grade').decode('ascii')} Tj ET",
            f"BT /F1 9 Tf 440 735 Td {pdf_text('Place').decode('ascii')} Tj ET",
            f"BT /F1 9 Tf 510 735 Td {pdf_text('Points').decode('ascii')} Tj ET",
            "50 724 m 545 724 l S"
        ]

        for event, result, event_lines, y, row_height in rows:
            for line_number, event_line in enumerate(event_lines):
                commands.append(
                    f"BT /F1 9 Tf 55 {y - line_number * 11} Td "
                    f"{pdf_text(event_line).decode('ascii')} Tj ET"
                )
            if result is None:
                event_date = event.get("end_date") or "Undated"
                position = "No result"
                points = 0
            else:
                event_date = event.get("end_date") or "Undated"
                position = result["position"]
                points = result["points"]
            grade = event["grade"].split(" - ", 1)[0]
            commands.extend((
                f"BT /F1 9 Tf 285 {y} Td {pdf_text(event_date).decode('ascii')} Tj ET",
                f"BT /F1 9 Tf 350 {y} Td {pdf_text(grade).decode('ascii')} Tj ET",
                f"BT /F1 9 Tf 440 {y} Td {pdf_text(position).decode('ascii')} Tj ET",
                f"BT /F1 9 Tf 520 {y} Td {pdf_text(points).decode('ascii')} Tj ET"
            ))

        page_number = summary_page_count + breakdown_page_number
        commands.append(
            f"BT /F1 9 Tf 50 38 Td "
            f"{pdf_text(f'Page {page_number} of {summary_page_count + len(breakdown_pages)}').decode('ascii')} Tj ET"
        )
        page_contents.append("\n".join(commands).encode("ascii"))

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids ["
        + b" ".join(f"{4 + 2 * index} 0 R".encode("ascii") for index in range(len(page_contents)))
        + f"] /Count {len(page_contents)} >>".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    ]

    for index, content in enumerate(page_contents):
        page_object = 4 + 2 * index
        content_object = page_object + 1
        objects.extend((
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_object} 0 R >>"
            ).encode("ascii"),
            (
                f"<< /Length {len(content)} >>\nstream\n".encode("ascii")
                + content
                + b"\nendstream"
            )
        ))

    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for object_number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{object_number} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)
