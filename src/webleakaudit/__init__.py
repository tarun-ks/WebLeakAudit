"""WebLeakAudit: check whether an HTML extraction dataset contains its own answers.

    import webleakaudit as wla
    wla.scan('data.jsonl')                                       # known annotation artifacts, no reference needed
    wla.discover('data.jsonl', reference_field='main_text')      # unknown predictive features, needs reference text
    wla.clean('data.jsonl', 'cleaned.jsonl', verify_text=True)   # remove documented artifacts only
"""
from .api import scan, discover, clean, write_report, write_json  # noqa: F401
from .discover import Policy  # noqa: F401

__version__ = '0.2.0b1'
