AQL_INSTANT_SEARCH_FIRST_PART = 'FOR d IN instant_search '


def sorted_search_aql(aql_condition_part, limit, offset):
    return (
            AQL_INSTANT_SEARCH_FIRST_PART +
            aql_condition_part + '\n' +
            get_sort_part_for_aql() + '\n' +
            get_limit_part_for_aql(limit, offset) + '\n' +
            get_return_part_for_aql(True) + '\n'
    )


def unsorted_search_aql(aql_condition_part, limit, offset):
    return (
            AQL_INSTANT_SEARCH_FIRST_PART +
            aql_condition_part + '\n' +
            get_limit_part_for_aql(limit, offset) + '\n' +
            get_return_part_for_aql(True) + '\n'
    )


def get_filter_part_for_aql(matchpartial):
    return ' FILTER d.is_segmented == True ' if matchpartial == 'true' else ' FILTER d.is_segmented != True  '


def get_sort_part_for_aql():
    return '''SORT
        d.lang == @lang ? -1 : 1,
        d.is_ebt == true ? -1 : d.is_ebt == false ? 1 : 0,
        d.is_bilara == true ? -1 : 1,
        d.is_segmented == false ? -1 : 1,
        REGEX_REPLACE(d.uid, "([a-z-]+).*", "$1"),
        // handling e.g. pli-tv-bu-vb-pj1 or pli-tv-pj1 UID with variable number of parts
        REGEX_TEST(d.uid, "^[a-z]+(?:-[a-z-]+)+\\d+$") ?
            TO_NUMBER(REGEX_REPLACE(d.uid, "^[a-z]+(?:-[a-z-]+)+(\\d+)$", "$1")) :

        // Processing the numeric portion of a standard UID
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) == 0 ? 0 :
            TO_NUMBER(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[0]),
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) <= 1 ? 0 :
            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[1], "([0-9]+).*", "$1")),
        LENGTH(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')) <= 2 ? 0 :
            TO_NUMBER(REGEX_REPLACE(SPLIT(REGEX_REPLACE(d.uid, "[a-z-]+(.*)", "$1"), '.')[2], "([0-9]+).*", "$1"))
    '''


def get_limit_part_for_aql(limit, offset):
    return f'LIMIT {offset}, {limit}'


def get_return_part_for_aql(include_content=True):
    aql = '''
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
        content: 'content',
        segmented_uid: d.segmented_uid,
        segmented_text: d.segmented_text,
        is_segmented: d.is_segmented,
        is_bilara_text: d.is_bilara_text,
        param_lang: @lang,
        root_uid: d.root_uid,
        is_article: d.is_article,
        param_query: @query
    }
    '''
    if include_content:
        aql = aql.replace('\'content\'', 'd.content')
    return aql
