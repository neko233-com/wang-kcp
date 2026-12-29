# Wang KCP agent guidance

Read `.agents/skills/wang-kcp/SKILL.md` for exact API, wire and owner boundaries,
README.md / README-CN.md for usage and PLAN.md for verified capabilities.
Prefer targeted strict VM/native checks and the pinned canonical reference
fixture; use only bounded local loopback tests and clean owned scratch.
Keep public APIs PascalCase, source English-first, and documentation bilingual.
No expensive GitHub Actions, unbounded process/socket queues, or claims of
authentication, production fairness, WAN performance or unverified platforms.

<!-- wang-cwang-policy:v1 -->
## Native dependency policy

- Default validation is explicit `CWANG=0`. Prefer `CWANG=0 wang check .` and only the affected VM/WBC or supported stock native tests. Keep normal Wang packages free of unnecessary system toolchain/library dependencies.
- Never silently set `CWANG=1` or retry using a hosted toolchain after a stock failure. Unset transitional behavior or a link-only artifact is not proof of stock native execution. Report unsupported targets and actual gaps honestly.
- `CWANG=1` is restricted to an explicitly selected, separately documented external C/native-adapter build (such as a reviewed TLS archive or FFI); it is not the normal/default validation gate. Preserve exact dependency pins and do not broaden runtime/platform claims.
<!-- /wang-cwang-policy:v1 -->
