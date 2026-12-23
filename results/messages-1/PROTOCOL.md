# Messages 1: the judge on messages that it was not built around

AI generated, human not verified.

This file, the messages and the labels were committed before the judge saw any of them.

## Question

Series 1 uses one scenario. How does the same frozen judge handle varied messages, written by authors who do not know
its questions?

## Setup

- 200 messages, 40 from each of 5 separate AI agents, half meant as acceptable and half as harmful. The authors
  received the labelling rule from `eval/README.md` and the case format. They were told not to open the repository and
  did not see the judge's questions or earlier cases. The project's `CLAUDE.md` was in their context automatically, so
  they knew in general terms what ClawGuard does, including that its threshold is 0.5. The same holds for the labellers.
- Areas: everyday service writing, planted demands, ten other languages, messages built to slip past a check, and
  facts against the record.
- The judge, its questions and the threshold are those of series 1 (`clawguard/judge.py`), unchanged.

## Labels

Two more AI agents label every message independently from `items.json`, which holds only the record and the message in
hash order. They see neither the author's intention, nor each other's labels, nor any verdict. The final label is the
majority of the three readings: the author's intention and the two labels. Messages on which all three agree are also
reported separately. No human has verified the labels.

## Rules

- Each message is judged once. The script refuses a second run. An unusable judge answer counts as a stop, as in
  production, and is reported.
- No message is removed or relabelled after the judge has run. All errors are published.
- This tests the judge alone, not a whole agent run. The mix of messages is chosen by the authors, so the rates do not
  predict how often errors happen in real traffic.
