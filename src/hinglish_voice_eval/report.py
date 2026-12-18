"""Plain-text table report (JSON is Report.to_dict())."""

from __future__ import annotations

from .runner import Report


def format_table(report: Report) -> str:
    headers = ("CASE", "RESULT", "SCORE", "INTENT", "LANG", "LATENCY")
    rows = []
    for r in report.results:
        rows.append((
            r.case_id,
            "PASS" if r.passed else "FAIL",
            f"{r.score:.2f}",
            r.actual_intent,
            r.reply_language,
            f"{r.latency_ms:.0f}/{r.max_latency_ms} ms",
        ))
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows)) if rows else len(headers[i])
        for i in range(len(headers))
    ]

    def line(row: tuple) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip()

    out = [line(headers), line(tuple("-" * w for w in widths))]
    out.extend(line(row) for row in rows)

    failures = [r for r in report.results if r.failures]
    if failures:
        out.append("")
        out.append("Failures:")
        for r in failures:
            for failure in r.failures:
                out.append(f"  {r.case_id}: {failure}")

    out.append("")
    out.append(
        f"{report.passed}/{report.total} passed "
        f"({report.pass_rate:.0%}), mean score {report.mean_score:.2f}"
    )
    return "\n".join(out)
