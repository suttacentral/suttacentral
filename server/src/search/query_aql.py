from collections.abc import Callable
from dataclasses import dataclass

from unidecode import unidecode
from zhconv import convert as zhconv_convert

from common.arangodb import get_db
from search import constant
from search.boolean_query import get_not_part_for_aql, and_operator_aql_condition_part, extract_not_param, \
    not_operator_aql_condition_part
from search.chinese import is_chinese
from search.complex_query import complex_aql_condition_part
from search.general_query import general_aql_condition_part
from search.language_query import lang_filter_aql_condition_part, language_search_aql, get_lang_condition_for_aql
from search.list_authors import LIST_AUTHORS
from search.list_language import list_language_search_aql
from search.query_parser import QueryType, Query
from search.reference_query import reference_filter_search_aql
from search.search_aql import sorted_search_aql, unsorted_search_aql, get_filter_part_for_aql
from search.volpage_query import volpage_reference, volpage_filter_search_aql


@dataclass(frozen=True)
class SearchQueryAql:
    search_aql: str
    aql_condition_part: str
    bind_param: dict


def construct_search_query_aql(
        limit,
        matchpartial,
        offset,
        query,
        query_param,
        selected_languages
):
    query = Query(query_param['query'])
    aql = route_query(query.query_type(), query_param)
    return aql.aql_condition_part, aql.bind_param, aql.search_aql


def route_query(query_type: QueryType, query_param: dict) -> SearchQueryAql:
    routes: dict[QueryType, Callable[[dict], SearchQueryAql]] = {
        QueryType.IS_COMPLEX: complex_query_aql,
        QueryType.CONTAINS_ONLY_NOT: contains_only_not_aql,
        QueryType.CONTAINS_AND: contains_and_aql,
        QueryType.IS_CHINESE_WITHOUT_SPACES: chinese_without_spaces_aql,
        QueryType.HAS_BY_FILTER: author_aql,
        QueryType.IS_VOLPAGE: volpage_aql,
        QueryType.IS_REFERENCE: reference_aql,
        QueryType.IS_CHINESE_WITH_SPACES_WITH_AND: chinese_multi_keyword_with_and_aql,
        QueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND: chinese_multi_keyword_without_and,
        QueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND: with_or_but_not_langauge_aql,
        QueryType.HAS_IN_FILTER: collection_aql,
        QueryType.IS_TITLE: title_aql,
        QueryType.IS_LIST_AUTHORS: list_authors_aql,
        QueryType.IS_LIST_LANGUAGE: list_language_aql,
        QueryType.IS_LANGUAGE: language_aql,
        QueryType.GENERAL: general_aql,
    }
    return routes[query_type](query_param)


