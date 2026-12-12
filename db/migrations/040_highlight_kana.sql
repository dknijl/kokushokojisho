-- highlight_target uses public.synonyms for sparse kanji substitutions.
-- Apply the same one-codepoint kana translation to the body as to keywords.
SET ROLE kokusho_owner;
CREATE OR REPLACE FUNCTION published.highlight_target(body text) RETURNS text
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH folded AS MATERIALIZED (SELECT translate(body,'ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロヮワヰヱヲンヴヵヶヽヾ','ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろゎわゐゑをんゔゕゖゝゞ') AS original)
 SELECT translate(original,used.targets,used.replacements)
 FROM folded CROSS JOIN LATERAL (
   SELECT coalesce(string_agg(s.target,'' ORDER BY s.target),'') targets,
          coalesce(string_agg(s.normalized,'' ORDER BY s.target),'') replacements
   FROM (SELECT DISTINCT m[1] target FROM published.lookup_normalization n
         CROSS JOIN LATERAL regexp_matches(original,'['||n.targets||']','g') m) matches
   JOIN public.synonyms s USING(target)
 ) used
$$;
RESET ROLE;
