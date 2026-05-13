# Issue to Blog 📖

> Turn your GitHub Issues into a beautiful static blog — zero config, zero hosting cost.

## Why?

- Your Issues are already a knowledge base. Why hide them?
- Every Issue gets a **SEO-friendly URL** indexed by Google
- **Zero hosting**: GitHub Pages is free for public repos
- **Zero CI**: Just add this Action, done

## Quick Start

```yaml
# .github/workflows/blog.yml
name: Issue to Blog

on:
  issues:
    types: [opened, edited, closed, reopened, labeled, unlabeled]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: "pages"
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: frechd/issue-to-blog@v1
        with:
          labels: "blog"        # only Issues with this label
          theme: "minimal"
          site_title: "My Project Blog"
```

Done. Your blog is live at `https://OWNER.github.io/REPO/`.

## Inputs

| Input | Default | Description |
|-------|---------|-------------|
| `token` | `GITHUB_TOKEN` | GitHub token |
| `labels` | `""` | Comma-separated labels filter |
| `theme` | `default` | `default`, `minimal`, `dark` |
| `output_dir` | `_site` | Build directory |
| `site_title` | `REPO Blog` | Page title |
| `site_description` | `""` | Meta description |

## How it works

1. Fetches all Issues (or filtered by label)
2. Renders each Issue as a standalone HTML page
3. Generates index page with search + tags
4. Deploys to GitHub Pages on every Issue change

## Use Cases

- **FAQ / Docs**: Label Issues `docs`, auto-publish
- **Release Notes**: Label Issues `release`, chronological archive
- **Community Blog**: Label Issues `blog`, public writing without Medium

## Sponsors 💚

If this saves you hours, consider [sponsoring](https://github.com/sponsors/frechd).

## License

MIT