def complex_query_aql(query_param) -> SearchQueryAql:
    aql_condition_part = complex_aql_condition_part(query_param)
    search_aql = sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def contains_only_not_aql(query_param) -> SearchQueryAql:
    aql_condition_part = not_operator_aql_condition_part(query_param['query'], query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def contains_and_aql(query_param) -> SearchQueryAql:
    aql_condition_part = and_operator_aql_condition_part(query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def chinese_without_spaces_aql(query_param) -> SearchQueryAql:
    aql_condition_part = chinese_keywords_aql_condition_part(query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def author_aql(query_param) -> SearchQueryAql:
    aql_condition_part = author_filter_aql_condition_part()
    search_aql = sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {
        'query': query_param['query'][len(constant.CMD_IN):].lower(),
        'lang': query_param['lang']
    }
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def volpage_aql(query_param) -> SearchQueryAql:
    aql_condition_part = general_aql_condition_part(
        query_param['matchpartial'],
        query_param['query'],
        query_param['selected_languages'],
    )
    search_aql = volpage_filter_search_aql(query_param['query'])
    params = {
        'query': volpage_reference(query_param['query']),
        'lang': query_param['lang']
    }
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def reference_aql(query_param) -> SearchQueryAql:
    aql_condition_part = general_aql_condition_part(
        query_param['matchpartial'],
        query_param['query'],
        query_param['selected_languages'],
    )
    search_aql = reference_filter_search_aql()
    params = {
        'query': query_param['query'][len(constant.CMD_REFERENCE):].strip(),
        'lang': query_param['lang']
    }
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def chinese_multi_keyword_with_and_aql(query_param) -> SearchQueryAql:
    keywords = query_param['query'].split(constant.OPERATOR_AND)
    aql_condition_part = and_operator_aql_condition_part(keywords)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def chinese_multi_keyword_without_and(query_param) -> SearchQueryAql:
    keywords = query_param['query'].split(' ')
    aql_condition_part = multi_keyword_aql_condition_part(keywords, query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def with_or_but_not_langauge_aql(query_param) -> SearchQueryAql:
    keywords = query_param['query'].split(constant.OPERATOR_OR)
    aql_condition_part = multi_keyword_aql_condition_part(keywords, query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def collection_aql(query_param) -> SearchQueryAql:
    aql_condition_part = collection_filter_aql_condition_part()
    search_aql = language_search_aql(aql_condition_part, query_param)
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def title_aql(query_param) -> SearchQueryAql:
    aql_condition_part = title_filter_aql_condition_part()
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {
        'query': query_param['query'][len(constant.CMD_TITLE):],
        'lang': query_param['lang']
    }
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def list_authors_aql(query_param) -> SearchQueryAql:
    aql_condition_part = general_aql_condition_part(
        query_param['matchpartial'],
        query_param['query'],
        query_param['selected_languages'],
    )
    search_aql = LIST_AUTHORS
    params = {'query': '', 'lang': query_param['selected_languages']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def list_language_aql(query_param) -> SearchQueryAql:
    aql_condition_part = general_aql_condition_part(
        query_param['matchpartial'],
        query_param['query'],
        query_param['selected_languages'],
    )
    search_aql = list_language_search_aql()
    params = {
        'query': query_param['query'],
        'lang': list_language_lang_bind_param(query_param),
    }
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def language_aql(query_param) -> SearchQueryAql:
    aql_condition_part = lang_filter_aql_condition_part(query_param)
    search_aql = unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def general_aql(query_param) -> SearchQueryAql:
    aql_condition_part = general_aql_condition_part(query_param['matchpartial'], query_param['query'], query_param['selected_languages'])
    search_aql = sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
    params = {'query': query_param['query'], 'lang': query_param['lang']}
    return SearchQueryAql(
        search_aql=search_aql,
        aql_condition_part=aql_condition_part,
        bind_param=params,
    )


def list_language_lang_bind_param(query_param):
    language = query_param['query'].split(' ')[1]
    available_languages = language_iso_codes()
    if language in available_languages:
        return language
    return query_param['lang']


def language_iso_codes():
    return list(get_db().aql.execute('FOR l IN language RETURN l.iso_code'))


def multi_keyword_aql_condition_part(keywords, query_param):
    contains_special_command = any(cmd in query_param['query'] for cmd in [
        constant.CMD_LIST_AUTHORS, constant.CMD_VOLPAGE, constant.CMD_IN,
        constant.CMD_BY, constant.CMD_TITLE,
        constant.CMD_LANG, constant.CMD_REFERENCE, constant.CMD_LIST
    ])

    contains_special_operator = any(op in query_param['query'] for op in [
        constant.OPERATOR_NOT, constant.OPERATOR_AND, constant.OPERATOR_OR
    ])

    if contains_special_command or contains_special_operator:
        aql_condition_part = 'SEARCH @query == 1 OR '
    else:
        aql_condition_part = 'SEARCH PHRASE(d.content, @query, "common_text") OR\n'

    keyword_conditions = []
    for keyword in keywords:
        keyword_clean = keyword.split(constant.OPERATOR_NOT)[0].strip() if constant.OPERATOR_NOT in keyword else keyword

        condition = (
            f'(PHRASE(d.content, "{keyword_clean}", "common_text") OR '
            f'ANALYZER(LIKE(d.segmented_text, "%{keyword_clean.lower()}%"), "normalize")'
        )

        if unidecode(keyword_clean.lower()) != keyword_clean.lower() and not is_chinese(keyword_clean):
            condition += f' OR ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword_clean.lower())}%"), "normalize")'

        condition += ')'
        keyword_conditions.append(condition)

    if keyword_conditions:
        aql_condition_part += ' OR '.join(keyword_conditions)

    if not_keywords := extract_not_param(query_param['query']):
        aql_condition_part += get_not_part_for_aql(not_keywords)

    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    aql_condition_part += get_lang_condition_for_aql(query_param['selected_languages'])
    return aql_condition_part


def chinese_keywords(query):
    keywords = [
        zhconv_convert(query, 'zh-hant'),
        zhconv_convert(query, 'zh-hans')
    ]
    return keywords


def chinese_keywords_aql_condition_part(query_param):
    keywords = chinese_keywords(query_param['query'])
    aql_condition_part = '''
    SEARCH PHRASE(d.content, @query, "common_text") OR
    '''

    for keyword in keywords:
        aql_condition_part += (
            f'PHRASE(d.content, "{keyword}", "common_text") OR '
        )
    aql_condition_part = aql_condition_part[:-4]
    aql_condition_part += '\n'
    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    aql_condition_part += get_lang_condition_for_aql(query_param['selected_languages'])
    return aql_condition_part


def author_filter_aql_condition_part():
    return '''
        SEARCH d.author_uid == @query
        FILTER d.is_segmented == False AND d.author_uid != null
    '''


def title_filter_aql_condition_part():
    return '''
        SEARCH PHRASE(d.name, @query, "common_text")
        FILTER d.is_segmented == False
        '''


def collection_filter_aql_condition_part():
    return """
        FILTER (d.root_uid == @query OR @query in d.full_path)
        FILTER d.is_segmented == False
        FILTER d.author_uid != null
    """
