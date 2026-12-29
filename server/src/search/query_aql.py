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
from search.volpage_query import volpage_reference, volpage_filter_details, volpage_filter_search_aql


def language_iso_codes():
    return list(get_db().aql.execute('FOR l IN language RETURN l.iso_code'))


def construct_search_query_aql(
        limit,
        matchpartial,
        offset,
        query,
        query_param,
        selected_languages
):
    query = Query(query_param['query'])
    bind_param = bind_params(query_param, query)
    aql_condition_part = aql_condition_part_builder(matchpartial, query, query_param, selected_languages)
    search_aql = search_aql_builder(aql_condition_part, query, query_param)

    return aql_condition_part, bind_param, search_aql


def bind_params(query_param, query):
    return {
        'query': bind_param_query(query),
        'lang': bind_param_lang(query, query_param)
    }


def bind_param_query(query) -> str:
    match query.query_type():
        case QueryType.HAS_BY_FILTER:
            return query.query_string[len(constant.CMD_BY):]
        case QueryType.IS_REFERENCE:
            return query.query_string[len(constant.CMD_REFERENCE):].strip()
        case QueryType.HAS_IN_FILTER:
            return query.query_string[len(constant.CMD_IN):].lower()
        case QueryType.IS_TITLE:
            return query.query_string[len(constant.CMD_TITLE):]
        case QueryType.IS_LIST_AUTHORS:
            return ''
        case QueryType.IS_VOLPAGE:
            return volpage_reference(query.query_string)
        case _:
            return query.query_string


def bind_param_lang(query, query_param):
    match query.query_type():
        case QueryType.IS_LIST_AUTHORS:
            return query_param['selected_languages']
        case QueryType.IS_LIST_LANGUAGE:
            language = query_param['query'].split(' ')[1]
            available_languages = language_iso_codes()
            if language in available_languages:
                return language
            return query_param['lang']
        case _:
            return query_param['lang']


def aql_condition_part_builder(matchpartial, query, query_param, selected_languages):
    match query.query_type():
        case QueryType.IS_COMPLEX:
            return complex_aql_condition_part(query_param)
        case QueryType.CONTAINS_ONLY_NOT:
            return not_operator_aql_condition_part(query_param['query'], query_param)
        case QueryType.CONTAINS_AND:
            return and_operator_aql_condition_part(query_param)
        case QueryType.IS_CHINESE_WITHOUT_SPACES:
            return chinese_keywords_aql_condition_part(query_param)
        case QueryType.HAS_BY_FILTER:
            # All author queries are complex, so we never get to here.
            return author_filter_aql_condition_part()
        case QueryType.IS_CHINESE_WITH_SPACES_WITH_AND:
            # We've already returned CONTAINS_AND, so we don't get to here.
            keywords = query_param['query'].split(constant.OPERATOR_AND)
            return and_operator_aql_condition_part(keywords)
        case QueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND:
            keywords = query_param['query'].split(' ')
            return multi_keyword_aql_condition_part(keywords, query_param)
        case QueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND:
            keywords = query_param['query'].split(constant.OPERATOR_OR)
            return multi_keyword_aql_condition_part(keywords, query_param)
        case QueryType.HAS_IN_FILTER:
            return collection_filter_aql_condition_part()
        case QueryType.IS_TITLE:
            return title_filter_aql_condition_part()
        case QueryType.IS_LANGUAGE:
            return lang_filter_aql_condition_part(query, query_param)
        case _:
            return general_aql_condition_part(matchpartial, query.query_string, selected_languages)


def search_aql_builder(aql_condition_part, query, query_param):
    match query.query_type():
        case QueryType.IS_COMPLEX:
            return sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.CONTAINS_ONLY_NOT:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.CONTAINS_AND:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.IS_CHINESE_WITHOUT_SPACES:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.HAS_BY_FILTER:
            # All author queries are complex, so we never get to here.
            return sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.IS_VOLPAGE:
            first_part_of_volpage, possible_volpages = volpage_filter_details(query)
            return volpage_filter_search_aql(possible_volpages, first_part_of_volpage)
        case QueryType.IS_REFERENCE:
            return reference_filter_search_aql()
        case QueryType.IS_CHINESE_WITH_SPACES_WITH_AND:
            # We've already returned CONTAINS_AND, so we don't get to here.
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.IS_CHINESE_WITH_SPACES_WITHOUT_AND:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.HAS_OR_BUT_NOT_LANGUAGE_COMMAND:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.HAS_IN_FILTER:
            return language_search_aql(aql_condition_part, query_param)
        case QueryType.IS_LIST_AUTHORS:
            return LIST_AUTHORS
        case QueryType.IS_TITLE:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.IS_LIST_LANGUAGE:
            return list_language_search_aql()
        case QueryType.IS_LANGUAGE:
            return unsorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case QueryType.GENERAL:
            return sorted_search_aql(aql_condition_part, query_param['limit'], query_param['offset'])
        case _:
            raise Exception('Unknown QueryType')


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


