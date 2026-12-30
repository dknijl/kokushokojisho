"""Batch Genkai publication checks without relaxing the original ID guards."""


def promote_index(conn, changes):
    """Keep the old index row in the same transaction as the promotion.

    A partition supplies neither heading. A single-entry correction supplies
    both the original heading and the verified replacement.
    """
    changes = list(changes)
    if not changes:
        return
    keys, ids, counts, old, new = map(list, zip(*changes, strict=True))
    if (len(set(keys)) != len(keys) or len(set(ids)) != len(ids)
            or any(n < 1 for n in counts)
            or any((a is None) != (b is None) for a, b in zip(old, new))):
        raise ValueError('Invalid Genkai promotion batch')
    result = conn.execute("""
        WITH wanted AS (
            SELECT * FROM unnest(%s::text[],%s::text[],%s::int[],%s::text[],%s::text[])
              AS w(key,id,n,prior_heading,heading)
        ), locked AS MATERIALIZED (
            SELECT i.index_id,to_jsonb(i) AS prior,w.n,coalesce(w.heading,i.headword) AS heading
              FROM ocr_candidate.genkai_whole_index i
              JOIN wanted w ON w.key=i.index_id AND w.id=i.published_id
             WHERE i.published_senses=0
               AND (w.prior_heading IS NULL OR i.headword=w.prior_heading)
             ORDER BY i.index_id FOR UPDATE OF i
        ), changed AS (
            UPDATE ocr_candidate.genkai_whole_index i SET
                headword=l.heading,published_senses=l.n,isolated_verified=true,
                state='published',label='語義公開済み',reason=NULL,
                raw_ocr_quote='',citations='[]'::jsonb,proof=NULL
              FROM locked l WHERE i.index_id=l.index_id
               AND (SELECT count(*) FROM locked)=(SELECT count(*) FROM wanted)
            RETURNING i.index_id,l.prior
        )
        INSERT INTO ocr_candidate.genkai_promotion_history(index_id,prior)
        SELECT index_id,prior FROM changed
    """, (keys, ids, counts, old, new))
    if result.rowcount != len(changes):
        raise ValueError('Genkai index changed before promotion')


def prior_rows(conn, ids):
    if not ids:
        return {}
    return {r['lexeme_id']: r['detail'] for r in conn.execute(
        'SELECT lexeme_id,detail FROM published.entry_details WHERE lexeme_id=ANY(%s::bigint[])',
        (sorted(set(ids)),))}


def forms_by_id(conn, ids):
    ids = sorted(set(ids))
    result = {i: [] for i in ids}
    if ids:
        for row in conn.execute("""SELECT lexeme_id,form_type,surface FROM published.lookup_forms
                                   WHERE lexeme_id=ANY(%s::bigint[])""", (ids,)):
            result[row['lexeme_id']].append((row['form_type'],row['surface']))
    return result


def verify_forms(conn, items):
    previous = [int(i['redirect']['previous_id']) for i in items if i.get('redirect')]
    redirects = {}
    if previous:
        redirects = {r['previous_id']: r['previous_forms'] for r in conn.execute(
            'SELECT previous_id,previous_forms FROM published.entry_redirects WHERE previous_id=ANY(%s::bigint[])',
            (previous,))}
    forms = forms_by_id(conn, [int(i['detail']['id']) for i in items])
    for item in items:
        detail = item['detail']
        actual = forms[int(detail['id'])]
        if [text for kind,text in actual if kind=='headword'] != [detail['headword']]:
            raise ValueError(f"Genkai headword mismatch: {detail['id']}")
        audit = item.get('redirect')
        if audit:
            former = {r['surface'] for r in redirects[int(audit['previous_id'])]}
            current = {text for _,text in actual}
            if (sorted(former & current) != audit['retained_surfaces']
                    or sorted(former - current) != audit['archive_ocr_surfaces']):
                raise ValueError(f"Genkai retained forms changed: {detail['id']}")
