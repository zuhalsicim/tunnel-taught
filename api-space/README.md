---
title: Tunnel-Taught API
emoji: 🔐
colorFrom: gray
colorTo: blue
sdk: gradio
sdk_version: 6.33.0
python_version: '3.12'
app_file: app.py
license: mit
short_description: Keys, quotas and signed scores in front of a wind tunnel
---

# The public API of Tunnel-Taught

The judges of [Tunnel-Taught](https://github.com/zuhalsicim/tunnel-taught) and its design agent behind
access rules: signed keys, a quota per key and day, a limit per address, a size limit on every body, and a
signed receipt for every answer. The interactive documentation is at `/docs`.

```
curl -X POST https://zuhalsicim-tunnel-taught-api.hf.space/v1/keys
curl -X POST https://zuhalsicim-tunnel-taught-api.hf.space/v1/score \
     -H "Authorization: Bearer <key>" -H "Content-Type: application/json" \
     -d '{"points": [[-0.65, 0], [-0.4, 0.45], [0, 0.56], [0.6, 0.45], [2, 0], [0.6, -0.45], [0, -0.56], [-0.4, -0.45]]}'
```

Getting past these rules is challenge (c) of the project's break-in page. The rules, the threat model and
the attacks tried so far are in the repository: `docs/threat-model.md`.
