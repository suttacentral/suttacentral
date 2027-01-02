def list_language_search_aql():
    return '''
FOR d IN text_contents
    FILTER d.lang == @lang and (d.is_article == false || d.is_article == null)
    SORT d.author_uid, d.uid
RETURN {
    lang: d.lang,
    full_lang: d.full_lang,
    uid: d.uid,
    name: d.name,
    author_uid: d.author_uid,
    author: d.author,
    is_segmented: d.is_bilara_text ? true : false,
    content: 'content',
    keyword: @query
}
'''
