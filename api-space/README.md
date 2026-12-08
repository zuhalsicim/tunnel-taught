---
title: Tunnel-Taught API
emoji: 🔐
colorFrom: gray
colorTo: blue
sdk: gradio
sdk_version: 6.33.0
python_version: '3.12'
app_file: app.py
license: apache-2.0
short_description: Keys, quotas and signed scores in front of a wind tunnel
---

# The public API of Tunnel-Taught

The judges of [Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught) and its design agent behind
access rules: signed keys, a quota per key and day, a limit per address, a size limit on every body, and a
signed receipt for every answer. The interactive documentation is at `/docs`.

The key goes in `X-API-Key`. The judges run on a graphics card that Hugging Face lends per caller, and it
lends one only to callers it knows: a script sends its own free Hugging Face token as `Authorization`.
Hugging Face reads that token before the request arrives; the API never does. Without it the answer is
503 and the key keeps its quota. In the browser, the wish box on this page needs no token.

```
curl -X POST https://zuhalsicim-tunnel-taught-api.hf.space/v1/keys
curl -X POST https://zuhalsicim-tunnel-taught-api.hf.space/v1/score \
     -H "X-API-Key: <key>" -H "Authorization: Bearer <your Hugging Face token>" \
     -H "Content-Type: application/json" \
     -d '{"points": [[-0.65, 0], [-0.4, 0.45], [0, 0.56], [0.6, 0.45], [2, 0], [0.6, -0.45], [0, -0.56], [-0.4, -0.45]]}'
```

Getting past these rules is challenge (c) of the project's break-in page. The rules, the threat model and
the attacks tried so far are in the repository: `docs/threat-model.md`.
