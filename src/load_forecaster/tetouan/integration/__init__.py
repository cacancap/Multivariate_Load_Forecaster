"""Role E: Unified orchestration, report/chart generation, PDF builder, and ZIP packaging."""

from .package import create_submission_zip
from .pipeline import main
from .report import export_reports, plot_demo

__all__ = ["build_pdf_report", "create_submission_zip", "export_reports", "main", "plot_demo"]


def __getattr__(name: str):
    """Lazily import pdf_builder only when build_pdf_report is requested."""
    if name == "build_pdf_report":
        from .pdf_builder import build_pdf_report

        return build_pdf_report
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
