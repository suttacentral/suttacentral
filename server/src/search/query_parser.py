import re
from enum import Enum, auto

from search import constant
from search.chinese import is_chinese
from search.query_conditions import extract_query_conditions


class QueryType(Enum):
    GENERAL = auto()
    IS_COMPLEX = auto()
    CONTAINS_ONLY_NOT = auto()
    CONTAINS_AND = auto()
    IS_CHINESE_WITHOUT_SPACES = auto()
    HAS_BY_FILTER = auto()
    IS_VOLPAGE = auto()
    IS_REFERENCE = auto()
    IS_CHINESE_WITH_SPACES_WITH_AND = auto()
    IS_CHINESE_WITH_SPACES_WITHOUT_AND = auto()
    HAS_OR_BUT_NOT_LANGUAGE_COMMAND = auto()
    HAS_IN_FILTER = auto()
    IS_LIST_AUTHORS = auto()
    IS_TITLE = auto()
    IS_LIST_LANGUAGE = auto()
    IS_LANGUAGE = auto()


class Query:
    def __init__(self, query: str, languages: list[str] | None = None):
        self._query = query
        self._languages = []
        if languages is not None:
            self._languages = languages

    def contains_only_not(self) -> bool:
        return constant.OPERATOR_NOT in self._query and 'AND' not in self._query and 'OR' not in self._query

    def contains_and(self) -> bool:
        return constant.OPERATOR_AND in self._query

    def is_chinese_without_spaces(self) -> bool:
        return is_chinese(self._query) and ' ' not in self._query

    def is_chinese_with_spaces(self) -> bool:
        return is_chinese(self._query) and ' ' in self._query

    def is_chinese_with_spaces_with_and(self) -> bool:
        return is_chinese(self._query) and ' ' in self._query and constant.OPERATOR_AND in self._query

    def is_chinese_with_spaces_without_and(self) -> bool:
        return is_chinese(self._query) and ' ' in self._query and constant.OPERATOR_AND not in self._query

    def has_by_filter(self) -> bool:
        return self._query.startswith(constant.CMD_BY)

    def has_in_filter(self) -> bool:
        return self._query.startswith(constant.CMD_IN)

    def is_volpage(self) -> bool:
        return self._query.startswith(constant.CMD_VOLPAGE)

    def is_reference(self) -> bool:
        return self._query.startswith(constant.CMD_REFERENCE)

    def is_title(self) -> bool:
        return self._query.startswith(constant.CMD_TITLE)

    def is_language(self) -> bool:
        return self._query.startswith(constant.CMD_LANG) and self.has_lang_param()

    def is_list_authors(self) -> bool:
        return self._query == constant.CMD_LIST_AUTHORS

    def is_list_language(self) -> bool:
        return len(self._query.split(' ')) > 1 and self._query.split(' ')[0] == constant.CMD_LIST

    def has_or_but_not_language_command(self) -> bool:
        return constant.OPERATOR_OR in self._query and not self._query.startswith(constant.CMD_LANG)

    def volpage_number(self) -> re.Match[str] | None:
        return re.search(r'\d+', self._query)

    def lang_param(self) -> list[str]:
        return extract_lang_param(self._query)

    def has_lang_param(self) -> bool:
        return len(self.lang_param()) > 1

    def is_complex(self) -> bool:
        query_conditions = extract_query_conditions(self._query)
        return ('author' in query_conditions or 'collection' in query_conditions) \
            and ('or' in query_conditions or 'and' in query_conditions)

    def query_type(self) -> QueryType:
        if self.is_complex():
            return QueryType.IS_COMPLEX
        elif self.contains_only_not():
            return QueryType.CONTAINS_ONLY_NOT
        # FIXME: I've retained existing behavior by returning
        #        CONTAINS_AND instead of IS_CHINESE_WITH_SPACES_WITH_AND
        elif self.contains_and():
            return QueryType.CONTAINS_AND
        elif self.is_chinese_without_spaces():
            return QueryType.IS_CHINESE_WITHOUT_SPACES
        elif self.has_by_filter():
            # FIXME: All author queries are complex, so we never get to here.
            return QueryType.HAS_BY_FILTER
        elif self.is_volpage():
            return QueryType.IS_VOLPAGE
        elif self.is_reference():
            return QueryType.IS_REFERENCE
        elif self.is_chinese_with_spaces_without_and():
            return QueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND
        elif self.is_chinese_with_spaces_with_and():
            return QueryType.IS_CHINESE_WITH_SPACES_WITH_AND
        elif self.has_or_but_not_language_command():
            return QueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND
        elif self.has_in_filter():
            return QueryType.HAS_IN_FILTER
        elif self.is_list_authors():
            return QueryType.IS_LIST_AUTHORS
        elif self.is_title():
            return QueryType.IS_TITLE
        elif self.is_list_language():
            return QueryType.IS_LIST_LANGUAGE
        elif self.is_language():
            return QueryType.IS_LANGUAGE
        else:
            return QueryType.GENERAL

    @property
    def query_string(self) -> str:
        return self._query


def extract_lang_param(query_string):
    chunks = re.split(f"({constant.CMD_LANG}[a-z]+)\\s+", query_string)
    chunks = [c for c in chunks if c]
    return [c[len(constant.CMD_LANG):] if c.startswith(constant.CMD_LANG) else c for c in chunks]
