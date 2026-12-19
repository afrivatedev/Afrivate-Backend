# Security Policy: Afrivate Backend

Last updated: 26 November 2026

## Reporting a vulnerability

Do not open a public GitHub issue for a security problem.

Email: **support@afrivate.africa**

Include:
- The endpoint or file affected
- Steps to reproduce
- What an attacker could see or change

Only share real account data in a report if it is your own test account.

## How the backend protects users (current design)

**Login and tokens**
- Login uses JWT (djangorestframework-simplejwt).
- The volunteer site keeps tokens in browser storage. A cookie set by the Render host would be a third-party cookie on the Vercel site, and browsers drop those. Switch to HttpOnly cookies when the site and the API both sit on afrivate.africa.
- Access tokens last 1 hour. Refresh tokens last 6 hours, or 30 days when Remember me is checked.
- Refresh keeps the same Remember me lifetime. Unchecked sign-in stays a 6-hour session.
- Refresh tokens rotate on every use, and the old one is blacklisted.
- Logout blacklists the refresh token.

**Codes and links**
- Email verification OTP: 6 digits, valid 10 minutes.
- Password reset: code expires after 15 minutes and is single use.
- Passwordless sign-in: a 6-digit email code, valid 10 minutes, single use. The code is typed in; it is not placed in a URL. Requesting a code does not reveal whether the account exists.

**Rate limits (per IP, per hour, Redis-backed)**

| Scope | Limit |
|---|---|
| Register | 5/hour |
| Login | 100/min, plus the failed-attempt lock |
| OTP verify | 10/hour |
| Resend OTP | 5/hour |
| Sign-in code request | 5/hour |
| Forgot password | 5/hour |
| Password reset | 10/hour |
| Admin login | 10/hour |
| Organisation create | 10/hour |
| Organisation document upload | 60/hour |
| Organisation representative register | 10/hour |
| Organisation vouch | 10/hour |

Anything over the limit returns HTTP 429.

**Data access**
- Every endpoint that reads or changes a record must check that the logged-in user owns it. If not, return 403.
- Database access uses the Django ORM with parameterised queries. Raw SQL is not allowed without review.
- Database connections use SSL when `DEBUG` is off.

**Input and output**
- Validate all input on the server, in serializers.
- Never put user-supplied text into HTML emails without escaping it.

**Uploads**
- Profile pictures: JPEG, PNG or WEBP only, max 5 MB.
- Organisation documents: max 10 MB by default (`MAX_ORG_DOCUMENT_MB`).
- Private documents (IDs, resumes, certificates, organisation papers) must sit behind login and use signed URLs that expire.

**Secrets**
- Keys, passwords and tokens live only in environment variables.
- `.env` is git-ignored. `.env.example` lists the variable names with no values.
- Never commit a real value. If one is committed, rotate it first, then remove it from git history.

**Production settings**
- `DEBUG` must be `0` in production. The default in code is `0`. On Render (`RENDER=true`) it is forced off even if `DEBUG=1` is set.
- Error pages must never show stack traces or internal details. 400, 403, 404 and 500 return short JSON (`Afrivate/error_views.py`).
- With `DEBUG` off the app redirects HTTP to HTTPS, marks session and CSRF cookies `Secure`, and sends HSTS (default 1 day; raise `SECURE_HSTS_SECONDS` once HTTPS is confirmed everywhere).
- API responses carry a strict Content Security Policy, a Permissions-Policy and `Cache-Control: no-store` (`Afrivate/security_headers.py`). Django admin, API docs and static files are exempt from the CSP.
- Swagger, ReDoc and the DRF browsable-API login are routed only in local development, or when `ENABLE_API_DOCS=1` is set on purpose.
- Rate limits use the client IP. Set `NUM_PROXIES` on Render to the number of trusted proxies in front of the app, so a forged `X-Forwarded-For` header cannot dodge them. Check the value against a real request before setting it: too low trusts a forged header, too high groups real users behind one shared IP.
- Environment variables for these settings: `NUM_PROXIES`, `SECURE_SSL_REDIRECT` (default `1`), `SECURE_HSTS_SECONDS` (default `86400`), `ENABLE_API_DOCS` (default `0`).

**CORS**
- Only Afrivate's own domains may be listed in `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`.

**Logs**
- Never log passwords, tokens, OTP codes or the contents of uploaded documents.

## Rules for every change

- New endpoint: owner check, input validation, and a rate limit if it is public or handles login.
- New file upload: size and type checks, and private storage with expiring links if it holds personal documents.
- New email template: escape every variable.
- New secret: add the name to `.env.example` with no value, and document it in `ARCHITECTURE.md`.

## Known gaps

Open issues from the internal security review are tracked outside this repository. This file describes the rules, not the current list of open issues.

## Dependencies

- Versions are pinned in ranges in `app/requirements.txt`.
- Review and update them regularly. Check for security advisories before each release.
