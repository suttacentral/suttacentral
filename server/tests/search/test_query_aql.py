import pytest

from common.arangodb import get_db
from common.utils import current_app
from compare import changes, Replaced
from search import constant
from search.query_aql import construct_search_query_aql, extract_query_conditions, is_complex_query, \
    extract_rest_keywords, \
    volpage_filter_search_aql, get_filter_part_for_aql, \
    get_limit_part_for_aql, get_lang_condition_for_aql, \
    extract_lang_param, LIST_AUTHORS, general_aql_condition_part, bind_params, sorted_search_aql, \
    generate_aql_for_simple_query, volpage_filter_details, standardization_volpage, roman_to_int, \
    SimpleQuery, simple_query_bind_params, SimpleQueryType

GENERAL_QUERY_AQL = """\
FOR d IN instant_search 
    SEARCH (PHRASE(d.content, @query, "common_text")
        OR PHRASE(d.name, @query, "common_text")
        OR d.uid == @query
    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null) 
SORT
        d.lang == @lang ? -1 : 1,
        d.is_ebt == true ? -1 : d.is_ebt == false ? 1 : 0,
        d.is_bilara == true ? -1 : 1,
        d.is_segmented == false ? -1 : 1,
        REGEX_REPLACE(d.uid, "([a-z-]+).*", "$1"),
        // handling e.g. pli-tv-bu-vb-pj1 or pli-tv-pj1 UID with variable number of parts
        REGEX_TEST(d.uid, "^[a-z]+(?:-[a-z-]+)+\d+$") ?
            TO_NUMBER(REGEX_REPLACE(d.uid, "^[a-z]+(?:-[a-z-]+)+(\d+)$", "$1")) :

        // Processing the numeric portion of a standard UID
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) == 0 ? 0 :
            TO_NUMBER(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[0]),
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) <= 1 ? 0 :
            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[1], "([0-9]+).*", "$1")),
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) <= 2 ? 0 :
            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[2], "([0-9]+).*", "$1"))
    
LIMIT 0, 10

    return {
        acronym: d.acronym,
        uid: d.uid,
        lang: d.lang,
        full_lang: d.full_lang,
        root_lang: d.root_lang,
        name: d.name,
        volpage: d.volpage,
        author: d.author,
        author_uid: d.author_uid,
        author_short: d.author_short,
        is_root: d.is_root,
        heading: d.heading,
        content: d.content,
        segmented_uid: d.segmented_uid,
        segmented_text: d.segmented_text,
        is_segmented: d.is_segmented,
        is_bilara_text: d.is_bilara_text,
        param_lang: @lang,
        root_uid: d.root_uid,
        is_article: d.is_article,
        param_query: @query
    }
    
"""

LANGUAGE_QUERY_AQL = """\
FOR d IN instant_search SEARCH (d.lang == "en" OR d.name==@query) AND (PHRASE(d.content, "ghosts", "common_text") OR LIKE(d.segmented_text, "%ghosts%") OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR LIKE(d.name, "%ghosts%")) FILTER d.is_segmented != True  
LIMIT 0, 10

    return {
        acronym: d.acronym,
        uid: d.uid,
        lang: d.lang,
        full_lang: d.full_lang,
        root_lang: d.root_lang,
        name: d.name,
        volpage: d.volpage,
        author: d.author,
        author_uid: d.author_uid,
        author_short: d.author_short,
        is_root: d.is_root,
        heading: d.heading,
        content: d.content,
        segmented_uid: d.segmented_uid,
        segmented_text: d.segmented_text,
        is_segmented: d.is_segmented,
        is_bilara_text: d.is_bilara_text,
        param_lang: @lang,
        root_uid: d.root_uid,
        is_article: d.is_article,
        param_query: @query
    }
    
"""

TITLE_QUERY_AQL = """\
FOR d IN instant_search 
        SEARCH PHRASE(d.name, @query, "common_text")
        FILTER d.is_segmented == False
        
LIMIT 0, 10

    return {
        acronym: d.acronym,
        uid: d.uid,
        lang: d.lang,
        full_lang: d.full_lang,
        root_lang: d.root_lang,
        name: d.name,
        volpage: d.volpage,
        author: d.author,
        author_uid: d.author_uid,
        author_short: d.author_short,
        is_root: d.is_root,
        heading: d.heading,
        content: d.content,
        segmented_uid: d.segmented_uid,
        segmented_text: d.segmented_text,
        is_segmented: d.is_segmented,
        is_bilara_text: d.is_bilara_text,
        param_lang: @lang,
        root_uid: d.root_uid,
        is_article: d.is_article,
        param_query: @query
    }
    
"""


@pytest.fixture
def query_param() -> dict:
    return {
        'lang': 'en',
        'limit': 10,
        'matchpartial': 'False',
        'offset': 0,
        'query': 'ghosts',
        'selected_languages': ['en']
    }


@pytest.fixture
def author_command():
    # CMD_AUTHOR does not exist, but it should probably be CMD_BY
    # This fixture ensures that we can call code that uses the former.
    constant.CMD_AUTHOR = constant.CMD_BY
    yield
    del constant.CMD_AUTHOR


@pytest.fixture
def with_iso_langauge_codes():
    with current_app().app_context():
        get_db().collection('language').truncate()
        get_db().collection('language').insert(
            {
                "uid": "en",
                "name": "English",
                "is_root": False,
                "iso_code": "en",
                "localized": True,
                "localized_percent": 100
            }
        )
        get_db().collection('language').insert(
            {
                "uid": "de",
                "name": "Deutsch",
                "is_root": False,
                "iso_code": "de",
                "localized": True,
                "localized_percent": 75
            }
        )
        yield
        get_db().collection('language').truncate()


