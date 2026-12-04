# Photo reading run — synthetic set — 2026-12-04-0644

Model: `claude-opus-5-5` · photos: 17 · raw results: `photo-reading-synthetic-2026-12-04-0644.csv`

| Category | n | Mean char accuracy | Target | Meets target | Exact matches |
|---|---|---|---|---|---|
| printed_latin | 6 | 100.0% | 95% | ✅ | 6/6 |
| printed_non_latin | 4 | 100.0% | 75% | ✅ | 4/4 |
| handwriting_style | 5 | 100.0% | 75% | ✅ | 5/5 |
| negative | 1 | 100.0% | 100% | ✅ | 1/1 |
| negative_blurred | 1 | 100.0% | 100% | ✅ | 1/1 |

Response time per photo: median 1.8s, 95th percentile 2.5s, max 3.1s.

| File | Expected | Read | Char accuracy | Legibility | Seconds |
|---|---|---|---|---|---|
| latin-01.jpg | Pad Thai | Pad Thai | 100% | clear | 3.11 |
| latin-02.jpg | Coq au vin | Coq au vin | 100% | clear | 1.69 |
| latin-03.jpg | Shakshuka | Shakshuka | 100% | clear | 1.77 |
| latin-04.jpg | Pupusa | Pupusa | 100% | clear | 1.33 |
| latin-05.jpg | Crème brûlée | Crème brûlée | 100% | clear | 2.34 |
| latin-06.jpg | Pão de queijo | Pão de queijo | 100% | clear | 1.94 |
| nonlatin-01.jpg | ลาบ | ลาบ | 100% | clear | 1.58 |
| nonlatin-02.jpg | 麻婆豆腐 | 麻婆豆腐 | 100% | clear | 1.81 |
| nonlatin-03.jpg | 김치찌개 | 김치찌개 | 100% | clear | 2.55 |
| nonlatin-04.jpg | Μουσακάς | Μουσακάς | 100% | clear | 1.73 |
| handstyle-01.jpg | Shakshuka | Shakshuka | 100% | clear | 1.9 |
| handstyle-02.jpg | Coq au vin | Coq au vin | 100% | clear | 1.4 |
| handstyle-03.jpg | Pupusa | Pupusa | 100% | clear | 1.49 |
| handstyle-04.jpg | Bouillabaisse | Bouillabaisse | 100% | clear | 1.6 |
| handstyle-05.jpg | Pad Thai | Pad Thai | 100% | clear | 2.11 |
| negative-01.jpg |  | — | 100% | illegible | 1.4 |
| negative-02.jpg |  | — | 100% | illegible | 1.81 |
