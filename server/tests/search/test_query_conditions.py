from search.query_conditions import extract_query_conditions, extract_rest_keywords


def test_extract_param():
    assert extract_query_conditions('in:sn by:sujato cat') == {"collection": "sn", "author": "sujato", "or": ["cat"]}
    assert extract_query_conditions('cat in:sn by:sujato') == {"collection": "sn", "author": "sujato", "or": ["cat"]}
    assert extract_query_conditions('in:an by:sujato dog') == {"collection": "an", "author": "sujato", "or": ["dog"]}
    assert extract_query_conditions('by:sujato dog in:an') == {"collection": "an", "author": "sujato", "or": ["dog"]}
    # assert extract_query_conditions('in:dn by:sujato "root of suffering"') == {"collection": "dn", "author": "sujato", "or": ["root of suffering"]}
    # assert extract_query_conditions('in:dn by:sujato root of suffering') == {"collection": "dn", "author": "sujato", "and": ["root", "of", "suffering"]}
    assert extract_query_conditions('in:dn by:sujato root of suffering') == {"collection": "dn", "author": "sujato",
                                                                             "or": ["root of suffering"]}
    assert extract_query_conditions('in:mn by:sujato cat OR dog') == {"collection": "mn", "author": "sujato",
                                                                      "or": ["cat", "dog"]}
    assert extract_query_conditions('in:sn cat') == {"collection": "sn", "or": ["cat"]}
    assert extract_query_conditions('by:sujato cat') == {"author": "sujato", "or": ["cat"]}
    assert extract_query_conditions('by:sujato cat AND dog') == {"author": "sujato", "and": ["cat", "dog"]}
    assert extract_query_conditions('in:mn by:sujato cat AND dog') == {"collection": "mn", "author": "sujato",
                                                                       "and": ["cat", "dog"]}
    assert extract_query_conditions('by:sujato dog AND cat in:mn') == {"collection": "mn", "author": "sujato",
                                                                       "and": ["dog", "cat"]}
    assert extract_query_conditions('cat AND dog in:mn by:sujato') == {"collection": "mn", "author": "sujato",
                                                                       "and": ["cat", "dog"]}
    assert extract_query_conditions('in:vinaya cat') == {"collection": "vinaya", "or": ["cat"]}
    assert extract_query_conditions('cat in:vinaya') == {"collection": "vinaya", "or": ["cat"]}
    assert extract_query_conditions('in:sutta cat') == {"collection": "sutta", "or": ["cat"]}
    assert extract_query_conditions('in:abhidhamma cat') == {"collection": "abhidhamma", "or": ["cat"]}
    assert extract_query_conditions('NOT cat in:an10') == {"collection": "an10", "not": ["cat"]}
    assert extract_query_conditions('in:vinaya respect NOT feet') == {"collection": "vinaya", "or": ["respect"],
                                                                      "not": ["feet"]}
    assert extract_query_conditions('respect NOT feet in:vinaya') == {"collection": "vinaya", "or": ["respect"],
                                                                      "not": ["feet"]}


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