class TestConstructSearchQueryAql:
    def invoke(self, limit=10, matchpartial='False', offset=0, query='ghosts', lang='en', selected_languages=None):
        if selected_languages is None:
            selected_languages = ['en']

        return construct_search_query_aql(
            limit=limit,
            matchpartial=matchpartial,
            offset=offset,
            query=query,
            query_param={
                'query': query,
                'lang': lang,
                'limit': limit,
                'offset': offset,
                'matchpartial': matchpartial,
                'selected_languages': selected_languages
            },
            selected_languages=selected_languages,
        )

    def test_aql_condition_part(self):
        result = self.invoke()
        lines = [line.strip() for line in result[0].splitlines() if len(line)]
        # These lines are used again in
        # search.instant_search.fetch_record_count()
        assert lines == [
            'SEARCH (PHRASE(d.content, @query, "common_text")',
            'OR PHRASE(d.name, @query, "common_text")', 'OR d.uid == @query',
            'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) FILTER d.is_segmented != True   AND (d.lang IN [\'en\'] OR d.is_root==null)'
        ]

    def test_bind_param(self):
        result = self.invoke()
        assert result[1] == {'lang': 'en', 'query': 'ghosts'}

    def test_generates_general_query_aql(self):
        _, _, search_aql = self.invoke()
        assert search_aql == GENERAL_QUERY_AQL

    def test_change_query_keyword(self):
        _, _, search_aql = self.invoke(query='goblins')
        assert changes(GENERAL_QUERY_AQL, search_aql) == [
            Replaced(
                before=[
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) ' "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null)"],
                after=[
                    '    OR ANALYZER(LIKE(d.name, "%goblins%"), "normalize") ) ' "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null)"]
            )
        ]

    def test_general_with_by_filter(self):
        _, _, search_aql = self.invoke(query='by:sujato ghosts')
        assert changes(GENERAL_QUERY_AQL, search_aql) == [
            Replaced(
                before=[
                    '    SEARCH (PHRASE(d.content, @query, "common_text")',
                    '        OR PHRASE(d.name, @query, "common_text")',
                    '        OR d.uid == @query',
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) FILTER ' "d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null)"
                ],
                after=[
                    '        SEARCH ((PHRASE(d.content, @query, "common_text") OR',
                    '        (PHRASE(d.content, "ghosts", "common_text") OR LIKE(d.segmented_text, "%ghosts%") OR ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR d.uid == "ghosts" OR PHRASE(d.name,  "ghosts", "common_text"))',
                    '        )', '        AND (d.author_uid == "sujato")'
                ]
            )
        ]

    @pytest.mark.skip('Flakey test. Sometimes cat comes first, sometimes dog.')
    def test_with_complex_query(self):
        _, _, before = self.invoke(query='by:sujato cat')
        _, _, after = self.invoke(query='by:sujato cat OR dog')
        assert changes(before, after) == [
            Replaced(
                before=[
                    '        (PHRASE(d.content, "cat", "common_text") OR LIKE(d.segmented_text, "%cat%") OR ANALYZER(LIKE(d.segmented_text, "%cat%"), "normalize") OR ANALYZER(LIKE(d.name, "%cat%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%cat%"), "normalize") OR ANALYZER(LIKE(d.name, "%cat%"), "normalize") OR d.uid == "cat" OR PHRASE(d.name,  "cat", "common_text"))'],
                after=[
                    '        (PHRASE(d.content, "cat", "common_text") OR LIKE(d.segmented_text, "%cat%") OR ANALYZER(LIKE(d.segmented_text, "%cat%"), "normalize") OR ANALYZER(LIKE(d.name, "%cat%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%cat%"), "normalize") OR ANALYZER(LIKE(d.name, "%cat%"), "normalize") OR d.uid == "cat" OR PHRASE(d.name,  "cat", "common_text")) OR (PHRASE(d.content, "dog", "common_text") OR LIKE(d.segmented_text, "%dog%") OR ANALYZER(LIKE(d.segmented_text, "%dog%"), "normalize") OR ANALYZER(LIKE(d.name, "%dog%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, "%dog%"), "normalize") OR ANALYZER(LIKE(d.name, "%dog%"), "normalize") OR d.uid == "dog" OR PHRASE(d.name,  "dog", "common_text"))']
            )
        ]

    def test_lang_filter_(self):
        with current_app().app_context():
            _, _, search_aql = self.invoke(query='lang:en ghosts')
            assert search_aql == LANGUAGE_QUERY_AQL

    def test_title_filter(self):
        _, _, search_aql = self.invoke(query='title:dog')
        assert search_aql == TITLE_QUERY_AQL

    def test_collection_filter(self):
        _, _, search_aql_without_collection = self.invoke(query='ghosts')
        _, _, search_aql_with_collection = self.invoke(query='in:mn ghosts')
        assert changes(search_aql_without_collection, search_aql_with_collection) == [
            Replaced(
                before=[
                    '    SEARCH (PHRASE(d.content, @query, "common_text")',
                    '        OR PHRASE(d.name, @query, "common_text")',
                    '        OR d.uid == @query',
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    '        SEARCH ((PHRASE(d.content, @query, "common_text") OR',
                    '        (PHRASE(d.content, "ghosts", "common_text") OR '
                    'LIKE(d.segmented_text, "%ghosts%") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR d.uid == '
                    '"ghosts" OR PHRASE(d.name,  "ghosts", "common_text"))',
                    '        )',
                    ''
                ]
            )
        ]

    def test_collection_filter_without_keywords(self):
        _, _, search_aql_with_keywords = self.invoke(query='in:mn ghosts')
        _, _, search_aql_without_keywords = self.invoke(query='in:mn')
        assert changes(search_aql_with_keywords, search_aql_without_keywords) == [
            Replaced(
                before=[
                    '        SEARCH ((PHRASE(d.content, @query, "common_text") '
                    'OR',
                    '        (PHRASE(d.content, "ghosts", "common_text") OR '
                    'LIKE(d.segmented_text, "%ghosts%") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                    'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                    'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR d.uid '
                    '== "ghosts" OR PHRASE(d.name,  "ghosts", "common_text"))',
                    '        )'
                ],
                after=[
                    '        FILTER (d.root_uid == @query OR @query in d.full_path)',
                    '        FILTER d.is_segmented == False',
                    '        FILTER d.author_uid != null'
                ]
            ),
            Replaced(
                before=[
                    '        )',
                    '         FILTER d.is_segmented != True   AND (d.lang IN '
                    '[\'en\'] OR d.is_root==null) FILTER (d.root_uid == "mn" OR '
                    '"mn" IN d.full_path)',
                    'SORT',
                    '        d.lang == @lang ? -1 : 1,',
                    '        d.is_ebt == true ? -1 : d.is_ebt == false ? 1 : 0,',
                    '        d.is_bilara == true ? -1 : 1,',
                    '        d.is_segmented == false ? -1 : 1,',
                    '        REGEX_REPLACE(d.uid, "([a-z-]+).*", "$1"),',
                    '        // handling e.g. pli-tv-bu-vb-pj1 or pli-tv-pj1 UID '
                    'with variable number of parts',
                    '        REGEX_TEST(d.uid, "^[a-z]+(?:-[a-z-]+)+\\d+$") ?',
                    '            TO_NUMBER(REGEX_REPLACE(d.uid, '
                    '"^[a-z]+(?:-[a-z-]+)+(\\d+)$", "$1")) :',
                    '',
                    '        // Processing the numeric portion of a standard UID',
                    '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                    '"$1"), \'.\')) == 0 ? 0 :',
                    '            TO_NUMBER(SPLIT(REGEX_REPLACE(d.uid, '
                    '"[a-z-]+(.*)", "$1"), \'.\')[0]),',
                    '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                    '"$1"), \'.\')) <= 1 ? 0 :',
                    '            '
                    'TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, '
                    '"[a-z-]+(.*)", "$1"), \'.\')[1], "([0-9]+).*", "$1")),',
                    '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                    '"$1"), \'.\')) <= 2 ? 0 :',
                    '            '
                    'TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, '
                    '"[a-z-]+(.*)", "$1"), \'.\')[2], "([0-9]+).*", "$1"))',
                    ''
                ],
                after=[
                    " AND (d.lang IN ['en'] OR d.is_root==null)",
                    'LIMIT 0, 10',
                    '',
                    '    return {',
                    '        acronym: d.acronym,',
                    '        uid: d.uid,',
                    '        lang: d.lang,',
                    '        full_lang: d.full_lang,',
                    '        root_lang: d.root_lang,',
                    '        name: d.name,',
                    '        volpage: d.volpage,',
                    '        author: d.author,',
                    '        author_uid: d.author_uid,',
                    '        author_short: d.author_short,',
                    '        is_root: d.is_root,',
                    '        heading: d.heading,',
                    '        content: d.content,',
                    '        segmented_uid: d.segmented_uid,',
                    '        segmented_text: d.segmented_text,',
                    '        is_segmented: d.is_segmented,'
                ]
            )
        ]

    def test_complex_query_makes_aql_condition_part_empty(self):
        with current_app().app_context():
            aql_condition_part_simple, _, _ = self.invoke(query='ghosts OR goblins')
            aql_condition_part_complex, _, _ = self.invoke(query='by:sujato ghosts OR goblins')
            assert changes(aql_condition_part_simple, aql_condition_part_complex) == [
                Replaced(
                    before=[
                        'SEARCH @query == 1 OR (PHRASE(d.content, "ghosts", '
                        '"common_text") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%ghosts%"), "normalize")) OR (PHRASE(d.content, "goblins", '
                        '"common_text") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%goblins%"), "normalize")) FILTER d.is_segmented != True   '
                        "AND (d.lang IN ['en'] OR d.is_root==null)"],
                    after=[
                        ''
                    ]
                )
            ]

    def test_bind_params_simple_query(self):
        with current_app().app_context():
            _, bind_param, _ = self.invoke(query='ghosts OR goblins')
            assert bind_param == {
                'lang': 'en',
                'query': 'ghosts OR goblins'
            }

    def test_bind_params_complex_query(self):
        with current_app().app_context():
            _, bind_param, _ = self.invoke(query='by:sujato ghosts OR goblins')
            assert bind_param == {
                'lang': 'en',
                'query': 'by:sujato ghosts OR goblins'
            }

    def test_complex_query_simplifies_search_aql(self):
        with current_app().app_context():
            _, _, search_aql_simple = self.invoke(query='ghosts OR goblins')
            _, _, search_aql_complex = self.invoke(query='by:sujato ghosts OR goblins')
            assert changes(search_aql_simple, search_aql_complex) == [
                Replaced(
                    before=[
                        'FOR d IN instant_search SEARCH @query == 1 OR '
                        '(PHRASE(d.content, "ghosts", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize")) '
                        'OR (PHRASE(d.content, "goblins", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize")) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        'FOR d IN instant_search'
                    ]
                )
            ]

    def test_boolean_and_fails_for_simple_query(self):
        with current_app().app_context():
            with pytest.raises(AttributeError, match="no attribute 'CMD_AUTHOR'"):
                _ = self.invoke(query='ghosts AND goblins')

    def test_boolean_and_succeeds_for_complex_query(self):
        with current_app().app_context():
            _ = self.invoke(query='by:sujato ghosts AND goblins')

    def test_boolean_not_operator_with_simple_query_simplifies_aql(self):
        with current_app().app_context():
            _, _, search_aql_and = self.invoke(query='ghosts OR goblins')
            _, _, search_aql_not = self.invoke(query='ghosts NOT goblins')
            assert changes(search_aql_and, search_aql_not) == [
                Replaced(
                    before=[
                        'FOR d IN instant_search SEARCH @query == 1 OR '
                        '(PHRASE(d.content, "ghosts", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize")) '
                        'OR (PHRASE(d.content, "goblins", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize")) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        'FOR d IN instant_search']
                )
            ]

    def test_boolean_not_operator_with_complex_query_raises_attribute_error(self):
        with current_app().app_context():
            with pytest.raises(AttributeError, match="'list' object has no attribute 'lower'"):
                _ = self.invoke(query='by: sujato ghosts NOT goblins')

    def test_simple_query_with_chinese_keyword(self):
        _, _, search_aql = self.invoke(query='四念处')
        assert changes(search_aql, GENERAL_QUERY_AQL) == [
            Replaced(
                before=[
                    '    SEARCH PHRASE(d.content, @query, "common_text") OR',
                    '    PHRASE(d.content, "四念處", "common_text") OR '
                    'PHRASE(d.content, "四念处", "common_text")',
                    " FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    '    SEARCH (PHRASE(d.content, @query, "common_text")',
                    '        OR PHRASE(d.name, @query, "common_text")',
                    '        OR d.uid == @query'
                ]
            )
        ]

    def test_complex_query_with_chinese_keyword(self):
        _, _, search_aql_simple = self.invoke(query='四念处')
        _, _, search_aql_complex = self.invoke(query='in:ma 八正道 AND 四圣谛')
        assert changes(search_aql_simple, search_aql_complex) == [
            Replaced(
                before=[
                    '    SEARCH PHRASE(d.content, @query, "common_text") OR',
                    '    PHRASE(d.content, "四念處", "common_text") OR '
                    'PHRASE(d.content, "四念处", "common_text")',
                    " FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    "            LET cjk_tokens = TOKENS(d.content, 'cjk_ngram')",
                    '            FILTER @query == @query AND',
                    '        (CONTAINS(cjk_tokens, "八正道") OR CONTAINS(cjk_tokens, '
                    '"八正道")) AND (CONTAINS(cjk_tokens, "四聖諦") OR '
                    'CONTAINS(cjk_tokens, "四圣谛")) FILTER d.is_segmented != True   '
                    "AND (d.lang IN ['en'] OR d.is_root==null) FILTER (d.root_uid "
                    '== "ma" OR "ma" IN d.full_path)'
                ]
            )
        ]

    def test_simple_query_with_two_chinese_keywords(self):
        with current_app().app_context():
            _, _, search_aql_simple_one = self.invoke(query='四念处')
            _, _, search_aql_simple_two = self.invoke(query='四念处 四圣谛')
            assert changes(search_aql_simple_one, search_aql_simple_two) == [
                Replaced(
                    before=[
                        'FOR d IN instant_search',
                        '    SEARCH PHRASE(d.content, @query, "common_text") OR',
                        '    PHRASE(d.content, "四念處", "common_text") OR '
                        'PHRASE(d.content, "四念处", "common_text")',
                        " FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        'FOR d IN instant_search SEARCH PHRASE(d.content, @query, '
                        '"common_text") OR',
                        '(PHRASE(d.content, "四念处", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%四念处%"), "normalize")) OR '
                        '(PHRASE(d.content, "四圣谛", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%四圣谛%"), "normalize")) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)',
                        'LIMIT 0, 10',
                        ''
                    ]
                )
            ]

    def test_complex_chinese_query_with_multiple_keywords_using_and_operator(self):
        with current_app().app_context():
            _, _, search_aql_no_and = self.invoke(query='in:ma 四念处 四圣谛')
            _, _, search_aql_with_and = self.invoke(query='in:ma 四念处 AND 四圣谛')
            assert changes(search_aql_no_and, search_aql_with_and) == [
                Replaced(
                    before=[
                        '        (CONTAINS(cjk_tokens, "四念處 四聖諦") OR '
                        'CONTAINS(cjk_tokens, "四念处 四圣谛")) FILTER d.is_segmented != '
                        "True   AND (d.lang IN ['en'] OR d.is_root==null) FILTER "
                        '(d.root_uid == "ma" OR "ma" IN d.full_path)'
                    ],
                    after=[
                        '        (CONTAINS(cjk_tokens, "四念處") OR CONTAINS(cjk_tokens, '
                        '"四念处")) AND (CONTAINS(cjk_tokens, "四聖諦") OR '
                        'CONTAINS(cjk_tokens, "四圣谛")) FILTER d.is_segmented != True   '
                        "AND (d.lang IN ['en'] OR d.is_root==null) FILTER (d.root_uid "
                        '== "ma" OR "ma" IN d.full_path)'
                    ]
                )
            ]

    def test_simple_chinese_query_with_multiple_keywords_using_and_operator_aql_condition_part(self, author_command):
        with current_app().app_context():
            aql_condition_part_no_and, _, _ = self.invoke(query='四念处 四圣谛')
            aql_condition_part_with_and, _, _ = self.invoke(query='四念处 AND 四圣谛')
            assert changes(aql_condition_part_no_and, aql_condition_part_with_and) == [
                Replaced(
                    before=[
                        'SEARCH PHRASE(d.content, @query, "common_text") OR',
                        '(PHRASE(d.content, "四念处", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%四念处%"), "normalize")) OR '
                        '(PHRASE(d.content, "四圣谛", "common_text") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%四圣谛%"), "normalize")) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        '',
                        '        SEARCH @query == 1 OR'
                    ]
                )
            ]

    def test_simple_query_adds_ebs_filter(self):
        with current_app().app_context():
            _, _, search_query_aql = self.invoke(query='in:ebs ghosts')
            assert changes(search_query_aql, GENERAL_QUERY_AQL) == [
                Replaced(
                    before=[
                        '        SEARCH ((PHRASE(d.content, @query, "common_text") '
                        'OR',
                        '        (PHRASE(d.content, "ghosts", "common_text") OR '
                        'LIKE(d.segmented_text, "%ghosts%") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                        'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                        'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR d.uid '
                        '== "ghosts" OR PHRASE(d.name,  "ghosts", "common_text"))',
                        '        )',
                        '',
                        '        )',
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebs == true)"
                    ],
                    after=[
                        '    SEARCH (PHRASE(d.content, @query, "common_text")',
                        '        OR PHRASE(d.name, @query, "common_text")',
                        '        OR d.uid == @query',
                        '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)',
                        'SORT',
                        '        d.lang == @lang ? -1 : 1,'
                    ]
                )
            ]

    def test_complex_query_adds_ebs_filter(self):
        with current_app().app_context():
            _, _, search_query_aql = self.invoke(query='by:sujato in:ebs ghosts')
            assert changes(search_query_aql, GENERAL_QUERY_AQL) == [
                Replaced(
                    before=[
                        '        SEARCH ((PHRASE(d.content, @query, "common_text") '
                        'OR',
                        '        (PHRASE(d.content, "ghosts", "common_text") OR '
                        'LIKE(d.segmented_text, "%ghosts%") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                        'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                        'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") '
                        'OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR d.uid '
                        '== "ghosts" OR PHRASE(d.name,  "ghosts", "common_text"))',
                        '        )',
                        '        AND (d.author_uid == "sujato")',
                        '        )',
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebs == true)"
                    ],
                    after=[
                        '    SEARCH (PHRASE(d.content, @query, "common_text")',
                        '        OR PHRASE(d.name, @query, "common_text")',
                        '        OR d.uid == @query',
                        '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)',
                        'SORT',
                        '        d.lang == @lang ? -1 : 1,'
                    ]
                )
            ]

    def test_complex_query_adds_ebt_filter(self):
        with current_app().app_context():
            _, _, search_query_aql_ebs = self.invoke(query='by:sujato in:ebs ghosts')
            _, _, search_query_aql_ebt = self.invoke(query='by:sujato in:ebt ghosts')
            assert changes(search_query_aql_ebs, search_query_aql_ebt) == [
                Replaced(
                    before=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebs == true)"],
                    after=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebt == true)"
                    ]
                )
            ]

    def test_complex_query_adds_ebct_filter(self):
        with current_app().app_context():
            _, _, search_query_aql_ebs = self.invoke(query='by:sujato in:ebt ghosts')
            _, _, search_query_aql_ebt = self.invoke(query='by:sujato in:ebct ghosts')
            assert changes(search_query_aql_ebs, search_query_aql_ebt) == [
                Replaced(
                    before=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebt == true)"],
                    after=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebct == true)"]
                )
            ]

    def test_complex_query_adds_article_filter(self):
        with current_app().app_context():
            _, _, search_query_aql_ebs = self.invoke(query='by:sujato in:ebt ghosts')
            _, _, search_query_aql_ebt = self.invoke(query='by:sujato in:article ghosts')
            assert changes(search_query_aql_ebs, search_query_aql_ebt) == [
                Replaced(
                    before=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_ebt == true)"
                    ],
                    after=[
                        '         FILTER d.is_segmented != True   AND (d.lang IN '
                        "['en'] OR d.is_root==null) FILTER (d.is_article == true AND "
                        'd.uid != "interface")']
                )
            ]

    def test_lang_filter_doesnt_affect_search_aql(self):
        _, _, search_aql = self.invoke(query='lang:en')
        assert changes(search_aql, GENERAL_QUERY_AQL) == [
            Replaced(
                before=[
                    '    OR ANALYZER(LIKE(d.name, "%lang:en%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ]
            )
        ]

    def test_lang_filter_doesnt_affect_aql_condition_part(self):
        aql_condition_part_lang, _, _ = self.invoke(query='lang:en')
        aql_condition_part_simple, _, _ = self.invoke(query='ghosts')
        assert changes(aql_condition_part_lang, aql_condition_part_simple) == [
            Replaced(
                before=[
                    '    OR ANALYZER(LIKE(d.name, "%lang:en%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ]
            )
        ]

    def test_two_languages_search_aql(self):
        with current_app().app_context():
            _, _, search_aql_one = self.invoke(query='lang:en')
            _, _, search_aql_two = self.invoke(query='lang:en lang:fr')
            assert changes(search_aql_one, search_aql_two) == [
                Replaced(
                    before=[
                        'FOR d IN instant_search',
                        '    SEARCH (PHRASE(d.content, @query, "common_text")',
                        '        OR PHRASE(d.name, @query, "common_text")',
                        '        OR d.uid == @query',
                        '    OR ANALYZER(LIKE(d.name, "%lang:en%"), "normalize") ) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)',
                        'SORT',
                        '        d.lang == @lang ? -1 : 1,',
                        '        d.is_ebt == true ? -1 : d.is_ebt == false ? 1 : 0,',
                        '        d.is_bilara == true ? -1 : 1,',
                        '        d.is_segmented == false ? -1 : 1,',
                        '        REGEX_REPLACE(d.uid, "([a-z-]+).*", "$1"),',
                        '        // handling e.g. pli-tv-bu-vb-pj1 or pli-tv-pj1 UID '
                        'with variable number of parts',
                        '        REGEX_TEST(d.uid, "^[a-z]+(?:-[a-z-]+)+\\d+$") ?',
                        '            TO_NUMBER(REGEX_REPLACE(d.uid, '
                        '"^[a-z]+(?:-[a-z-]+)+(\\d+)$", "$1")) :',
                        '',
                        '        // Processing the numeric portion of a standard UID',
                        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                        '"$1"), \'.\')) == 0 ? 0 :',
                        '            TO_NUMBER(SPLIT(REGEX_REPLACE(d.uid, '
                        '"[a-z-]+(.*)", "$1"), \'.\')[0]),',
                        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                        '"$1"), \'.\')) <= 1 ? 0 :',
                        '            '
                        'TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, '
                        '"[a-z-]+(.*)", "$1"), \'.\')[1], "([0-9]+).*", "$1")),',
                        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", '
                        '"$1"), \'.\')) <= 2 ? 0 :',
                        '            '
                        'TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, '
                        '"[a-z-]+(.*)", "$1"), \'.\')[2], "([0-9]+).*", "$1"))',
                        ''
                    ],
                    after=[
                        'FOR d IN instant_search SEARCH (d.lang == "en" OR '
                        'd.name==@query) AND (PHRASE(d.content, "fr", "common_text") '
                        'OR LIKE(d.segmented_text, "%fr%") OR ANALYZER(LIKE(d.name, '
                        '"%fr%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%fr%"), "normalize") OR ANALYZER(LIKE(d.name, "%fr%"), '
                        '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%fr%"), '
                        '"normalize") OR LIKE(d.name, "%fr%")) FILTER d.is_segmented '
                        '!= True',
                        'LIMIT 0, 10',
                        '',
                        '    return {',
                        '        acronym: d.acronym,',
                        '        uid: d.uid,',
                        '        lang: d.lang,',
                        '        full_lang: d.full_lang,',
                        '        root_lang: d.root_lang,',
                        '        name: d.name,',
                        '        volpage: d.volpage,',
                        '        author: d.author,',
                        '        author_uid: d.author_uid,',
                        '        author_short: d.author_short,',
                        '        is_root: d.is_root,',
                        '        heading: d.heading,',
                        '        content: d.content,',
                        '        segmented_uid: d.segmented_uid,',
                        '        segmented_text: d.segmented_text,',
                        '        is_segmented: d.is_segmented,',
                        '        is_bilara_text: d.is_bilara_text,',
                        '        param_lang: @lang,',
                        '        root_uid: d.root_uid,'
                    ]
                )
            ]

    def test_two_languages_aql_condition_part(self):
        with current_app().app_context():
            aql_condition_part_one, _, _ = self.invoke(query='lang:en')
            aql_condition_part_two, _, _ = self.invoke(query='lang:en lang:fr')
            assert changes(aql_condition_part_one, aql_condition_part_two) == [
                Replaced(
                    before=[
                        '',
                        '    SEARCH (PHRASE(d.content, @query, "common_text")',
                        '        OR PHRASE(d.name, @query, "common_text")',
                        '        OR d.uid == @query',
                        '    OR ANALYZER(LIKE(d.name, "%lang:en%"), "normalize") ) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        'SEARCH (d.lang == "en" OR d.name==@query) AND '
                        '(PHRASE(d.content, "fr", "common_text") OR '
                        'LIKE(d.segmented_text, "%fr%") OR ANALYZER(LIKE(d.name, '
                        '"%fr%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%fr%"), "normalize") OR ANALYZER(LIKE(d.name, "%fr%"), '
                        '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%fr%"), '
                        '"normalize") OR LIKE(d.name, "%fr%")) FILTER d.is_segmented '
                        '!= True'
                    ]
                )
            ]

    def test_lang_with_or_aql_condition_part(self):
        with current_app().app_context():
            aql_condition_part_lang, _, _ = self.invoke(query='lang:en')
            aql_condition_part_lang_with_or, _, _ = self.invoke(query='lang:en cats OR dogs')
            assert changes(aql_condition_part_lang, aql_condition_part_lang_with_or) == [
                Replaced(
                    before=[
                        '',
                        '    SEARCH (PHRASE(d.content, @query, "common_text")',
                        '        OR PHRASE(d.name, @query, "common_text")',
                        '        OR d.uid == @query',
                        '    OR ANALYZER(LIKE(d.name, "%lang:en%"), "normalize") ) '
                        "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                        'd.is_root==null)'
                    ],
                    after=[
                        'SEARCH (d.lang == "en" OR d.name==@query) AND '
                        '(PHRASE(d.content, "cats", "common_text") OR '
                        'LIKE(d.segmented_text, "%cats%") OR ANALYZER(LIKE(d.name, '
                        '"%cats%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%cats%"), "normalize") OR ANALYZER(LIKE(d.name, "%cats%"), '
                        '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%cats%"), '
                        '"normalize") OR LIKE(d.name, "%cats%")) OR '
                        '(PHRASE(d.content, "dogs", "common_text") OR '
                        'LIKE(d.segmented_text, "%dogs%") OR ANALYZER(LIKE(d.name, '
                        '"%dogs%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, '
                        '"%dogs%"), "normalize") OR ANALYZER(LIKE(d.name, "%dogs%"), '
                        '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%dogs%"), '
                        '"normalize") OR LIKE(d.name, "%dogs%")) FILTER '
                        'd.is_segmented != True'
                    ]
                )
            ]

    def test_lang_with_and_fails(self):
        with current_app().app_context():
            with pytest.raises(AttributeError, match="module 'search.constant' has no attribute 'CMD_AUTHOR'"):
                _, _, _ = self.invoke(query='lang:en cats AND dogs')

    def test_boolean_and_with_author_command_aql_condition_part(self, author_command):
        with current_app().app_context():
            aql_condition_part, _, _ = self.invoke(query='cats AND dogs')
            assert aql_condition_part == (
                '\n'
                '        SEARCH @query == 1 OR\n'
                '        (PHRASE(d.content, "cats", "common_text") OR '
                'ANALYZER(LIKE(d.segmented_text, "%cats%"), "normalize")) AND '
                '(PHRASE(d.content, "dogs", "common_text") OR ANALYZER(LIKE(d.segmented_text, '
                '"%dogs%"), "normalize")) FILTER d.is_segmented != True   AND (d.lang IN '
                "['en'] OR d.is_root==null) ")

    def test_list_authors_aql_condition_part(self):
        aql_condition_part, _, _ = self.invoke(query='list authors')
        assert aql_condition_part == (
            '\n'
            '    SEARCH (PHRASE(d.content, @query, "common_text")\n'
            '        OR PHRASE(d.name, @query, "common_text")\n'
            '        OR d.uid == @query\n'
            '    OR ANALYZER(LIKE(d.name, "%list authors%"), "normalize") ) FILTER '
            "d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null) "
        )

    def test_list_authors_bind_param(self):
        _, bind_param, _ = self.invoke(query='list authors')
        assert bind_param == {'lang': ['en'], 'query': ''}

    def test_list_authors_search_aql(self):
        _, _, search_aql = self.invoke(query='list authors')
        assert search_aql == LIST_AUTHORS

    def test_list_text_by_language_removes_aql_condition_part(self):
        with current_app().app_context():
            aql_condition_part, _, _ = self.invoke(query='list en')
            assert aql_condition_part == (
                '\n'
                '    SEARCH (PHRASE(d.content, @query, "common_text")\n'
                '        OR PHRASE(d.name, @query, "common_text")\n'
                '        OR d.uid == @query\n'
                '    OR ANALYZER(LIKE(d.name, "%list en%"), "normalize") ) FILTER '
                "d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null) "
            )

    def test_list_text_by_language_bind_param(self):
        with current_app().app_context():
            _, bind_param, _ = self.invoke(query='list en')
            assert bind_param == {'lang': 'en', 'query': 'list en'}

    def test_list_text_by_language_search_aql(self, with_iso_langauge_codes):
        with current_app().app_context():
            _, _, search_aql = self.invoke(query='list en')
            assert search_aql == (
                '\n'
                'FOR d IN text_contents\n'
                '    FILTER d.lang == @lang and (d.is_article == false || d.is_article == null)\n'
                '    SORT d.author_uid, d.uid\n'
                'RETURN {\n'
                '    lang: d.lang,\n'
                '    full_lang: d.full_lang,\n'
                '    uid: d.uid,\n'
                '    name: d.name,\n'
                '    author_uid: d.author_uid,\n'
                '    author: d.author,\n'
                '    is_segmented: d.is_bilara_text ? true : false,\n'
                "    content: 'content',\n"
                '    keyword: @query\n'
                '}\n'
            )

    def test_reference_filter(self):
        with current_app().app_context():
            _, _, search_aql = self.invoke(query='ref:foo')
            assert search_aql == (
                '\n'
                '        FOR d IN instant_volpage_search\n'
                '        SEARCH (PHRASE(d.volpage, @query, "common_text")\n'
                '                OR PHRASE(d.alt_volpage, @query, "common_text"))\n'
                '\n'
                '        SORT d.uid\n'
                '\n'
                '        LET translation_title = (\n'
                '            FOR name IN names\n'
                '                FILTER name.uid == d.uid AND name.lang == @lang\n'
                '                LIMIT 1\n'
                '                RETURN name.name\n'
                '        )[0]\n'
                '\n'
                '        LET root_title = (\n'
                '            FOR name IN names\n'
                '                FILTER name.uid == d.uid AND name.is_root == True\n'
                '                LIMIT 1\n'
                '                RETURN name.name\n'
                '        )[0]\n'
                '\n'
                '        LET all_reference = (\n'
                '            FOR tr IN text_references\n'
                '            FILTER tr.uid == d.uid\n'
                '            RETURN tr.volpage\n'
                '        )[0]\n'
                '\n'
                '        RETURN {\n'
                '            acronym: d.acronym,\n'
                '            uid: d.uid,\n'
                '            lang: d.lang,\n'
                '            name: translation_title ? translation_title : root_title,\n'
                '            all_reference: all_reference,\n'
                "            content: '',\n"
                "            segmented_text: '',\n"
                '        }\n'
                '        '
            )


class TestExtractQueryConditions:
    def test_empty_when_no_conditions(self):
        assert extract_query_conditions('ghosts') == dict()

    def test_extracts_author(self):
        # NOTE: This hits the line: del result['or']
        #       But not             del result['and']
        # Where does the OR come from?
        assert extract_query_conditions('by:sujato') == {'author': 'sujato'}

    def test_extracts_collection(self):
        assert extract_query_conditions('in:dn') == {'collection': 'dn'}

    def test_makes_a_complex_query_when_in_collection_with_keyword(self):
        assert extract_query_conditions('in:dn cat') == {'collection': 'dn', 'or': ['cat']}

    def test_extracts_or(self):
        assert extract_query_conditions('in:dn dog OR cat') == {'collection': 'dn', 'or': ['dog', 'cat']}

    def test_extracts_and(self):
        assert extract_query_conditions('in:dn dog OR cat') == {'collection': 'dn', 'or': ['dog', 'cat']}

    def test_or_missing_left_operand(self):
        assert extract_query_conditions('in:dn OR cat') == {'collection': 'dn', 'or': ['OR cat']}

    def test_or_missing_right_operand(self):
        assert extract_query_conditions('in:dn cat OR') == {'collection': 'dn', 'or': ['cat OR']}

    def test_or_alone(self):
        assert extract_query_conditions('in:dn OR') == {'collection': 'dn', 'or': ['OR']}


class TestIsComplexQuery:
    @pytest.mark.parametrize(
        'conditions,is_complex', [
            ({'author': 'sujato', 'or': ['dog', 'cat']}, True),
            ({'author': 'sujato', 'and': ['dog', 'cat']}, True),
            ({'author': 'sujato', 'and': ['dog', 'cat'], 'or': ['horse', 'lion']}, True),
        ]
    )
    def test_is_complex_query(self, conditions, is_complex):
        assert is_complex_query(conditions) is True

    @pytest.mark.parametrize(
        'conditions,is_complex', [
            (dict(), False),
            ({'author': 'sujato'}, False),
            ({'collection': 'dn'}, False),
            ({'author': 'sujato', 'collection': 'dn'}, False),
            ({'or': ['dog', 'cat']}, False),
            ({'and': ['dog', 'cat']}, False),
        ]
    )
    def test_is_not_complex_query(self, conditions, is_complex):
        assert is_complex_query(conditions) is False

    @pytest.mark.parametrize(
        'query,is_complex', [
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
    def test_from_query_conditions(self, query, is_complex):
        query_conditions = extract_query_conditions(query)
        assert is_complex_query(query_conditions) is is_complex


def test_complex_query_bind_params(query_param):
    query_param['query'] = 'by:sujato cat OR dog'
    bind_param = bind_params(query_param)
    assert bind_param == {'lang': 'en', 'query': 'by:sujato cat OR dog'}


class TestExtractRestKeywords:
    def test_adds_or_to_result(self):
        result = {}
        extract_rest_keywords(result, 'dog OR cat')
        assert result == {'or': ['dog', 'cat']}

    def test_adds_and_to_result(self):
        result = {}
        extract_rest_keywords(result, 'dog AND cat')
        assert result == {'and': ['dog', 'cat']}

    def test_adds_not_to_result(self):
        result = {}
        extract_rest_keywords(result, 'dog NOT cat')
        assert result == {'not': ['cat'], 'or': ['dog']} != {}

    def test_adds_empty_or_when_no_operator_keywords(self):
        result = {}
        param = 'by:sujato'
        extract_rest_keywords(result, param)
        assert result == {'or': ['']}

    def test_single_keyword_no_conditions(self):
        result = {}
        param = 'ghosts'
        extract_rest_keywords(result, param)
        assert result == {'or': ['ghosts']}

    def test_keywords_no_conditions(self):
        result = {}
        param = 'ghosts goblins witches'
        extract_rest_keywords(result, param)
        assert result == {'or': ['ghosts goblins witches']}


class TestGenerateAqlForVolpageFilter:
    def test_generates_aql(self):
        aql = volpage_filter_search_aql(possible_volpages=[
            'Mn II 244', 'Mn II 245', 'Mn II 243', 'PTS 2.246',
            'Mn II 246', 'Mn II 242', 'Mn II 248', 'Mn II 249',
            'Mn II 241', 'Mn II 247',
        ],
            first_part_of_volpage='Mn'
        )

        assert ('PHRASE(d.volpage, "Mn II 244", "common_text") OR '
                'PHRASE(d.alt_volpage, "Mn II 244", "common_text")') in aql


@pytest.mark.parametrize(
    'query,languages',
    [
        ('lang:en', ['en']),
        ('lang:en cats', ['en', 'cats']),
        ('lang:en lang:fr', ['en', 'fr']),
        ('lang:en lang:fr cats', ['en', 'fr', 'cats']),
    ]
)
def test_extract_lang_param(query, languages):
    assert extract_lang_param(query) == languages


def test_general_search_aql():
    assert sorted_search_aql('SOME AQL CONDITION', 10, 0) == (
        'FOR d IN instant_search SOME AQL CONDITION\n'
        'SORT\n'
        '        d.lang == @lang ? -1 : 1,\n'
        '        d.is_ebt == true ? -1 : d.is_ebt == false ? 1 : 0,\n'
        '        d.is_bilara == true ? -1 : 1,\n'
        '        d.is_segmented == false ? -1 : 1,\n'
        '        REGEX_REPLACE(d.uid, "([a-z-]+).*", "$1"),\n'
        '        // handling e.g. pli-tv-bu-vb-pj1 or pli-tv-pj1 UID with variable number of parts\n'
        '        REGEX_TEST(d.uid, "^[a-z]+(?:-[a-z-]+)+\\d+$") ?\n'
        '            TO_NUMBER(REGEX_REPLACE(d.uid, "^[a-z]+(?:-[a-z-]+)+(\\d+)$", "$1")) :\n'
        '\n'
        '        // Processing the numeric portion of a standard UID\n'
        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), \'.\')) == 0 ? 0 :\n'
        '            TO_NUMBER(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), ' "'.')[0]),\n"
        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), \'.\')) <= 1 ? 0 :\n'
        '            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), \'.\')[1], "([0-9]+).*", "$1")),\n'
        '        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), \'.\')) <= 2 ? 0 :\n'
        '            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), \'.\')[2], "([0-9]+).*", "$1"))\n'
        '    \n'
        'LIMIT 0, 10\n'
        '\n'
        '    return {\n'
        '        acronym: d.acronym,\n'
        '        uid: d.uid,\n'
        '        lang: d.lang,\n'
        '        full_lang: d.full_lang,\n'
        '        root_lang: d.root_lang,\n'
        '        name: d.name,\n'
        '        volpage: d.volpage,\n'
        '        author: d.author,\n'
        '        author_uid: d.author_uid,\n'
        '        author_short: d.author_short,\n'
        '        is_root: d.is_root,\n'
        '        heading: d.heading,\n'
        '        content: d.content,\n'
        '        segmented_uid: d.segmented_uid,\n'
        '        segmented_text: d.segmented_text,\n'
        '        is_segmented: d.is_segmented,\n'
        '        is_bilara_text: d.is_bilara_text,\n'
        '        param_lang: @lang,\n'
        '        root_uid: d.root_uid,\n'
        '        is_article: d.is_article,\n'
        '        param_query: @query\n'
        '    }\n'
        '    \n'
    )


class TestGenerateGeneralQueryAql:
    def invoke(self,
               query='ghosts', matchpartial='False', selected_languages=None
               ) -> tuple[str, str]:
        if selected_languages is None:
            selected_languages = ['en']
        return general_aql_condition_part(
            query=query,
            matchpartial=matchpartial,
            selected_languages=selected_languages,
        )

    def test_aql_condition_part(self):
        assert self.invoke() == (
            '\n'
            '    SEARCH (PHRASE(d.content, @query, "common_text")\n'
            '        OR PHRASE(d.name, @query, "common_text")\n'
            '        OR d.uid == @query\n'
            '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) FILTER '
            "d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null) "
        )

    def test_aql_condition_part_with_match_partial(self):
        not_matchpartial = self.invoke()
        matchpartial = self.invoke(matchpartial='true')
        assert changes(not_matchpartial, matchpartial) == [
            Replaced(
                before=[
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) '
                    "FILTER d.is_segmented != True   AND (d.lang IN ['en'] OR "
                    'd.is_root==null)'
                ],
                after=[
                    '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                    'LIKE(d.volpage, "%ghosts%") OR LIKE(d.name, "%ghosts%") OR '
                    'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
                    'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize")  '
                    'OR (LIKE(d.segmented_text, "%ghosts%") OR '
                    'LIKE(d.segmented_text, "%ghosts%"))) FILTER d.is_segmented '
                    "== True  AND (d.lang IN ['en'] OR d.is_root==null)"
                ]
            )
        ]

    def test_aql_condition_part_with_matchpartial_and_multiple_keywords(self):
        aql_condition_part = self.invoke(matchpartial='true', query='ghosts goblins')
        assert aql_condition_part == (
            '\n'
            '    SEARCH (PHRASE(d.content, @query, "common_text")\n'
            '        OR PHRASE(d.name, @query, "common_text")\n'
            '        OR d.uid == @query\n'
            '    OR ANALYZER(LIKE(d.name, "%ghosts goblins%"), "normalize") OR '
            'LIKE(d.volpage, "%ghosts goblins%") OR LIKE(d.name, "%ghosts goblins%") OR '
            'ANALYZER(LIKE(d.name, "%ghosts goblins%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts goblins%"), "normalize") OR '
            'ANALYZER(LIKE(d.name, "%ghosts goblins%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts goblins%"), "normalize")  OR '
            '(LIKE(d.segmented_text, "%ghosts goblins%") OR LIKE(d.segmented_text, '
            '"%ghosts goblins%"))) FILTER d.is_segmented == True  AND (d.lang IN [\'en\'] '
            'OR d.is_root==null) '
        )


@pytest.mark.parametrize(
    'matchpartial,aql', [
        ('true', ' FILTER d.is_segmented == True '),
        ('false', ' FILTER d.is_segmented != True  '),
        ('something', ' FILTER d.is_segmented != True  '),
    ]
)
def test_get_filter_part_for_aql(matchpartial, aql):
    assert get_filter_part_for_aql(matchpartial) == aql


def test_get_limit_part_for_aql():
    assert get_limit_part_for_aql(limit=10, offset=20) == 'LIMIT 20, 10'


@pytest.mark.parametrize(
    'selected_languages,aql', [
        (None, ''),
        (dict(), ''),
        ([], ''),
        (['en'], " AND (d.lang IN ['en'] OR d.is_root==null) "),
    ]
)
def test_lang_condition_for_aql(selected_languages, aql):
    assert get_lang_condition_for_aql(selected_languages) == aql


class TestSimpleQuery:
    @pytest.mark.parametrize(
        'query_str,query_type',
        [
            ('ghosts NOT ghouls', SimpleQueryType.CONTAINS_ONLY_NOT),
            ('ghosts AND ghouls', SimpleQueryType.CONTAINS_AND),
            ('ghosts OR ghouls', SimpleQueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND),
            ('lang:en ghosts', SimpleQueryType.IS_LANGUAGE),
            ('lang:en ghosts OR ghouls', SimpleQueryType.IS_LANGUAGE),
            ('四念处', SimpleQueryType.IS_CHINESE_WITHOUT_SPACES),
            ('四念处 四圣谛', SimpleQueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND),
            # FIXME: Should be IS_CHINESE_WITH_SPACES_WITH_AND
            ('四念处 AND 四圣谛', SimpleQueryType.CONTAINS_AND),
            ('by:sujato ghosts', SimpleQueryType.HAS_BY_FILTER),
            ('in:mn ghosts', SimpleQueryType.HAS_IN_FILTER),
            ('title:ghosts', SimpleQueryType.IS_TITLE),
            ('volpage:SN ii 4', SimpleQueryType.IS_VOLPAGE),
            ('list authors', SimpleQueryType.IS_LIST_AUTHORS),
            ('list en', SimpleQueryType.IS_LIST_LANGUAGE),
            ('list de', SimpleQueryType.IS_LIST_LANGUAGE),
            ('lang:en', SimpleQueryType.IS_LANGUAGE),
            ('lang:', SimpleQueryType.IS_LANGUAGE),
            ('lang:en lang:de', SimpleQueryType.IS_LANGUAGE),
        ]
    )
    def test_query_type(self, query_str, query_type):
        simple_query = SimpleQuery(query_str)
        assert simple_query.query_type() == query_type

    def test_is_chinese_with_spaces_without_and(self):
        simple_query = SimpleQuery('四念处 四圣谛')
        assert simple_query.is_chinese_with_spaces_without_and()
        simple_query = SimpleQuery('四念处 AND 四圣谛')
        assert not simple_query.is_chinese_with_spaces_without_and()

    def test_is_chinese_with_spaces_with_and(self):
        simple_query = SimpleQuery('四念处 四圣谛')
        assert not simple_query.is_chinese_with_spaces_with_and()
        simple_query = SimpleQuery('四念处 AND 四圣谛')
        assert simple_query.is_chinese_with_spaces_with_and()

    @pytest.mark.parametrize(
        'query,has_param',
        [
            ('lang:', False),
            ('lang:en', False),
            ('lang:en ghosts', True),
        ]
    )
    def test_has_lang_param(self, query, has_param):
        simple_query = SimpleQuery(query)
        assert simple_query.has_lang_param() == has_param


class TestGenerateAqlForSimpleQuery:
    @pytest.mark.parametrize(
        'query_in,query_out',
        [
            ('ghosts', 'ghosts'),
            ('by:sujato ghosts', 'sujato ghosts'),
            ('ref:xyz', 'xyz'),
            ('in:mn ghosts', 'mn ghosts'),
            ('list en', 'list en'),
            ('list authors', ''),
            ('title:ghosts', 'ghosts'),
            ('volpage:SN ii 4', 'SN ii 4'),
            ('volpage:sn ii 4', 'sn ii 4'),
            ('volpage:SN ii', 'SN ii'),
            ('volpage:S.II,236', 'Sn II 236'),
        ]
    )
    def test_updates_query(self, query_param, query_in, query_out):
        with current_app().app_context():
            query_param['query'] = query_in
            query = SimpleQuery(query_in)
            _ = generate_aql_for_simple_query('SEARCH AQL', 'AQL CONDITION PART', query_param, query)
            assert simple_query_bind_params(query_param, query)['query'] == query_out

    @pytest.mark.parametrize(
        'search_query,bind_lang',
        [
            ('ghosts', 'en'),
            ('by:sujato ghosts', 'en'),
            ('ref:xyz', 'en'),
            ('in:mn ghosts', 'en'),
            ('list de', 'de'),
            ('list authors', ['en']),
            ('title:ghosts', 'en'),
            ('volpage:SN ii 4', 'en'),
        ]
    )
    def test_bind_param_lang(self, with_iso_langauge_codes, query_param, search_query, bind_lang):
        with current_app().app_context():
            query_param['query'] = search_query
            query = SimpleQuery(search_query)
            _ = generate_aql_for_simple_query('SEARCH AQL', 'AQL CONDITION PART', query_param, query)
            assert simple_query_bind_params(query_param, query)['lang'] == bind_lang


class TestSimpleQueryBindParams:
    def test_query(self, with_iso_langauge_codes, query_param):
        query_str = 'ghosts'
        query_param['query'] = query_str
        query = SimpleQuery(query_str)
        assert simple_query_bind_params(query_param, query)['query'] == query_str

    @pytest.mark.parametrize(
        'query_str,language',
        [
            ('ghosts', 'en'),
            ('by:sujato ghosts', 'en'),
            ('ref:xyz', 'en'),
            ('in:mn ghosts', 'en'),
            ('list de', 'de'),
            ('list authors', ['en']),
            ('title:ghosts', 'en'),
            ('volpage:SN ii 4', 'en'),
        ]
    )
    def test_language(self, with_iso_langauge_codes, query_param, query_str, language):
        query_param['query'] = query_str
        query = SimpleQuery(query_str)
        assert simple_query_bind_params(query_param, query)['lang'] == language


class TestVolpageFilterDetails:
    @pytest.mark.parametrize(
        'query,volpages',
        [
            (
                    'volpage:SN ii 4',
                    ['PTS 2.4', 'SN ii 1', 'SN ii 2', 'SN ii 3', 'SN ii 4', 'SN ii 5', 'SN ii 6', 'SN ii 7']
            )
        ]
    )
    def test_possible_volpages(self, query_param, query, volpages):
        query_param['query'] = query
        query_obj = SimpleQuery(query)
        _, possible_volpages = volpage_filter_details(query_obj)
        possible_volpages.sort()
        assert possible_volpages == volpages

    @pytest.mark.parametrize(
        'query,first_part_of_volpage',
        [
            ('volpage:SN ii 4', 'SN'),
        ]
    )
    def test_first_part_of_volpage(self, query_param, query, first_part_of_volpage):
        query_param['query'] = query
        query_obj = SimpleQuery(query)
        actual, _ = volpage_filter_details(query_obj)
        assert actual == first_part_of_volpage


def test_standardization_volpage():
    assert standardization_volpage('Vin IV 4') == 'PTS 4.4'
    assert standardization_volpage('Vin I 4') == 'PTS 1.4'
    assert standardization_volpage('pts I 4') == 'PTS 1.4'
    assert standardization_volpage('D I 4') == 'PTS 1.4'
    assert standardization_volpage('d i 4') == 'PTS 1.4'


def test_roman_to_int():
    assert roman_to_int('I') == 1
    assert roman_to_int('II') == 2
    assert roman_to_int('III') == 3
    assert roman_to_int('IV') == 4
    assert roman_to_int('V') == 5
    assert roman_to_int('VI') == 6
    assert roman_to_int('VII') == 7
    assert roman_to_int('VIII') == 8
    assert roman_to_int('IX') == 9
    assert roman_to_int('X') == 10
    assert roman_to_int('XI') == 11
    assert roman_to_int('XII') == 12
    assert roman_to_int('XIII') == 13
    assert roman_to_int('XIV') == 14
    assert roman_to_int('XV') == 15
    assert roman_to_int('XVI') == 16
    assert roman_to_int('XVII') == 17
    assert roman_to_int('XVIII') == 18
    assert roman_to_int('XIX') == 19
    assert roman_to_int('XX') == 20
    assert roman_to_int('XXI') == 21
    assert roman_to_int('XXII') == 22
    assert roman_to_int('XXIII') == 23
    assert roman_to_int('XXIV') == 24
    assert roman_to_int('XXV') == 25
    assert roman_to_int('i') == 1
    assert roman_to_int('ii') == 2
    assert roman_to_int('iii') == 3
    assert roman_to_int('iv') == 4
    assert roman_to_int('v') == 5
    assert roman_to_int('vi') == 6
    assert roman_to_int('vii') == 7
    assert roman_to_int('viii') == 8
    assert roman_to_int('ix') == 9
    assert roman_to_int('x') == 10
    assert roman_to_int('xi') == 11
