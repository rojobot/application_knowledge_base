"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import artifacts, catalog_yaml, guide_pdf, markdown, other_yaml, private

PARSERS = {
    "catalog": catalog_yaml.parse,
    "guide_pdf": guide_pdf.parse,
    "upload_pdf": guide_pdf.parse_upload,
    "yaml": other_yaml.parse,
    "markdown": markdown.parse,
    "generated_md": markdown.parse_generated,
    "artifact": artifacts.parse,
    "xlsx": private.parse_xlsx,
    "docx": private.parse_docx,
}
