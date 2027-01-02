LIST_AUTHORS = '''
LET scdata_authors = (
  FOR doc IN author_edition
  FILTER doc.type == 'author'
  RETURN {
    uid: doc.uid,
    short_name: LOWER(doc.short_name),
    long_name: doc.long_name
  }
)

LET bilara_authors = (
  FOR doc IN bilara_author_edition
  FILTER doc.type == 'author'
  RETURN {
    uid: doc.uid,
    short_name: LOWER(doc.short_name),
    long_name: doc.long_name
  }
)

FOR a IN UNION_DISTINCT(scdata_authors, bilara_authors)
FILTER a.uid != 'test'

LET translations = (
    FOR d IN instant_search
        SEARCH d.author_uid == a.uid
        FILTER d.is_segmented == False AND d.author_uid != null AND d.lang IN @lang
        LIMIT 1
    RETURN d.uid
)
FILTER length(translations) > 0
SORT a.uid
RETURN {
    uid: @query,
    author: a.long_name,
    author_uid: a.uid,
    author_short: a.short_name,
    content: 'content',
    param_lang: @lang
}
'''
