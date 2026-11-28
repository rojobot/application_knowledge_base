"""Parser name (from sources.py) -> parse function. Each returns (chunks, artifacts) for one SourceFile."""
from rag.parsers import catalog_yaml

PARSERS = {
    "catalog": catalog_yaml.parse,
}
