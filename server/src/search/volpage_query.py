import re

from search import constant
from search.query_parser import Query


def volpage_reference(query_string: str) -> str:
    reference = query_string[len(constant.CMD_VOLPAGE):].strip()
    reference = re.sub(r'[^a-zA-Z0-9]', ' ', reference)
    reference = re.sub(r"^([asmdASMD])\s", r"\1n ", reference)
    return reference


def volpage_filter_details(query: Query):
    vol_page_number = query.volpage_number()
    reference = volpage_reference(query.query_string)
    first_part_of_volpage = reference.split(' ')[0] if ' ' in reference else ''

    possible_volpages = []
    if vol_page_number is not None:
        vol_page_no = re.search(r'\d+', reference).group()
        possible_volpages.extend(
            reference.split(vol_page_no)[0] + str(i)
            for i in range(int(vol_page_no) - 5, int(vol_page_no) + 4)
            if i > 0
        )
    else:
        possible_volpages.append(query)

    standardized_volpages = standardization_volpage(reference)
    if not re.search(r'\d+', standardized_volpages):
        first_part_of_volpage = ''

    possible_volpages.append(standardized_volpages)
    possible_volpages = list(set(possible_volpages))

    return first_part_of_volpage, possible_volpages


def volpage_filter_search_aql(query):
    first_part_of_volpage, possible_volpages = volpage_filter_details(query)

    aql = '''
    FOR d IN instant_volpage_search
    SEARCH (PHRASE(d.volpage, @query, "common_text")
        OR PHRASE(d.alt_volpage, @query, "common_text") OR
    '''

    for volpage in possible_volpages:
        aql += (
            f'PHRASE(d.volpage, "{volpage}", "common_text") OR '
            f'PHRASE(d.alt_volpage, "{volpage}", "common_text") OR '
        )
    aql = aql[:-4]

    aql += '''
    )
    SORT d.uid
    '''
    if first_part_of_volpage:
        aql += f' FILTER STARTS_WITH(d.uid, "{first_part_of_volpage.lower()}")'
    aql += '''
    LET translation_title = (
        FOR name IN names
            FILTER name.uid == d.uid AND name.lang == @lang
            LIMIT 1
            RETURN name.name
    )[0]

    LET root_title = (
        FOR name IN names
            FILTER name.uid == d.uid AND name.is_root == True
            LIMIT 1
            RETURN name.name
    )[0]

    LET all_reference = (
        FOR tr IN text_references
        FILTER tr.uid == d.uid
        RETURN tr.volpage
    )[0]

    RETURN {
        acronym: d.acronym,
        uid: d.uid,
        lang: d.lang,
        name: translation_title ? translation_title : root_title,
        volpage: d.volpage,
        alt_volpage: d.alt_volpage,
        all_reference: all_reference,
        content: '',
        segmented_text: '',
    }
    '''

    return aql


def standardization_volpage(volpage):
    parts = volpage.split()
    if len(parts) < 3:
        return volpage
    parts[0] = "PTS "
    parts[1] = roman_to_int(parts[1])
    parts[2] = f".{parts[2]}"
    return "{}{}{}".format(*parts)


def roman_to_int(roman):
    roman_dict = {
        "I": 1,
        "V": 5,
        "X": 10,
        "L": 50,
        "C": 100,
        "D": 500,
        "M": 1000
    }
    result = 0
    for i in range(len(roman)):
        if (
                i == len(roman) - 1 or
                roman_dict[roman[i].upper()] >= roman_dict[roman[i + 1].upper()]
        ):
            if roman[i].upper() in roman_dict:
                result += roman_dict[roman[i].upper()]
        elif roman[i].upper() in roman_dict:
            result -= roman_dict[roman[i].upper()]
    return result
