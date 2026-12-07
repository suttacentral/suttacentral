import pytest

from common.arangodb import get_db
from common.utils import current_app
from compare import changes, Replaced
from search.query_aql import construct_search_query_aql, extract_query_conditions, is_complex_query, \
    extract_rest_keywords, generate_aql_for_complex_query, prepare_and_generate_aql_for_volpage_filter, \
    generate_aql_for_volpage_filter, generate_aql_for_lang_filter, generate_general_query_aql, get_filter_part_for_aql, \
    get_limit_part_for_aql, get_lang_condition_for_aql, prepare_and_generate_aql_for_reference_filter, \
    generate_aql_by_collection, extract_lang_param, prepare_and_generate_aql_for_lang_filter, LIST_AUTHORS, \
    LIST_TEXT_BY_LANGUAGE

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
        'matchpartial': False,
        'offset': 0,
        'query': 'ghosts',
        'selected_languages': ['en']
    }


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

    def test_complex_query_with_chinese_keywords_using_and_operator(self):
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

    def test_list_text_by_language_search_aql(self):
        with current_app().app_context():
            get_db().collection('language').insert({'iso_code': 'en'})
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


class TestGenerateAqlForComplexQuery:
    def test_bind_param(self, query_param):
        query_conditions = {'author': 'sujato', 'or': ['cat', 'dog']}
        query_param['query'] = 'by:sujato cat OR dog'
        bind_param, _, _ = generate_aql_for_complex_query(query_conditions, query_param)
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


class TestPrepareAndGenerateAqlForVolpageFilter:
    @pytest.fixture
    def volpage_query_param(self, query_param) -> dict:
        query_param['query'] = 'volpage:M II 246'
        return query_param

    def test_returns_modified_query_param(self, volpage_query_param):
        new_query_param, _, _ = prepare_and_generate_aql_for_volpage_filter(
            search_aql='',
            aql_condition_part='',
            query_param=volpage_query_param
        )

        assert new_query_param['query'] == 'Mn II 246'

    def test_query_param_passed_is_also_changed(self, volpage_query_param):
        old_query_param = volpage_query_param.copy()

        _, _, _ = prepare_and_generate_aql_for_volpage_filter(
            search_aql='',
            aql_condition_part='',
            query_param=old_query_param
        )

        assert old_query_param['query'] == 'Mn II 246'

    def test_search_aql_param_is_unchanged(self, volpage_query_param):
        search_aql_param = 'abc123'

        _, _, _ = prepare_and_generate_aql_for_volpage_filter(
            search_aql=search_aql_param,
            aql_condition_part='',
            query_param=volpage_query_param
        )

        assert search_aql_param == 'abc123'

    def test_returned_aql_has_many_lines(self, volpage_query_param):
        _, search_aql_returned, _ = prepare_and_generate_aql_for_volpage_filter(
            search_aql='',
            aql_condition_part='',
            query_param=volpage_query_param
        )

        assert len(search_aql_returned.splitlines()) == 40

    def test_search_aql_unchanged_when_not_a_volpage_query(self, query_param):
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, search_aql_out, _ = prepare_and_generate_aql_for_volpage_filter(
            search_aql_in, aql_condition_part_in, query_param
        )

        assert search_aql_in == 'SOME SEARCH AQL'
        assert search_aql_out == 'SOME SEARCH AQL'

    def test_aql_condition_part_unchanged_when_not_a_volpage_query(self, query_param):
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'AQL_CONDITION_PART'

        _, _, aql_condition_part_out = prepare_and_generate_aql_for_volpage_filter(
            search_aql_in, aql_condition_part_in, query_param
        )

        assert aql_condition_part_in == 'AQL_CONDITION_PART'
        assert aql_condition_part_out == 'AQL_CONDITION_PART'

    def test_search_aql_discarded_when_volpage_query(self, volpage_query_param):
        _, search_aql_out, _ = prepare_and_generate_aql_for_volpage_filter(
            'SOME SEARCH AQL', 'SOME AQL CONDITION PART', volpage_query_param
        )

        assert 'SOME SEARCH AQL' not in search_aql_out

    def test_aql_condition_part_unchanged_when_volpage_query(self, volpage_query_param):
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, _, aql_condition_part_out = prepare_and_generate_aql_for_volpage_filter(
            'SOME SEARCH AQL', aql_condition_part_in, volpage_query_param
        )

        assert aql_condition_part_in == 'SOME AQL CONDITION PART'
        assert aql_condition_part_out == 'SOME AQL CONDITION PART'


