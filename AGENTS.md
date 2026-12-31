# Wang KCP agent guidance

Read `.agents/skills/wang-kcp/SKILL.md` for exact API, wire and owner boundaries,
README.md / README-CN.md for usage and PLAN.md for verified capabilities.
Prefer targeted strict VM/native checks and the pinned canonical reference
fixture; use only bounded local loopback tests and clean owned scratch.
Keep module/import aliases and public APIs PascalCase, source English-first, and documentation bilingual. Consumer dependency key/import is `Kcp`, distribution package name remains `kcp`. Do not add legacy lowercase alias compatibility.
No expensive GitHub Actions, unbounded process/socket queues, or claims of
authentication, production fairness, WAN performance or unverified platforms.

<!-- wang-cwang-policy:v2 -->
## Native dependency policy

- Default validation and final acceptance for every official Wang library/feature, including optional TLS, H2, H3 and QUIC, require explicit `CWANG=0` with compiler-shipped verified target providers. No user-installed external archive, native library or C toolchain for official features. Prefer only affected VM/WBC or supported stock native tests.
- Never silently set `CWANG=1` or retry using a hosted toolchain after a stock failure. Unset transitional behavior or a link-only artifact is not proof of stock native execution. Report unsupported targets and actual gaps honestly.
- `CWANG=1` is restricted to an explicitly selected user-supplied foreign C ABI, dynamic library or external provider. Current official adapters that still need a separately supplied archive may have explicitly selected `CWANG=1` transitional compatibility receipts only; this is not final/default acceptance. Keep exact pins and do not broaden runtime/platform claims.
<!-- /wang-cwang-policy:v2 -->

- For the exact independent Linux local-path dependency witness use `qualifications/LinuxConsumer` (public `Kcp` alias, no fake cache or Git install claim), explicit CWANG=0 and released scoped compiler. The developer-only Python relay binds ephemeral loopback only, is bounded to 128 datagrams/8 seconds, and cleans its owned child. Keep generated outputs in owned scratch and clean after verification; no historical suite or sidecar/tag change for this example.
