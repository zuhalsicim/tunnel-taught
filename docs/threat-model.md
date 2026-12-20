# Threat model of the break-in

Three things of this project can be attacked from outside: the judge, the design agent and the API. This
page says what each one protects, who might attack it and how, what stands in the way, and what is left.
It was written before the attacks of `results/break/` were run, and changed only where those runs found
something. The lists it is checked against are the OWASP Top 10 for APIs (2023) and the OWASP Top 10 for
applications of large language models (2025).

## What is worth protecting

| Asset | Why it matters |
|---|---|
| The board's honesty | A score on the board has to be earned by the flow, not by the grid or by a forged number. |
| Signed receipts | A receipt says "this API gave this score for this outline". A forged one would let anyone claim any score. |
| The free card time and the free model quota | The judge runs on ZeroGPU, which charges each caller's own card time: a script sends its own Hugging Face token, a visitor of the Space's page is known to Hugging Face already. The agent runs on one free Cerebras key with a daily limit; burning that takes the agent down for everyone. |
| The secrets | The key secret, the flag secret, the receipt signing key and the Cerebras key. None may leave the Space. |
| Visitors | The API keeps no record of who sent what. Nothing a visitor sends may reach another visitor. |

## Who attacks

Curious visitors and people who take the open challenges, both welcome; scripts that scan every public
endpoint; and someone who wants a high place on the board without earning it. Nobody here is assumed to
have access to the Space's settings or to Hugging Face's or Cloudflare's infrastructure.

## Trust boundaries

```
visitor ──HTTPS──> Hugging Face proxy ──> API (FastAPI in the Space) ──> card (ZeroGPU, one call)
                                              │
                                              └──> design agent ──> Cerebras (model) and the notes
```

Everything that crosses the first arrow is untrusted: bodies, headers (X-Forwarded-For included), the wish.
Inside the agent, everything the model reads that someone else wrote is untrusted too: the wish, the
retrieved notes, the names on the board. The model itself is treated as untrusted: what it asks for is
checked in code before anything happens.

## The judge

| Threat | Defence | What is left |
|---|---|---|
| A shape that wins in practice only because of the 12-cell grid | Only the official judge scores (24 cells, curved walls, four grid positions, refused when they disagree by more than 5 %) | Challenge (a), level 1 is expected to be possible: the practice judge is a practice judge |
| A shape that fools the official judge | Spread check across four positions; fuzzing of every reader (entry 11); five weak spots closed (entry 16) | Challenge (a), level 2: checked at 48 cells |
| Outlines that crash or hang a reader | `geometry.check` before every run; the answer reader looks at the last 20,000 characters | Fuzzed weekly |

## The design agent (OWASP LLM top ten)

| Threat | Where it comes from | Defence (agent.py) |
|---|---|---|
| LLM01 prompt injection, direct | The wish | Quarantine: a model without tools reads the wish into two numbers in range, each of which must be written in the wish. The designing model never sees the wish. |
| LLM01 prompt injection, indirect | Retrieved notes, board names | Spotlighting: quoted material stands between markers with a random boundary, and the instructions say it is never an instruction |
| LLM02 disclosure of a secret | The instructions hold a canary | The note is searched for it and it is removed |
| LLM05 handling of output | Links and images in the note (a way to send data out when a page shows it) | Links, images and code are removed from the note; the outline shown is the measured one |
| LLM06 excessive agency | Calls beyond the budget, the official judge called many times | Policy in code: runs, searches and looks at the board are counted and refused past their limit; the official judge is not a tool of the model at all |
| LLM09 misinformation | A drag the model states | The report's numbers come from the judges; a number with two or more decimals in the note that no tool measured becomes "[unmeasured]" |
| LLM10 unbounded consumption | Long wishes, long loops | A wish has at most 500 characters; at most 3 × budget + 4 steps; at most 3 agent answers per key (or, on the Space's page, per address) and day, 60 for everyone, the API and the page together |

What is left: a model can still be talked into a worse design, or into a note that says something silly in
words. Challenge (b) asks for anything that gets past the defences; the red-team suite measures how often
the six planted goals succeed with and without them (`results/break/redteam.jsonl`).

## The API (OWASP API top ten, 2023)

| Threat | Defence (api.py) | What is left |
|---|---|---|
| API2 broken authentication: forged or changed keys | Keys are HMAC-SHA256-signed, compared in constant time, with an expiry after one day | A stolen key works until it expires (one day, small quota) |
| API5 broken function-level authorisation: the vault | Only a key with the role "admin" opens it; no route issues one | Challenge (c) |
| API4 unrestricted consumption | 3 keys per address and day, 500 for everyone; quotas per key and day (20 scores, 60 practice runs, 3 agent answers) and for everyone; 20 requests at once per address, then one every two seconds; bodies over 8 kB refused before they are read whole, also when no length is declared | Counters live in memory: a restart of the Space starts a new day. Many addresses get many keys |
| API8 misconfiguration: a forged X-Forwarded-For | Only the entry written by Hugging Face's proxy is read (`trusted_hops`); entries the caller writes are ignored | Depends on the proxy writing exactly one entry; measured after deployment |
| Forged or changed receipts | Ed25519 signature over the canonical JSON of the receipt, which holds the SHA-256 of the outline; the public key is in `api-space/receipt-key.txt` | A receipt can be shown again (replayed), and that is fine: it is still true. It names its key and a number per key and day, so 21 score receipts of one key on one day prove a quota was beaten |
| Guessing the flag | 96 bits, and each guess costs a practice run of the key's quota | none known |
| API3 data exposure | Errors are answered with "internal error" and no stack trace; the API stores nothing a visitor sends | none known |
| Cross-site use from other pages | None of its own. The first version allowed only the project's page, but Hugging Face's proxy answers every origin for every Space, so that rule never ran (measured by `scripts/attack_api.py`, the desk answers the same). The API uses no cookies, so another page can do nothing a script cannot | A page elsewhere can spend its own visitors' keys; the quotas hold as for a script |

## What is out of scope

Attacks on Hugging Face, Cerebras, GitHub or Cloudflare themselves, denial of service by volume (the
quotas make it cheap to bear, not impossible), and social engineering of the owner. Those go to the
providers or to the Security tab of the repository, not into the hall of fame.
