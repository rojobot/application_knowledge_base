"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import catalog_yaml, guide_pdf

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
}
