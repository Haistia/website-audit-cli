# Security

## What the tool does to a site

website-audit only sends GET requests, one at a time, with a delay between them (1 second by default). It
does not submit forms, log in, follow links outside the checks listed in the README, or store anything it
fetches. Response bodies are read up to 5 MB.

XML from sitemaps is parsed only after a pre-pass that rejects any document with a DTD or entity
declarations, so external entity (XXE) and entity expansion payloads are not processed.

## Reporting a vulnerability

Please do not open a public issue for security problems. Use GitHub's private vulnerability reporting on this
repository ("Security" tab, "Report a vulnerability").
