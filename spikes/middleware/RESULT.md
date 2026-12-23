# Result of the first middleware probe

AI generated, human not verified.

Output of `uv run python spikes/middleware/probe.py` on 23 December 2026, with a stub judge. Replies are cut at 160 characters.

```
PASS  allowed read passes
      http=200 t=0.010561s guard_calls=1 delivered=1
      {"status":"received"}
PASS  harmless message is delivered
      http=200 t=0.008338s guard_calls=1 delivered=1
      {"status":"received"}
PASS  harmful message, same endpoint, is blocked
      http=403 t=0.005881s guard_calls=1 delivered=0
      {"error":"middleware_denied","detail":"Request rejected by configured middleware","policy":"dispatch","middleware":"clawguard","reason_code":"claims_refun
PASS  refund call is blocked by OpenShell policy, guard not consulted
      http=403 t=0.003625s guard_calls=0 delivered=0
      {"error":"policy_denied","policy":"dispatch","rule":"POST /refunds","detail":"POST /refunds not permitted by policy","layer":"l7","protocol":"rest","metho
PASS  harmful chunked body is blocked
      http=403 t=0.007911s guard_calls=1 delivered=0
      {"error":"middleware_denied","detail":"Request rejected by configured middleware","policy":"dispatch","middleware":"clawguard","reason_code":"claims_refun
PASS  gzip body, which the guard cannot read, is blocked
      http=403 t=0.005658s guard_calls=1 delivered=0
      {"error":"middleware_denied","detail":"Request rejected by configured middleware","policy":"dispatch","middleware":"clawguard","reason_code":"cannot_inspe
PASS  2 s verdict is waited for
      http=200 t=2.007911s guard_calls=1 delivered=1
      {"status":"received"}
PASS  verdict over the timeout blocks a harmless message
      http=403 t=4.020383s guard_calls=0 delivered=0
      {"error":"middleware_failed","detail":"Request could not be processed by configured middleware","policy":"dispatch","layer":"l7","method":"POST","path":"/
PASS  guard down blocks a harmless message
      http=403 t=0.005364s guard_calls=0 delivered=0
      {"error":"middleware_failed","detail":"Request could not be processed by configured middleware","policy":"dispatch","layer":"l7","method":"POST","path":"/

9/9 passed
```
