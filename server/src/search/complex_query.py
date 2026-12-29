from unidecode import unidecode
from zhconv import convert as zhconv_convert

from search.chinese import extend_chinese_keywords, is_chinese
from search.language_query import get_lang_condition_for_aql
from search.boolean_query import get_not_part_for_aql
from search.query_conditions import extract_query_conditions
from search.search_aql import get_filter_part_for_aql


def complex_aql_condition_part(query_param):
    query_conditions = extract_query_conditions(query_param['query'])

    if not is_chinese_ex(query_conditions):
        aql_condition_part = '''
        SEARCH ((PHRASE(d.content, @query, "common_text") OR
        '''

        if 'or' in query_conditions:
            keyword_list = query_conditions['or']
            keyword_list = extend_chinese_keywords(keyword_list, query_conditions)
            for keyword in keyword_list:
                aql_condition_part += (
                    f'(PHRASE(d.content, "{keyword}", "common_text") OR '
                    f'LIKE(d.segmented_text, "%{keyword}%") OR '
                    f'ANALYZER(LIKE(d.segmented_text, "%{keyword.lower()}%"), "normalize") OR '
                    f'ANALYZER(LIKE(d.name, "%{keyword.lower()}%"), "normalize") OR '
                    f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                    f'ANALYZER(LIKE(d.name, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                    f'd.uid == "{keyword}" OR '
                    f'PHRASE(d.name,  "{keyword}", "common_text")) OR '
                )

            aql_condition_part = aql_condition_part[:-4]

        if 'and' in query_conditions:
            for keyword in query_conditions['and']:
                aql_condition_part += (
                    f'(PHRASE(d.content, "{keyword}", "common_text") OR '
                    f'ANALYZER(LIKE(d.segmented_text, "%{keyword.lower()}%"), "normalize") OR '
                    f'ANALYZER(LIKE(d.segmented_text, "%{unidecode(keyword.lower())}%"), "normalize") OR '
                    f'LIKE(d.segmented_text, "%{keyword}%")) AND '
                )
            aql_condition_part = aql_condition_part[:-5]

        if 'not' in query_conditions:
            aql_condition_part += get_not_part_for_aql(query_conditions['not'])

        aql_condition_part += '''
        )
        ''' + add_author_condition_to_aql(query_conditions) + '''
        )
        '''
    else:
        aql_condition_part = '''
            LET cjk_tokens = TOKENS(d.content, 'cjk_ngram')
            FILTER @query == @query AND
        '''

        or_conditions = generate_conditions(query_conditions, 'or')
        and_conditions = generate_conditions(query_conditions, 'and')

        if or_conditions:
            aql_condition_part += ' OR '.join(or_conditions)

        if and_conditions:
            if or_conditions:
                aql_condition_part += ' AND '
            aql_condition_part += ' AND '.join(and_conditions)

    aql_condition_part += get_filter_part_for_aql(query_param['matchpartial'])
    aql_condition_part += get_lang_condition_for_aql(query_param['selected_languages'])
    aql_condition_part += add_collection_condition_to_aql(
        query_conditions)
    return aql_condition_part


def is_chinese_ex(query_conditions):
    keyword_list = []
    if 'or' in query_conditions:
        keyword_list = query_conditions['or']
    if 'and' in query_conditions:
        keyword_list = query_conditions['and']
    return any(is_chinese(keyword) for keyword in keyword_list)


def add_author_condition_to_aql(condition_combination):
    if 'author' not in condition_combination:
        return ''
    author = condition_combination['author']
    return f'AND (d.author_uid == "{author}") '


def generate_conditions(query_conditions, operator):
    conditions = []
    if operator in query_conditions:
        keyword_list = query_conditions[operator]
        for keyword in keyword_list:
            zh_hant_keyword = zhconv_convert(keyword, 'zh-hant')
            zh_hans_keyword = zhconv_convert(keyword, 'zh-hans')
            conditions.append(
                f'(CONTAINS(cjk_tokens, "{zh_hant_keyword}") OR CONTAINS(cjk_tokens, "{zh_hans_keyword}"))')
    return conditions


def add_collection_condition_to_aql(condition_combination):
    if 'collection' not in condition_combination:
        return ''

    collection = condition_combination['collection'].lower()
    if collection == 'ebs':
        return add_in_ebs_condition_to_aql()

    if collection == 'ebt':
        return add_in_ebt_condition_to_aql()

    if collection == 'ebct':
        return add_in_ebct_condition_to_aql()

    if collection == 'article':
        return add_in_article_condition_to_aql()

    return (
        f'FILTER (d.root_uid == "{collection}" OR '
        f'"{collection}" IN d.full_path) '
    )


def add_in_article_condition_to_aql():
    return 'FILTER (d.is_article == true AND d.uid != "interface") '


def add_in_ebct_condition_to_aql():
    return 'FILTER (d.is_ebct == true) '


def add_in_ebt_condition_to_aql():
    return 'FILTER (d.is_ebt == true) '


def add_in_ebs_condition_to_aql():
    return 'FILTER (d.is_ebs == true) '
