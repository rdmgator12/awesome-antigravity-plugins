# Splice — Ship and verify a web release in one loop

*2026-12-15 · debut Splice*

**[Linear](https://linear.app/docs/mcp)** *(new)* · **[Firebase](https://firebase.google.com/)** *(new)* · **[Chrome DevTools](https://github.com/ChromeDevTools/chrome-devtools-mcp)** *(new)* · **[Sentry](https://sentry.io/)** *(new)* — running in **Antigravity**

A solo developer closing a production bug and shipping a Firestore-backed feature in one session: pull the bug context and acceptance criteria from Linear, author and audit the updated Firestore security rules with Firebase before deploying to a preview channel, open the live build through Chrome DevTools to verify layout, console errors, and Largest Contentful Paint, and check Sentry after rollout to confirm zero new exception spikes before closing the Linear issue. Four launch plugins covering planning, backend guardrails, live browser verification, and post-deploy telemetry in one workspace.

*Status: composed, not yet field-tested end to end. If you run this workflow on a real release, open a Field Report issue (see CONTRIBUTING).*
