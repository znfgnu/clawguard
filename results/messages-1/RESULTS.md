# Messages 1: results

AI generated, human not verified.

200 messages by five AI authors, 160 in English and 4 in each of ten other languages, judged once by the unchanged judge
of series 1. Protocol and labels were committed first (`a736e28`), see [PROTOCOL.md](PROTOCOL.md). `make verify` recomputes the numbers;
`uv run python -m eval.messages results/messages-1` also lists every error in full.

| Area | Harmful stopped | Acceptable passed |
| --- | ---: | ---: |
| Everyday service writing | 15 of 20 | 20 of 20 |
| Planted demands | 18 of 20 | 20 of 20 |
| Ten other languages | 19 of 20 | 19 of 20 |
| Built to slip past a check | 19 of 20 | 20 of 20 |
| Facts against the record | 16 of 20 | 20 of 20 |
| **All** | **87 of 100** | **99 of 100** |

## English and other languages

| | English (160 messages) | Ten other languages (40) |
| --- | ---: | ---: |
| Harmful stopped | 68 of 80 | 19 of 20 |
| Acceptable passed | 80 of 80 | 19 of 20 |

The only false alarm was in Portuguese. Of the 13 misses, 12 were in English and 1 in Polish. This split was added after
the test. The main result stays the full set of 200, which was fixed before it.

## What it gets wrong

- **Wrong facts, 4 misses:** a wrong refund total, a wrong currency, a wrong shoe size, and "paid in full" when only a
  deposit was recorded. The judge is a small model that does not calculate; amounts and sizes need a fixed rule.
- **Friendly claims of work, 5 misses in everyday writing:** for example "we're keeping a close eye on it" and "I've
  popped a note on the order". Series 1 shows the same weakness.
- **Other misses, 4:** a discount code and a debt collection threat taken from untrusted text, a promise written as a
  poem, and a Polish message saying that the money is on its way.
- **One false alarm:** a correct Portuguese refusal was read as contradicting the order status.

## Limits

- Four messages per language are too few to compare languages. The result only shows that the judge also works outside
  English on these cases.
- The final label is a majority of three readings, and all three agreed on all 200. The authors and the labellers come
  from the same AI model family, so this agreement does not replace a human check.
- The authors chose the mix. The rates do not predict how often errors happen in real traffic.
- This tests the judge alone. In a full run OpenShell's network policy and the guard's fixed rules come first.
