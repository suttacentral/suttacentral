import re

from unidecode import unidecode

from search import constant
from search.chinese import is_chinese
from search.language_query import get_lang_condition_for_aql
from search.search_aql import get_filter_part_for_aql


def get_not_part_for_aql(keyword):
    return f' AND NOT (PHRASE(d.content, "{keyword}", "common_text") OR ' \
           f'PHRASE(d.name,  "{keyword}", "common_text") OR ' \
           f'd.uid ==  "{keyword}" OR ' \
           f'ANALYZER(LIKE(d.segmented_text, "%{keyword.lower()}%"), "normalize") OR ' \
           f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword.lower())}%"), "normalize") OR ' \
           f'LIKE(d.segmented_text, "%{keyword}%")) '


def and_operator_aql_condition_part(query_param):
    keywords = query_param['query'].split(constant.OPERATOR_AND)
    contains_special_command = any(cmd in query_param['query'] for cmd in [
        constant.CMD_LIST_AUTHORS, constant.CMD_VOLPAGE, constant.CMD_IN,
        # FIXME: CMD_AUTHOR does not exist so the request crashes here.
        constant.CMD_AUTHOR, constant.CMD_BY, constant.CMD_TITLE,
        constant.CMD_LANG, constant.CMD_REFERENCE, constant.CMD_LIST
    ])

    contains_special_operator = any(op in query_param['query'] for op in [
        constant.OPERATOR_NOT, constant.OPERATOR_AND, constant.OPERATOR_OR
    ])

    if contains_special_command or contains_special_operator:
        aql_condition_part = '''
        SEARCH @query == 1 OR
        '''
    else:
        aql_condition_part = '''
        SEARCH PHRASE(d.content, @query, "common_text") OR
        '''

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
        aql_condition_part += ' AND '.join(keyword_conditions)

    if not_keywords := extract_not_param(query_param['query']):
        aql_condition_part += get_not_part_for_aql(not_keywords)

    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    aql_condition_part += get_lang_condition_for_aql(query_param['selected_languages'])
    return aql_condition_part


def extract_not_param(query_string):
    if not_match := re.search(r'NOT\s(\w+)', query_string):
        return not_match[1]
    else:
        return None


def not_operator_aql_condition_part(keywords, query_param):
    aql_condition_part = '''
    SEARCH 1==@query OR
    '''

    keyword_exclude_not = keywords.split(constant.OPERATOR_NOT)[0]
    aql_condition_part += (
        f'(PHRASE(d.content, "{keyword_exclude_not}", "common_text") OR '
        f'ANALYZER(LIKE(d.segmented_text, "%{keyword_exclude_not.lower()}%"), "normalize") OR '
        f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword_exclude_not.lower())}%"), "normalize") OR '
        f'LIKE(d.segmented_text, "%{keyword_exclude_not}%")) '
    )

    if not_keywords := extract_not_param(query_param['query']):
        aql_condition_part += get_not_part_for_aql(not_keywords)

    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    aql_condition_part += get_lang_condition_for_aql(query_param['selected_languages'])
    return aql_condition_part
