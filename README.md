# GitHub Heatmap Report Generator

A Python tool that generates beautiful HTML reports showing your GitHub commit activity across all repositories and branches, with calendar heatmaps for each year.

## Features

- :bar_chart: **Yearly Calendar Heatmaps** - Visual commit activity for each repository by year
- :arrows_counterclockwise: **All Branches** - Analyzes commits from every branch, not just main/master
- :lock: **Private Repository Support** - Access your private repos with GitHub token
- :iphone: **Responsive Design** - Mobile-friendly HTML reports
- :rocket: **Caching System** - Fast re-generation using cached data
- :art: **Professional Styling** - GitHub-style appearance with Cal-HeatMap

## Quick Start

1. **Install dependencies:**
   ```bash
   uv add requests jinja2
   ```

2. **Set your GitHub credentials** (choose one method):

   **Option A: Environment variables**
   ```bash
   export GITHUB_TOKEN="your_github_token_here"
   export GITHUB_USERNAME="your_username_here"
   ```

   **Option B: .env file (recommended)**
   ```bash
   cp .env.example .env
   # Edit .env with your actual values
   ```

3. **Generate your report:**
   ```bash
   uv run python ghgraph.py
   ```

4. **Choose repository type:**
   - 1: Public repositories only
   - 2: Private repositories only  
   - 3: All repositories (recommended)

5. **View your report** - Open `my_github_report.html` in your browser

## GitHub Token Setup

For private repositories, you need a GitHub Personal Access Token:

1. Go to https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select the **`repo`** scope for full repository access
4. Copy the token and update `TOKEN` in the script

## Fast Development Mode

After generating once, use cached data for faster iterations:

```bash
uv run python ghgraph.py --json
```

This skips API calls and uses previously fetched data.

## Customization

- **Template**: Edit `html_template.html` to customize the report layout
- **Styles**: Modify `styles.css` to change colors and styling
- **Data**: The script saves data to `github_data_cache.json` for inspection

## Repository Analysis

The tool analyzes:
- :heavy_check_mark: All branches in each repository
- :heavy_check_mark: Commit history from all years
- :heavy_check_mark: Only repositories you own (not collaborations)
- :heavy_check_mark: Both public and private repositories (with token)

## Output

Generates a comprehensive HTML report with:
- Repository summary statistics
- Individual repository cards with metadata
- Calendar heatmaps showing commit activity by year
- Professional GitHub-style design

## Files

- `ghgraph.py` - Main script
- `html_template.html` - HTML template for reports
- `styles.css` - CSS styling
- `github_data_cache.json` - Cached API data (ignored by git)
- `my_github_report.html` - Generated report (ignored by git)

## Dependencies

- `requests` - GitHub API calls
- `jinja2` - HTML templating
- `cal-heatmap` - Calendar heatmap visualization (loaded via CDN)

## License

MIT License - Feel free to use and modify!