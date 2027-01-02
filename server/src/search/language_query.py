import re

from unidecode import unidecode

from search import constant
from search.search_aql import get_filter_part_for_aql, AQL_INSTANT_SEARCH_FIRST_PART, get_limit_part_for_aql, \
    get_return_part_for_aql


def language_search_aql(aql_condition_part, query_param):
    return (
            AQL_INSTANT_SEARCH_FIRST_PART +
            aql_condition_part + '\n' +
            get_lang_condition_for_aql(query_param['selected_languages']) + '\n' +
            get_limit_part_for_aql(query_param['limit'], query_param['offset']) + '\n' +
            get_return_part_for_aql(True) + '\n'
    )


def lang_filter_aql_condition_part(query_param):
    lang_param = extract_lang_param(query_param['query'])
    lang = lang_param[0]
    keyword_list, operator = lang_filter_details(lang_param)
    aql_condition_part = f'SEARCH (d.lang == "{lang}" OR d.name==@query) AND '
    if operator == 'OR':
        for keyword in keyword_list:
            aql_condition_part += (
                f'(PHRASE(d.content, "{keyword}", "common_text") OR '
                f'LIKE(d.segmented_text, "%{keyword}%") OR '
                f'ANALYZER(LIKE(d.name, "%{keyword.lower()}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.segmented_text, "%{keyword.lower()}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.name, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                f'LIKE(d.name, "%{keyword}%")) OR '
            )
        aql_condition_part = aql_condition_part[:-4]

    if operator == 'AND':
        for keyword in keyword_list:
            aql_condition_part += (
                f'(PHRASE(d.content, "{keyword}", "common_text") OR '
                f'LIKE(d.segmented_text, "%{keyword}%") OR '
                f'ANALYZER(LIKE(d.name, "%{keyword.lower()}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.segmented_text, "%{keyword.lower()}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.name, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                f'LIKE(d.name, "%{keyword}%")) AND '
            )
        aql_condition_part = aql_condition_part[:-5]

    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    return aql_condition_part


def lang_filter_details(lang_param):
    keyword = lang_param[1]
    operator = 'OR'
    keyword_list = []
    if constant.OPERATOR_OR in keyword:
        keyword_list = keyword.split(constant.OPERATOR_OR)
    elif constant.OPERATOR_AND in keyword:
        keyword_list = keyword.split(constant.OPERATOR_AND)
        operator = 'AND'
    else:
        keyword_list.append(keyword)
    return keyword_list, operator


def get_lang_condition_for_aql(selected_languages):
    if isinstance(selected_languages, list) and len(selected_languages) > 0:
        return f' AND (d.lang IN {selected_languages} OR d.is_root==null) '
    else:
        return ''


def extract_lang_param(query_string):
    chunks = re.split(f"({constant.CMD_LANG}[a-z]+)\\s+", query_string)
    chunks = [c for c in chunks if c]
    return [c[len(constant.CMD_LANG):] if c.startswith(constant.CMD_LANG) else c for c in chunks]
