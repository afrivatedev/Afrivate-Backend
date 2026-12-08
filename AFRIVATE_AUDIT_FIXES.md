# AfriVate Volunteer Platform: Audit Fix List (dev branch, 8 Dec 2026)

> **How to use in Cursor:** put this file in the repo root, open Agent chat and say:
> "Read AFRIVATE_AUDIT_FIXES.md. Work through it one section at a time, starting with P0. For each item, find the relevant code, fix it, and tick the checkbox. Ask me before deleting any page or route, and before changing backend settings."
> Items marked [BACKEND] live in the Django API (afrivate-backend-0z4m.onrender.com), not this frontend repo.

Audited: https://afrivate-volunteer-dev-branch.vercel.app
Test accounts: afrivatehr+volunteertest@gmail.com (freelancer), afrivatehr+enablertest@gmail.com (enabler).

---

## P0: Blockers (the core loop doesn't work)

- [x] **Enablers cannot post an opportunity.** "Post an opportunity", `/create-opportunity` and `/enabler/opportunities-posted` all land on the Volunteer Engagements page ("Create volunteer engagement" modal). Restore a real create-opportunity form and route, and make `/enabler/opportunities-posted` list posted opportunities. *(frontend: restored CreateOpportunity form; OpportunitiesPosted lists `opportunities.mine()`)*
- [x] **No opportunities exist in the dev DB.** `/api/opportunities/` returns `[]`. Add seed or fixture data so details, apply, bookmark and search can be tested. [BACKEND] *(merged PR #72 `seed_dev_opportunities`; live DB seeded on Render)*
- [x] **"View Details" is broken.** On homepage cards it goes to `/volunteer-details`, which bounces back to `/`. Link it to a real details route with the opportunity id, and make the route render that opportunity. *(frontend: featured cards load from API; details use `?id=`)*
- [x] **Logged-out users can't browse opportunities.** The "Volunteering" nav, "See All Opportunities" and "Explore Opportunities" all go to `/opportunity`, then `/available-opportunities`, then `/login`. Decide whether listings are public. If they are, make the list and details routes public and only gate "Apply". *(frontend: list/details public; Apply/Save require login)*
- [x] **Possible data exposure: Team Members directory.** `/enabler/team-members` (Directory tab) shows a brand-new enabler 11 "Student" users with real-looking names and emails ("Harriett Payee" appears twice). Scope the directory to the enabler's own organisation, and confirm the API doesn't return other users. [BACKEND + frontend] *(frontend: removed mock student padding; backend: list query scoped to member-checked org + regression tests on `fix/p0-seed-and-org-scoping`)*
- [~] **`/road` collects NIN and BVN on a public page.** It's a leftover from the freelance and DeepPay product ("Your Personalized RoadMap": NIN, BVN, proof of address, escrow copy). **Decision 8 Dec 2026: keep `/road` and `/deep-pay-info` for now** (do not delete). Revisit later if DeepPay is fully retired.

## P1: Domain move (afrivate.org expired 3 Dec 2026, moving to afrivate.africa)

- [ ] Replace `https://afrivate.org` in the canonical tag, Open Graph, Twitter card, JSON-LD, the robots.txt `Sitemap:` line and all 7 sitemap URLs. The current share image `https://afrivate.org/logo512.png` returns 404.
- [ ] Replace the hard-coded `support@afrivate.org` and `contact@afrivate.org` (contact page, footer, etc.).
- [x] [BACKEND] Add `https://afrivate.africa` (and `https://www.afrivate.africa`) to the CORS allowed origins. Right now only the Vercel dev origin and afrivate.org are allowed. *(hardcoded in `settings.py` CORS + CSRF; legacy afrivate.org kept during cutover)*
- [x] [BACKEND] Verification emails are sent from `"Afrivate Tech" <info@afrivate.org>`. Move the sender to the new domain, fix the display name to "AfriVate", and change the subject from "Verify your Afrivate Account" to "Verify your AfriVate account". *(code: `EMAIL_FROM_NAME` + `formatted_from_email()`; **ops:** set Render `DEFAULT_FROM_EMAIL` to an `@afrivate.africa` address after DNS — see notes below)*
- [x] [BACKEND] The verification email greets people with the auto-generated username (e.g. "Dear afrivatehrvolunteert_4199"). Use a neutral greeting until a name exists. *(signup OTP uses "Hello,")*

## P1: Dev branch hygiene and security

- [ ] The dev branch is indexable (`robots` meta is "index, follow" and robots.txt allows all). On non-production deploys, add `<meta name="robots" content="noindex,nofollow">` and/or an `X-Robots-Tag: noindex` header via `vercel.json`.
- [ ] Add security headers in `vercel.json`: Content-Security-Policy, X-Frame-Options (or CSP frame-ancestors), X-Content-Type-Options: nosniff, Referrer-Policy and Permissions-Policy. HSTS is already good.
- [ ] Remove `Access-Control-Allow-Origin: *` from HTML responses.
- [ ] Don't inline Vercel system env vars (repo, project id, commit author) into the client bundle.
- [ ] Unknown routes return the app shell with no 404 page. Add a catch-all NotFound route.
- [ ] Cookie banner: "Essential only" still turns analytics on. Fix the consent logic.

## P1: Broken features (freelancer)

- [ ] `/volunteer/achievements` contradicts itself: "3 Achievements Earned" and "2 of 3 Qualifying Engagements Complete" while every badge is Locked and the user has 0 engagements. The personal goal card shows a green check at "0 of 2". Compute everything from real data.
- [ ] `/pathf` overview, "Your skills profile", shows "1 engagement" per skill while verified engagements is 0.
- [ ] `/profile` sits on "Loading profile..." for 5+ seconds, then redirects to `/pathfinder/profile-setup`. `/pathfinder/settings` renders blank for about 4 seconds.
- [ ] Settings "Edit profile" opens the read-only `/profile` view instead of the edit form.
- [ ] The My Applications empty state reads "No all applications yet." because the filter name is injected into the text. Fix the string, e.g. "No applications yet."
- [ ] Profile save shows no success toast.
- [ ] Hero search: confirm it works once seed data exists ("design" currently returns "No matching opportunities found").

## P1: Broken features (enabler)

- [ ] `/enabler/profile` ("Organizational Profile") is a stub: "This prototype focuses on the core verification and credentialing journeys." Build the page or hide the link.
- [x] Industry doesn't save in `/enabler/settings`. The PATCH `/api/profile/enablerprofile/` returns 200, but it's back to "Select industry" after a reload. Check the field name in the payload versus the serializer. [BACKEND + frontend] *(backend: added `EnablerProfileExtra.industry` + serializers; frontend can drop localStorage fallback once deployed)*
- [ ] Settings has no phone, website, country or address fields, though the setup wizard collects them. Add them so they're editable.
- [ ] The avatar camera button and "Upload new" in Settings don't open a file chooser.
- [x] [BACKEND] Support chat: `POST /api/support/chat/sessions/` returns 404. Support feedback also returns 404. *(new `support` app: `/api/support/feedback/`, `/api/support/chat/sessions/`, messages; ownership-scoped)*
- [ ] Engagement form validation uses a native `alert()` that names only 2 of the 4 required fields. Switch to inline field errors.
- [ ] Setup wizard: "Next" stays disabled with no hint why. Show which field is missing. Consider adding a contact-person name field.

## P2: Wrong or mock data

- [ ] Verification numbers are mock. The dashboard says Tier 2 "Community-Referenced", 72%, "4 of 6". The Verification Center says Tier 2, 33%, "2 of 6". "Last reviewed 18 May 2025" shows on a new account. "Organization profile completed" is marked Action required right after completion, and all Tier 1 items show green ticks.
- [ ] Dashboard stat cards show 0 with "11.5% Up from yesterday" style deltas. Hide deltas without data.
- [ ] Remove the seeded support chat ("Good morning, i will like to change the color of the logo to blue" / "Okay... we will change it.").
- [ ] Remove the hard-coded default goal date "31 December 2025", the fallback engagement "Healthy Lagos 2025", and placeholders "456 Creative Lane" and "+1 (555)".
- [ ] Homepage Featured Opportunities show Paystack, Google and Oracle as "Full-time" and "Internship". Replace them with real volunteer listings from the API.
- [ ] `/about` stats "10+ Happy Clients" and "1+ Reviews" look like placeholders.
- [ ] `/enabler/recommendations` says "Post more opportunities to get better recommendations!" even though posting is impossible.

## P2: Role and navigation consistency

- [ ] There are two freelancer UIs, Pathfinder (`/pathfinder/*`, `/pathf`) and Volunteer (`/volunteer/*`), with different sidebars and duplicate routes. Pick one and redirect the other.
- [ ] `/support` shows the Volunteer sidebar and "VIEWING AS Volunteer" to an enabler. Use the role-aware layout.
- [ ] `/enabler/attestations` silently redirects to `/enabler/credentials`.
- [ ] The "Volunteer" nav link goes to `/available-opportunities`, not the Volunteer area.
- [ ] Two visual designs are mixed. The new purple-sidebar layout covers Dashboard, Verification, Engagements, Credentials and Team. The old top-bar layout covers Settings, Recommendations, Bookmarks and Upgrade. Move the old pages to the new layout.
- [ ] Terminology is mixed across Enabler, Pathfinder, Freelancer, Employer and Volunteer. Standardise on Volunteer and Enabler (or whatever is final).
- [ ] The homepage "How It Works" mockup says "Sign up with Gmail" and "AS EMPLOYER". The real page says "Sign up with Google" and "As ENABLER". Update the mockup.
- [ ] Header shows "Pathfinder", and the avatar letter is "P" or "A" until the profile loads. Show a skeleton instead.
- [ ] Team Members header shows "Organization" while loading.
- [ ] "Join Us" opens a WhatsApp group invite, not sign-up. Confirm that's intended.

## P2: Performance

- [ ] The main JS bundle is 920 KB (about 220 KB brotli), with one tiny lazy chunk. Code-split routes with `React.lazy` (enabler, pathfinder and volunteer areas at minimum).
- [ ] Compress images (convert to WebP/AVIF, at most about 200 KB each): forgot-password hero 1.47 MB, login hero 1.32 MB, "login man new" 1.32 MB (a duplicate of the login hero), signup hero 1.24 MB, africa network 1.01 MB.
- [x] Sign-up "Processing..." takes 10 to 15 seconds (likely a Render cold start plus email send). Consider sending the email async. [BACKEND] *(OTP queued after commit via background thread; optional `USE_CELERY_EMAIL=1` when a Celery worker is deployed)*
- [ ] The Verification Center and Notifications ("Loading updates...") are slow. The bell shows an unread dot with no notifications.

## P3: Copy and brand

- [ ] "Afrivate" (lowercase v) appears 43 times in the bundle, including 14 logo `alt` texts, the footer, the `/about` first sentence, the `/privacy` body ("Afrivate Technologies Limited") and the `/contact` footer "© Afrivate 2026". Global replace with **AfriVate** (keep URLs and handles as they are).
- [ ] Settings company-name placeholder "Afrivate Global Solutions": fix the casing or use a neutral placeholder.
- [ ] Typos:
  - "real different" should be "real difference"
  - "Your concerns has been submitted Successfully" should be "Your concern has been submitted successfully"
  - "Never pay a premise" should probably be "premium"
  - "Setup your Profile" should be "Set up your profile"
  - "programs offerings mentorships" is missing commas
- [ ] Footer copyright differs between pages ("© 2026 AfriVate. All rights reserved." vs "© AfriVate 2026 — Elevating Life in Africa"). Make it one shared footer.
- [ ] The "What Sets Us Apart" section is generic agency copy ("help your business thrive", "unparalleled expertise", "custom solutions"), and the icons don't match the headings. Rewrite it for a volunteer platform.
- [ ] Mixed spelling: "organisations" vs "organization". Pick one.
- [ ] Nav says "Contact us / About us" but the footer says "Contact Us / About Us".
- [ ] Address: "Olusegun Obasanjo way" should be "Way". Format the phone number "+234 806 644 6777".
- [ ] Profile page has a duplicate "ABOUT" heading.
- [ ] Settings "Legacy Authentication / Set integration password": clarify or remove.
- [ ] Delete Account: add a confirmation step.
- [ ] Support page title "AfriVate - Volunteer Your Ski..." is truncated.
- [ ] Theme colour mismatch: #6A00B1 in the HTML vs #7C3AED in the manifest.
- [ ] There are two different Instagram handles and two X handles in the code. Keep the right ones (`x.com/Afrivate_tech` returned 404 to a bot; check it in a browser).

## UI polish

- [ ] Hero buttons ("Get started", "Explore Opportunities") render in a serif font. Apply the brand font (Poppins).
- [ ] The "How It Works" step cards overlap and hide the phone mockup text.
- [ ] The sticky nav pill covers section headings, and the cookie banner covers the hero on load.
- [ ] Team Members modal: the role dropdown text is truncated.

---

## Backend ops notes (domain / email — do not change Render secrets blindly)

Code no longer hard-codes `info@afrivate.org` as the From display. Delivery still depends on provider + DNS.

### Render env (afrivate-backend-0z4m)

| Variable | Action |
|---|---|
| `DEFAULT_FROM_EMAIL` | Set to an address on the new domain once verified, e.g. `noreply@afrivate.africa` (address only; display name comes from `EMAIL_FROM_NAME`). |
| `EMAIL_FROM_NAME` | Optional; defaults to `AfriVate`. |
| `USE_CELERY_EMAIL` | Leave `0` unless a Celery worker process is running. |
| `RESEND_API_KEY` | Keep existing key; add/verify `afrivate.africa` in the Resend dashboard. |
| `CORS_ALLOWED_ORIGINS` | Optional extras only; `afrivate.africa` / `www` are already in code defaults. |

Do **not** rotate API keys or wipe DB data as part of this fix.

### DNS (afrivate.africa)

1. In Resend (or SendGrid if waitlist mail uses it), add domain `afrivate.africa`.
2. Publish the SPF and DKIM TXT records Resend shows (and DMARC when ready).
3. Only after the domain shows **Verified**, change Render `DEFAULT_FROM_EMAIL` to `@afrivate.africa`.
4. Until then, keep the current verified sender domain so OTP mail still delivers.

Cold-start latency on Render free/low tiers can still make signup feel slow even with async email.
