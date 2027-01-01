import pytest

from search.query_parser import QueryType, Query
from search.language_query import extract_lang_param


class TestQuery:
    @pytest.mark.parametrize(
        'query_str,query_type',
        [
            ('ghosts', QueryType.GENERAL),
            ('by:sujato ghosts', QueryType.IS_COMPLEX),
            ('ghosts NOT ghouls', QueryType.CONTAINS_ONLY_NOT),
            ('ghosts AND ghouls', QueryType.CONTAINS_AND),
            ('ghosts OR ghouls', QueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND),
            ('lang:en ghosts', QueryType.IS_LANGUAGE),
            ('lang:en ghosts OR ghouls', QueryType.IS_LANGUAGE),
            ('四念处', QueryType.IS_CHINESE_WITHOUT_SPACES),
            ('四念处 四圣谛', QueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND),
            # FIXME: Should be IS_CHINESE_WITH_SPACES_WITH_AND
            ('四念处 AND 四圣谛', QueryType.CONTAINS_AND),
            # FIXME: by: and in: always result in complex query
            # ('by:sujato ghosts', QueryType.HAS_BY_FILTER),
            # ('in:mn ghosts', QueryType.HAS_IN_FILTER),
            ('title:ghosts', QueryType.IS_TITLE),
            ('volpage:SN ii 4', QueryType.IS_VOLPAGE),
            ('list authors', QueryType.IS_LIST_AUTHORS),
            ('list en', QueryType.IS_LIST_LANGUAGE),
            ('list de', QueryType.IS_LIST_LANGUAGE),
            ('lang:', QueryType.GENERAL),
            ('lang:en', QueryType.GENERAL),
            ('lang:en ghosts', QueryType.IS_LANGUAGE),
        ]
    )
    def test_query_type(self, query_str, query_type):
        query = Query(query_str)
        assert query.query_type() == query_type

    def test_is_chinese_with_spaces_without_and(self):
        query = Query('四念处 四圣谛')
        assert query.is_chinese_with_spaces_without_and()
        query = Query('四念处 AND 四圣谛')
        assert not query.is_chinese_with_spaces_without_and()

    def test_is_chinese_with_spaces_with_and(self):
        query = Query('四念处 四圣谛')
        assert not query.is_chinese_with_spaces_with_and()
        query = Query('四念处 AND 四圣谛')
        assert query.is_chinese_with_spaces_with_and()

    @pytest.mark.parametrize(
        'query,has_param',
        [
            ('lang:', False),
            ('lang:en', False),
            ('lang:en ghosts', True),
        ]
    )
    def test_has_lang_param(self, query, has_param):
        query = Query(query)
        assert query.has_lang_param() == has_param

    @pytest.mark.parametrize(
        'query,is_complex',
        [
            ('ghosts', False),
            ('by:sujato ghosts', True),
            ('ghosts OR goblins', False),
            ('in:mn', False),
            ('in:mn ghosts', True),
            ('in:mn ghosts OR goblins', True),
            ('in:mn by:sujato', False),
            ('in:mn by:sujato ghosts', True),
            ('ghosts NOT goblins', False),
            ('by:sujato ghosts NOT goblins', True),
            ('ebs: ghosts', False),
            ('by:sujato ebs: ghosts', True),
        ]
    )
    def test_is_complex(self, query, is_complex):
        assert Query(query).is_complex() is is_complex


def test_extract_lang_param():
    assert extract_lang_param('lang:en cat') == ['en', 'cat']
    assert extract_lang_param('lang:pli cat OR dog') == ['pli', 'cat OR dog']
    assert extract_lang_param('lang:zh 如是') == ['zh', '如是']
    assert extract_lang_param('lang:zh 如是 AND 八正道') == ['zh', '如是 AND 八正道']