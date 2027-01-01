# Companies checked, not loaded at session start

Read before adding or rejecting a company (rule in `.claude/rules/back-end.md`).

## Not trackable with stdlib urllib
- [2026-11-05] Exodigo (Vercel Security Checkpoint, 429), Aeronautics (Cloudflare captcha, 403).
- [2026-11-18] Axon Vision (Wix "Career and Job Board", jobs in Wix CMS behind the site's code).
- [2026-11-29] Jobs JS-loaded or none listed: Starling, Tenna, Spacebackend, Psistar, BOND RF (JS template), AeroNous, Tehiru. Skynest's secretjobs.ai page lists other companies.
- [2026-11-29] No careers page found: ESH Tech, Signal Edge, R2 Wireless, Remondo, Rilian, Sentaya, Daya Defense, BlackRover.
- [2026-12-13] Defense Excel rows 108-123, no careers page: Corbotex, Flyz, Navigicom, Macushla, Quantum Gyro, Oversight (SPA, no route); Formic (formicshield.com no DNS); no site: Dainamix, ESCA, RDF, Althimis, Mia Robotics.
- [2026-11-29] VC fund Stratos: no portfolio on its site.

## Worked examples
- Sentrycs read 100 "jobs" as links until Comeet was detected, 19 real ones after. Ottopia needs a `title_regex` (`<h4 fs-cmsfilter-field="name"...`). Percepto's Comeet keys have spaces (`"company-uid": "44.000"`).
- Line5 is Base44: app id is the 24-hex id in the page, `base44.app/api/apps/<id>/entities/<Entity>`, entity name from the JS bundle.
- High Lander (Wix) returns 429 after several hits in a few minutes.
- Startups funds: `path` for Aurelius (per-startup pages), `name_regex` for Kinetica (logo-only).
- [2026-11-29] Added from the VC list: XTEND, Asio, Orbit, Insignito, Zeroport (its Comeet board), Pyrrhus Aero, Commcrete.
- [2026-12-13] Added from the defense Excel: PixelSight (Comeet), Robel, Axon Pulse (Elementor/JetEngine `title_regex`); jobs baselined in `seen.json`.
- [2027-01-01] Percepto removed at Yahli's request. Since 2026-12-31 its page no longer matched the Comeet detection, so every link on it (141) was read as a job and 46 site links were alerted.
- [2027-01-01] Added after a rescan of the defense Excel: D-Fend (Lever), Regulus (Comeet), Shifters (Workable; board empty that day), Attis, SkyForce, Lowental (`title_regex`), Nebula (`bundle`); 72 jobs baselined in `seen.json`. Careers page but no jobs in it: Roboteam (`/about/#career`), Tenna, AeroNous (placeholder "Example"), Tehiru.
