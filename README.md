# NaCite
**Sodium-Ion Conductivity Evidence Checker** · 2026 Bittensor Global Hackathon · Track 3, Build with Bittensor Subnets

A reported conductivity can change meaning when a curator drops “below”, assumes a temperature, or copies the electronic conductivity of the same sample. NaCite lets a researcher compare a candidate record with its complete source sentence before accepting it into a dataset.

[Checkpoint proposal and market plan](proposal.pdf) · [Captioned walkthrough](walkthrough.webm)

## Run the review app
Use Python 3.10 or newer. The app uses the Python standard library.
```sh
python nacite.py
```
Open http://127.0.0.1:8765 and choose **Load synthetic example**, then **Check locally**. Review the quotations, tick accepted records and export the JSON. The app runs on loopback. To see the same example in a terminal, run `python nacite.py --example`. Run the regression cases with `python -m unittest test_nacite`.

## How the Chutes path works
Chutes (Bittensor subnet 64) supplies hosted inference. Set `CHUTES_API_KEY` and `CHUTES_MODEL` in the server environment, then start the app. Choose a deployed text model from the [model catalogue](https://llm.chutes.ai/v1/models). The button **Send passage to Chutes SN64** sends candidate sentences and their offsets to the [hosted inference endpoint](https://www.chutes.ai/docs/help/faq). It does not send the source identifier or a database. The model selects complete original sentences. Python rejects an invented or shortened quote and checks the units, material and temperature locally. A failed request is reported as a failure. No live Chutes inference was verified for this checkpoint.

## What the local baseline handles
One sodium formula and one ionic conductivity per sentence, S/cm or S/m with milli or micro prefixes, explicit bound symbols or common words, and numeric or qualitative temperatures. An exported record has a source, exact quote, Unicode code-point offsets (start inclusive, end exclusive), reported value, normalized S/cm value, comparator, temperature, processing mode and human review decision. Multiple samples or temperatures, electronic measurements, missing temperatures and certain unsupported notations are held for manual review. Tables, OCR, difficult formula syntax, complex qualifiers and cross-sentence sample assignments require manual interpretation. The extracted relation is a screening aid. The reviewer remains responsible for the meaning of the full sentence.

## Prior work and checkpoint scope
AutoNaSSE is pre-existing materials research that motivated the question. The review interface, local baseline, Chutes adapter, synthetic fixtures and evidence export in this repository were written for this hackathon. No private AutoNaSSE dataset, code or unpublished results are included. All four passages in the demonstration are synthetic teaching examples.

## Proposed next milestone
Test a real Chutes model on an annotated set of public papers. Compare it against the local baseline on evidence match, field accuracy, inappropriate acceptance, valid-measurement recall, latency, and cost per accepted record. Recruiting early users starts with solid-electrolyte research groups and materials-data curators. See the proposal for the milestones and adoption plan.
