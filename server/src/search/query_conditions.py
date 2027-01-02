import re

from search import constant


def extract_query_conditions(param):
    param = re.sub(r'(\w+): ', r'\1:', param)
    result = {}
    author = re.search(f"{constant.CMD_BY}([\w-]+)", param)
    if author:
        result["author"] = author[1].strip()
    collection = re.search(f"{constant.CMD_IN}([\w-]+)", param)
    if collection:
        result["collection"] = collection[1].strip()

    if author or collection:
        extract_rest_keywords(result, param)

    if 'or' in result and len(result['or']) == 1 and result['or'][0] == '':
        del result['or']

    if 'and' in result and len(result['and']) == 1 and result['and'][0] == '':
        del result['and']

    return result


def extract_rest_keywords(result, param):
    """
    Note:
        This assumes only a single author filter is specified.  This function
        will silently clobber any additional author filters.  Ditto for
        collection.  Update extract_query_conditions if/when we want to handle
        multiple authors or collections, or raise an error when #2978 exists.
    """
    rest_param = ''
    param_tokens = param.split()
    for term in param.split():
        if term.startswith(constant.CMD_BY) or term.startswith(constant.CMD_IN):
            param_tokens.remove(term)
    rest_param = ' '.join(param_tokens)

    # if (
    #     not rest_param.startswith("'")
    #     and not rest_param.startswith('"')
    #     and 'OR' not in rest_param
    #     and 'AND' not in rest_param
    #     and 'NOT' not in rest_param
    #     and ' ' in rest_param
    # ):
    #     rest_param = rest_param.replace(' ', ' AND ')

    # if (rest_param.startswith("'") or rest_param.startswith('"')):
    #     rest_param = rest_param[1:-1]

    if 'OR' in rest_param:
        operator = constant.OPERATOR_OR
        _extract_params_by_operator(rest_param, operator, result, "or")
    elif 'AND' in rest_param:
        operator = constant.OPERATOR_AND
        _extract_params_by_operator(rest_param, operator, result, "and")
    elif 'NOT' in rest_param:
        or_param_list = [rest_param.split('NOT')[0].strip()]
        not_param_list = [rest_param.split('NOT')[1].strip()]
        result["or"] = or_param_list
        result["not"] = not_param_list
    else:
        or_param_list = [rest_param.strip()]
        result["or"] = or_param_list


def _extract_params_by_operator(rest_param, operator, result, key):
    param_list = rest_param.split(operator)
    param_list = [x.strip() for x in param_list]
    result[key] = param_list