class TestGenerateAqlForVolpageFilter:
    def test_generates_aql(self):
        aql = generate_aql_for_volpage_filter(possible_volpages=[
            'Mn II 244', 'Mn II 245', 'Mn II 243', 'PTS 2.246',
            'Mn II 246', 'Mn II 242', 'Mn II 248', 'Mn II 249',
            'Mn II 241', 'Mn II 247',
        ],
            first_part_of_volpage='Mn'
        )

        assert ('PHRASE(d.volpage, "Mn II 244", "common_text") OR '
                'PHRASE(d.alt_volpage, "Mn II 244", "common_text")') in aql


class TestPrepareAndGenerateAqlForReferenceFilter:
    @pytest.fixture
    def reference_query_param(self) -> dict:
        return {
            'lang': 'en',
            'limit': 10,
            'matchpartial': False,
            'offset': 0,
            'query': 'ref:abc123',
            'selected_languages': ['en']
        }

    @pytest.fixture
    def non_reference_query_param(self) -> dict:
        return {
            'lang': 'en',
            'limit': 10,
            'matchpartial': False,
            'offset': 0,
            'query': 'ghosts',
            'selected_languages': ['en']
        }

    def test_search_aql_unchanged_when_not_a_reference_query(self, non_reference_query_param):
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, search_aql_out, _ = prepare_and_generate_aql_for_reference_filter(
            search_aql_in, aql_condition_part_in, non_reference_query_param
        )

        assert search_aql_in == 'SOME SEARCH AQL'
        assert search_aql_out == 'SOME SEARCH AQL'

    def test_aql_condition_part_unchanged_when_not_a_reference_query(self, non_reference_query_param):
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'AQL_CONDITION_PART'

        _, _, aql_condition_part_out = prepare_and_generate_aql_for_reference_filter(
            search_aql_in, aql_condition_part_in, non_reference_query_param
        )

        assert aql_condition_part_in == 'AQL_CONDITION_PART'
        assert aql_condition_part_out == 'AQL_CONDITION_PART'

    def test_search_aql_discarded_when_reference_query(self, reference_query_param):
        _, search_aql_out, _ = prepare_and_generate_aql_for_reference_filter(
            'SOME SEARCH AQL', 'SOME AQL CONDITION PART', reference_query_param
        )

        assert 'SOME SEARCH AQL' not in search_aql_out

    def test_aql_condition_part_unchanged_when_reference_query(self, reference_query_param):
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, _, aql_condition_part_out = prepare_and_generate_aql_for_volpage_filter(
            'SOME SEARCH AQL', aql_condition_part_in, reference_query_param
        )

        assert aql_condition_part_in == 'SOME AQL CONDITION PART'
        assert aql_condition_part_out == 'SOME AQL CONDITION PART'


