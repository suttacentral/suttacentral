from unidecode import unidecode

from search.language_query import get_lang_condition_for_aql
from search.search_aql import get_filter_part_for_aql


def general_aql_condition_part(matchpartial, query, selected_languages):
    aql_condition_part = '''
    SEARCH (PHRASE(d.content, @query, "common_text")
        OR PHRASE(d.name, @query, "common_text")
        OR d.uid == @query
    '''
    aql_condition_part += f'OR ANALYZER(LIKE(d.name, "%{query.lower()}%"), "normalize") '

    if matchpartial == 'true':
        aql_condition_part += (
            f'OR LIKE(d.volpage, "%{query}%") '
            f'OR LIKE(d.name, "%{query}%") '
            f'OR ANALYZER(LIKE(d.name, "%{query.lower()}%"), "normalize") '
            f'OR ANALYZER(LIKE(d.segmented_text, "%{query.lower()}%"), "normalize") '
            f'OR ANALYZER(LIKE(d.name, "%{unidecode(query.lower())}%"), "normalize") '
            f'OR ANALYZER(LIKE(d.segmented_text, "%{unidecode(query.lower())}%"), "normalize") '
        )
        if possible_pali_words := [query]:
            aql_condition_part += ''' OR ('''
            for pali_word in possible_pali_words:
                aql_condition_part += (
                    f'LIKE(d.segmented_text, "%{pali_word}%") OR '
                    f'LIKE(d.segmented_text, "%{unidecode(pali_word)}%") OR '
                )
            aql_condition_part = aql_condition_part[:-4]
            aql_condition_part += '''))'''
    else:
        aql_condition_part += ''')'''

    aql_condition_part += get_filter_part_for_aql(matchpartial)
    aql_condition_part += get_lang_condition_for_aql(selected_languages)
    return aql_condition_part
