# T10: Build and deploy the site hourly to Pages

- **Milestone:** M1
- **Blocked by:** [T01](T01-split-cli-and-add-site-package.md)
- **Blocks:** [T14](T14-history-on-the-site.md)
- **Touches:** `.github/workflows/collect.yml`, `README.md`

## Goal

After each hourly collect, build the site from the window and deploy it to GitHub Pages from Actions (ADR-0003).

## Acceptance criteria

- A build job uploads the site with `actions/upload-pages-artifact`; a deploy job with `pages: write` and `id-token: write` (commented) runs `actions/deploy-pages`
- Actions pinned to SHAs; zizmor (auditor persona) clean
- The existing `collect-failure` alert covers the new jobs
- README links to the live site; htflynn0 switches Pages' source to "GitHub Actions" when this is ready
- `scripts/check.sh` passes, with 100% coverage of new code

## Notes

Can ship early with T01's placeholder page, so the deploy path is proven before the pages exist.