class TestPrepareAndGenerateAqlForLangFilter:
    def test_single_language_changes_nothing(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'
        query_param_out, search_aql_out, aql_condition_part_out = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )
        assert query_param_in == query_param_out
        assert search_aql_in == search_aql_out
        assert aql_condition_part_in == aql_condition_part_out

    def two_languages_does_not_change_query_param(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en lang:fr'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'
        query_param_out, _, _ = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )
        assert query_param_in == query_param_out

    def test_two_languages_changes_search_aql(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en lang:fr'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, search_aql_out, _ = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )
        assert changes(search_aql_in, search_aql_out) == [
            Replaced(
                before=['SOME SEARCH AQL'],
                after=[
                    'FOR d IN instant_search SEARCH (d.lang == "en" OR '
                    'd.name==@query) AND (PHRASE(d.content, "fr", "common_text") '
                    'OR LIKE(d.segmented_text, "%fr%") OR ANALYZER(LIKE(d.name, '
                    '"%fr%"), "normalize") OR ANALYZER(LIKE(d.segmented_text, '
                    '"%fr%"), "normalize") OR ANALYZER(LIKE(d.name, "%fr%"), '
                    '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%fr%"), '
                    '"normalize") OR LIKE(d.name, "%fr%")) FILTER d.is_segmented '
                    '!= True']
            )
        ]

    def test_two_languages_changes_aql_condition_part(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en lang:fr'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        _, _, aql_condition_part_out = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )
        assert changes(aql_condition_part_in, aql_condition_part_out) == [
            Replaced(
                before=['SOME AQL CONDITION PART'],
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

    def test_or_does_not_change_query_param(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en cats OR dogs'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        query_param_out, _, _ = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )

        assert query_param_in == query_param_out

    def test_and_does_not_change_query_param(self, query_param):
        query_param_in = query_param.copy()
        query_param_in['query'] = 'lang:en cats AND dogs'
        search_aql_in = 'SOME SEARCH AQL'
        aql_condition_part_in = 'SOME AQL CONDITION PART'

        query_param_out, _, _ = prepare_and_generate_aql_for_lang_filter(
            search_aql_in, aql_condition_part_in, query_param_in
        )

        assert query_param_in == query_param_out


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


class TestGenerateAqlForLangFilter:
    def test_aql_condition_part_when_or(self, query_param):
        _, aql_condition_part = generate_aql_for_lang_filter('en', ['ghosts', 'goblins'], 'OR', query_param)
        assert aql_condition_part == (
            'SEARCH (d.lang == "en" OR d.name==@query) AND (PHRASE(d.content, "ghosts", '
            '"common_text") OR LIKE(d.segmented_text, "%ghosts%") OR '
            'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR LIKE(d.name, '
            '"%ghosts%")) OR (PHRASE(d.content, "goblins", "common_text") OR '
            'LIKE(d.segmented_text, "%goblins%") OR ANALYZER(LIKE(d.name, "%goblins%"), '
            '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize") '
            'OR ANALYZER(LIKE(d.name, "%goblins%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize") OR LIKE(d.name, '
            '"%goblins%")) FILTER d.is_segmented != True  '
        )

    def test_aql_condition_part_when_and(self, query_param):
        _, aql_condition_part = generate_aql_for_lang_filter('en', ['ghosts', 'goblins'], 'AND', query_param)
        assert aql_condition_part == (
            'SEARCH (d.lang == "en" OR d.name==@query) AND (PHRASE(d.content, "ghosts", '
            '"common_text") OR LIKE(d.segmented_text, "%ghosts%") OR '
            'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%ghosts%"), "normalize") OR LIKE(d.name, '
            '"%ghosts%")) AND (PHRASE(d.content, "goblins", "common_text") OR '
            'LIKE(d.segmented_text, "%goblins%") OR ANALYZER(LIKE(d.name, "%goblins%"), '
            '"normalize") OR ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize") '
            'OR ANALYZER(LIKE(d.name, "%goblins%"), "normalize") OR '
            'ANALYZER(LIKE(d.segmented_text, "%goblins%"), "normalize") OR LIKE(d.name, '
            '"%goblins%")) FILTER d.is_segmented != True  '
        )


class TestGenerateGeneralQueryAql:
    def invoke(self,
               query='ghosts', limit=10, offset=0, matchpartial='False', selected_languages=None
               ) -> tuple[str, str]:
        if selected_languages is None:
            selected_languages = ['en']
        return generate_general_query_aql(
            query=query,
            limit=limit,
            offset=offset,
            matchpartial=matchpartial,
            selected_languages=selected_languages,
        )

    @pytest.fixture
    def simple_query_full_aql(self) -> str:
        return self.invoke()[0]

    @pytest.fixture
    def simple_query_aql_condition_part(self) -> str:
        return self.invoke()[1]

    def test_aql_condition_part(self, simple_query_aql_condition_part):
        assert simple_query_aql_condition_part == (
            '\n'
            '    SEARCH (PHRASE(d.content, @query, "common_text")\n'
            '        OR PHRASE(d.name, @query, "common_text")\n'
            '        OR d.uid == @query\n'
            '    OR ANALYZER(LIKE(d.name, "%ghosts%"), "normalize") ) FILTER '
            "d.is_segmented != True   AND (d.lang IN ['en'] OR d.is_root==null) "
        )

    def test_aql_condition_part_with_match_partial(self, simple_query_aql_condition_part):
        _, aql_condition_part = self.invoke(matchpartial='true')
        assert changes(simple_query_aql_condition_part, aql_condition_part) == [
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
        _, aql_condition_part = self.invoke(matchpartial='true', query='ghosts goblins')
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
