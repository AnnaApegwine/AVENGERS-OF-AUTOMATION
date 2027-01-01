# The two draft question sets compared

Compared on 1 January 2027 by Claude Code, for Cassandra. **Every question in both files is still a
draft.** Nothing was merged, edited, approved or frozen. Only team members may do that.

- **Repo set:** [questions.json](questions.json), Q01-Q24, all answerable
- **8 Dec set:** [questions_draft.csv](../data/questions/questions_draft.csv), 60 questions (15 dev, 45 test) in four categories

## Near-duplicates: 11

Same meaning and same expected Article. Keep one of each pair in the final set.

| Repo | 8 Dec | Split of 8 Dec question | Article |
|---|---|---|---|
| Q01 | A06 | test | 8 |
| Q02 | A05 | test | 42 |
| Q03 | A04 | test | 14 |
| Q04 | A02 | test | 66 |
| Q07 | A09 | test | 20 |
| Q08 | A07 | test | 25, 38 |
| Q09 | A08 | dev | 27 |
| Q13 | A14 | test | 144 |
| Q16 | A13 | dev | 276 |
| Q20 | A03 | test | 286 |
| Q24 | A23 | dev | 16 |

## Conflict: 1

| Repo | 8 Dec | Difference |
|---|---|---|
| Q10 "How does the Constitution protect children?" | B09 (test) "What does the Constitution say about children?" | Q10 is answerable with Article 28. B09 is ambiguous with Articles 28 and 25. |

## Same Article, different question: 2

| Repo | 8 Dec | Difference |
|---|---|---|
| Q05 all qualifications for President | A01 (test) minimum age only | Both Article 62; Q05 includes A01's answer |
| Q12 media censorship | A19 (dev) permission to start a newspaper | Both Article 162, different clauses |

## Only in the repo set: 10

Q06, Q11, Q14, Q15, Q17, Q18, Q19, Q21, Q22, Q23. None has an equivalent in the 8 Dec set, though
B04 (test) also expects the Articles for Q15 and Q17.

## Points for reviewers

1. **M01 (test): the note is not supported by the text.** It says Article 44 gives the removal
   procedure for the Electoral Commission. Article 44 covers qualifications and terms of service and
   does not mention removal. Clause (2) gives the Chairman the same terms of service as a Justice of
   the Court of Appeal, and removal of Justices is in Article 146. Decide which Articles to expect.
2. **Leakage:** S1 has already been run on the repo set. Eight of its questions nearly repeat 8 Dec
   *test* questions (A02-A07, A09, A14), so those are not fully unseen. S2 and S3 have not seen them.
   Do not use any of the 24 repo questions for tuning without checking this table.
3. **Dev and test share expected Articles** in four pairs: A08/B05 (27), A13/B03 (276), A16/B04 (266)
   and M05/B03 (277). The questions differ, so this is allowed, but the datasheet should say so.
4. The other clauses quoted in the 8 Dec notes were searched for in the corrected text and key
   phrases were found. That is a word search, not a review.
