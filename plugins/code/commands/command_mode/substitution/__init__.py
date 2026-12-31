"""
    Command Mode Substitution Package
"""

from .line_change import LineChange
from .pattern import SubstitutionException, is_delimiter, split_fields, to_regex
from .substitution import Substitution
from .text_lines import TextLines
