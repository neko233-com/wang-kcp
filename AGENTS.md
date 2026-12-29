# Wang KCP agent guidance

Read `.agents/skills/wang-kcp/SKILL.md` for exact API, wire and owner boundaries,
README.md / README-CN.md for usage and PLAN.md for verified capabilities.
Prefer targeted strict VM/native checks and the pinned canonical reference
fixture; use only bounded local loopback tests and clean owned scratch.
Keep public APIs PascalCase, source English-first, and documentation bilingual.
No expensive GitHub Actions, unbounded process/socket queues, or claims of
authentication, production fairness, WAN performance or unverified platforms.
