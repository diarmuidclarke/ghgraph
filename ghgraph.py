import requests
import json
import sys
import os
import argparse
from datetime import datetime, timedelta
from collections import defaultdict
from jinja2 import Environment, FileSystemLoader

class GitHubReportGenerator:
    def __init__(self, token=None, username=None, template_file='html_template.html', use_cache=False):
        """
        Initialize the GitHub report generator.
        
        Args:
            token (str): GitHub personal access token (required for private repos)
            username (str): GitHub username
            template_file (str): Path to the HTML template file
            use_cache (bool): Whether to use cached JSON data instead of API calls
        """
        self.token = token
        self.username = username
        self.headers = {}
        if token:
            self.headers['Authorization'] = f'token {token}'
        
        # Setup Jinja2 environment to load from current directory
        self.template_file = template_file
        self.jinja_env = Environment(loader=FileSystemLoader('.'))
        
        # Cache settings
        self.use_cache = use_cache
        self.cache_file = 'github_data_cache.json'
        
    def load_cache(self):
        """Load cached data from JSON file."""
        try:
            with open(self.cache_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Cache file {self.cache_file} not found.")
            return None
        except json.JSONDecodeError:
            print(f"Invalid JSON in cache file {self.cache_file}.")
            return None
    
    def save_cache(self, data):
        """Save data to JSON cache file."""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(data, f, indent=2)
            print(f"Data cached to {self.cache_file}")
        except Exception as e:
            print(f"Failed to save cache: {e}")
    
    def get_user_repos(self, username=None, repo_type='all'):
        """Get repositories for a user based on type.
        
        Args:
            username (str): GitHub username
            repo_type (str): 'public', 'private', or 'all'
        """
        user = username or self.username
        
        # Use different endpoints and parameters based on repo type
        if repo_type in ['private', 'all'] and self.token:
            # Use authenticated user endpoint to get private repos
            if user == self.username or username is None:
                url = 'https://api.github.com/user/repos'
            else:
                # For other users, we can only get public repos
                url = f'https://api.github.com/users/{user}/repos'
                if repo_type == 'private':
                    print(f"Warning: Cannot access private repos for user '{user}' (not authenticated as that user)")
                    return []
                print(f"Warning: Can only access public repos for user '{user}' (not authenticated as that user)")
        else:
            url = f'https://api.github.com/users/{user}/repos'
        
        repos = []
        page = 1
        
        while True:
            params = {
                'page': page,
                'per_page': 100,
                'sort': 'updated',
                'direction': 'desc'
            }
            
            # Add visibility parameter based on repo type
            if self.token and (user == self.username or username is None):
                if repo_type == 'all':
                    params['visibility'] = 'all'
                elif repo_type == 'public':
                    params['visibility'] = 'public'
                elif repo_type == 'private':
                    params['visibility'] = 'private'
            
            response = requests.get(url, headers=self.headers, params=params)
            
            if response.status_code == 401:
                print("Authentication failed. Please check your GitHub token.")
                print("Make sure your token has 'repo' scope for private repositories.")
                break
            elif response.status_code != 200:
                print(f"Error fetching repos: {response.status_code}")
                print(f"Response: {response.text}")
                break
                
            page_repos = response.json()
            if not page_repos:
                break
                
            # Filter to only include repos where the user is the owner
            user_repos = [repo for repo in page_repos if repo['owner']['login'] == user]
            repos.extend(user_repos)
            page += 1
            
        return repos
    
    def get_commit_activity(self, owner, repo):
        """Get commit activity for a repository from all branches."""
        commits_by_date = defaultdict(int)
        
        # First, get all branches
        branches_url = f'https://api.github.com/repos/{owner}/{repo}/branches'
        branches_response = requests.get(branches_url, headers=self.headers)
        
        if branches_response.status_code == 404:
            print(f"Repository {owner}/{repo} not found or no access")
            return dict(commits_by_date)
        elif branches_response.status_code == 403:
            print(f"Access denied to {owner}/{repo}. Check your token permissions.")
            return dict(commits_by_date)
        elif branches_response.status_code != 200:
            print(f"Error fetching branches for {owner}/{repo}: {branches_response.status_code}")
            return dict(commits_by_date)
        
        branches = branches_response.json()
        processed_shas = set()  # Track processed commits to avoid duplicates
        
        # Process commits from each branch
        for branch in branches:
            branch_name = branch['name']
            print(f"  Checking branch: {branch_name}")
            commits_url = f'https://api.github.com/repos/{owner}/{repo}/commits'
            page = 1
            
            while True:
                params = {
                    'sha': branch_name,  # Specify the branch
                    'page': page,
                    'per_page': 100
                }
                
                response = requests.get(commits_url, headers=self.headers, params=params)
                
                if response.status_code != 200:
                    break
                    
                commits = response.json()
                if not commits:
                    break
                    
                for commit in commits:
                    commit_sha = commit.get('sha')
                    
                    # Skip if we've already processed this commit (prevents duplicates across branches)
                    if commit_sha in processed_shas:
                        continue
                    processed_shas.add(commit_sha)
                    
                    # Check if this commit is authored by the user (GitHub user level)
                    is_user_commit = False
                    if commit.get('author') and commit['author']['login'] == self.username:
                        is_user_commit = True
                    
                    # If it's the user's commit, record the date
                    if is_user_commit:
                        commit_data = commit.get('commit', {})
                        author_info = commit_data.get('author', {})
                        if author_info.get('date'):
                            date_str = author_info['date']
                            date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                            date_key = date.strftime('%Y-%m-%d')
                            commits_by_date[date_key] += 1
                            print(f"    Found commit: {date_key} on {branch_name}")
                
                page += 1
                if page > 20:  # Reduced per-branch limit to avoid excessive API calls
                    break
                
        return dict(commits_by_date)
    
    def generate_yearly_heatmaps(self, commits_by_date):
        """Generate yearly heatmap data for Cal-HeatMap JavaScript library."""
        if not commits_by_date:
            return []
        
        # Group commits by year
        commits_by_year = defaultdict(dict)
        for date_str, count in commits_by_date.items():
            try:
                year = date_str[:4]  # Extract year from YYYY-MM-DD
                # Convert to timestamp (seconds since epoch) for Cal-HeatMap
                date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                timestamp = int(date_obj.timestamp())
                commits_by_year[year][timestamp] = int(count)  # Ensure count is int
            except (ValueError, TypeError) as e:
                print(f"    Warning: Skipping invalid date/count: {date_str}={count} ({e})")
                continue
        
        yearly_heatmaps = []
        
        # Generate data for each year that has commits
        for year in sorted(commits_by_year.keys()):
            year_data = commits_by_year[year]
            total_commits_year = sum(year_data.values())
            
            # Ensure all data is JSON serializable and format for Cal-HeatMap v4+
            clean_data = []
            for timestamp, count in year_data.items():
                if timestamp is not None and count is not None:
                    clean_data.append({
                        'key': str(timestamp),
                        'value': int(count)
                    })
            
            yearly_heatmaps.append({
                'year': str(year),
                'data': clean_data,  # timestamp -> count mapping for Cal-HeatMap
                'total_commits': int(total_commits_year)
            })
        
        return yearly_heatmaps
    
    def process_repository_data(self, repo):
        """Process and enrich repository data for template."""
        processed_repo = {
            'name': repo['name'],
            'description': repo.get('description', 'No description available'),
            'html_url': repo['html_url'],
            'private': repo.get('private', False),
            'language': repo.get('language', 'N/A'),
            'stars': repo.get('stargazers_count', 0),
            'forks': repo.get('forks_count', 0),
            'size_kb': repo.get('size', 0),
            'created_date': datetime.fromisoformat(repo['created_at'].replace('Z', '+00:00')).strftime('%Y-%m-%d'),
            'updated_date': datetime.fromisoformat(repo['updated_at'].replace('Z', '+00:00')).strftime('%Y-%m-%d'),
            'owner': repo['owner']['login']
        }
        
        # Get commit activity and generate yearly heatmap data
        commits_by_date = self.get_commit_activity(processed_repo['owner'], processed_repo['name'])
        print(f"    Found {len(commits_by_date)} total commit dates")
        if commits_by_date:
            print(f"    Sample dates: {list(commits_by_date.keys())[:5]}")
        processed_repo['yearly_heatmaps'] = self.generate_yearly_heatmaps(commits_by_date)
        processed_repo['total_commits'] = sum(commits_by_date.values())
        print(f"    Generated {len(processed_repo['yearly_heatmaps'])} yearly heatmaps")
        
        return processed_repo
    
    def calculate_summary_stats(self, repos):
        """Calculate summary statistics for all repositories."""
        total_repos = len(repos)
        total_stars = sum(repo.get('stargazers_count', 0) for repo in repos)
        total_forks = sum(repo.get('forks_count', 0) for repo in repos)
        total_private = sum(1 for repo in repos if repo.get('private', False))
        
        languages = [repo.get('language') for repo in repos if repo.get('language')]
        most_common_lang = max(set(languages), key=languages.count) if languages else 'N/A'
        
        return {
            'total_repos': total_repos,
            'total_public': total_repos - total_private,
            'total_private': total_private,
            'total_stars': total_stars,
            'total_forks': total_forks,
            'most_common_language': most_common_lang,
            'total_languages': len(set(languages)) if languages else 0
        }
    
    
    def generate_html_report(self, username=None, output_file='github_report.html', 
                           repo_type='all'):
        """Generate complete HTML report using Jinja2 template."""
        user = username or self.username
        
        if self.use_cache:
            print("Loading data from cache...")
            cached_data = self.load_cache()
            if cached_data:
                repos = cached_data.get('repos', [])
                processed_repos = cached_data.get('processed_repos', [])
                summary = cached_data.get('summary', {})
                
                # Clean up the processed repos data to ensure JSON serializability
                for repo in processed_repos:
                    if 'yearly_heatmaps' in repo:
                        cleaned_heatmaps = []
                        for year_data in repo['yearly_heatmaps']:
                            cleaned_year_data = {
                                'year': str(year_data.get('year', '')),
                                'total_commits': int(year_data.get('total_commits', 0)),
                                'data': []
                            }
                            # Clean the data array
                            original_data = year_data.get('data', [])
                            if isinstance(original_data, dict):
                                # Convert old dict format to new array format
                                for k, v in original_data.items():
                                    try:
                                        cleaned_year_data['data'].append({
                                            'key': str(k),
                                            'value': int(v)
                                        })
                                    except (ValueError, TypeError):
                                        print(f"    Skipping invalid data: {k}={v}")
                            elif isinstance(original_data, list):
                                # Already in new format, just clean it
                                for item in original_data:
                                    try:
                                        cleaned_year_data['data'].append({
                                            'key': str(item.get('key', '')),
                                            'value': int(item.get('value', 0))
                                        })
                                    except (ValueError, TypeError):
                                        print(f"    Skipping invalid data: {item}")
                            cleaned_heatmaps.append(cleaned_year_data)
                        repo['yearly_heatmaps'] = cleaned_heatmaps
                
                if repos and processed_repos and summary:
                    print(f"Loaded {len(repos)} repositories from cache.")
                else:
                    print("Cache incomplete. Please regenerate without --json flag.")
                    return None
            else:
                print("Cache not found. Please run without --json flag first.")
                return None
        else:
            if repo_type in ['private', 'all'] and not self.token:
                print("⚠️  Warning: No GitHub token provided. Only public repositories will be included.")
                print("To include private repos, provide a token with 'repo' scope.")
                repo_type = 'public'
            
            # Get repository data from API
            print(f"Fetching {repo_type} repositories...")
            repos = self.get_user_repos(user, repo_type=repo_type)
            
            if not repos:
                print("No repositories found.")
                return None
            
            print(f"Found {len(repos)} repositories. Processing...")
            
            # Process repository data
            processed_repos = []
            for i, repo in enumerate(repos):
                print(f"Processing repository {i+1}/{len(repos)}: {repo['name']}")
                processed_repo = self.process_repository_data(repo)
                processed_repos.append(processed_repo)
            
            # Calculate summary statistics
            summary = self.calculate_summary_stats(repos)
            
            # Cache the data
            cache_data = {
                'repos': repos,
                'processed_repos': processed_repos,
                'summary': summary,
                'generated_at': datetime.now().isoformat(),
                'user': user,
                'repo_type': repo_type
            }
            self.save_cache(cache_data)
        
        # Prepare template data
        template_data = {
            'username': user,
            'generated_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'repositories': processed_repos,
            'summary': summary
        }
        
        # Render template
        try:
            template = self.jinja_env.get_template(self.template_file)
            # Debug: check for non-serializable data
            for key, value in template_data.items():
                try:
                    json.dumps(value)
                except TypeError as e:
                    print(f"Non-serializable data in {key}: {e}")
            
            html_content = template.render(**template_data)
            
            # Save to file
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            print(f"Report generated successfully: {output_file}")
            return output_file
            
        except Exception as e:
            print(f"Error generating report: {e}")
            return None

def get_repo_type_choice():
    """Prompt user to choose which repositories to include."""
    print("\nWhich repositories would you like to include in the report?")
    print("1. Public repositories only")
    print("2. Private repositories only") 
    print("3. All repositories (public + private)")
    
    try:
        while True:
            choice = input("\nEnter your choice (1, 2, or 3): ").strip()
            if choice == '1':
                return 'public'
            elif choice == '2':
                return 'private'
            elif choice == '3':
                return 'all'
            else:
                print("Invalid choice. Please enter 1, 2, or 3.")
    except EOFError:
        print("\nNo input detected, defaulting to 'all' repositories.")
        return 'all'

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Generate GitHub repository activity report')
    parser.add_argument('--json', action='store_true', 
                       help='Use cached JSON data instead of API calls')
    return parser.parse_args()

# Configuration and usage
if __name__ == "__main__":
    # Parse command line arguments
    args = parse_arguments()
    
    # Configuration - Use environment variables for security
    # Try to load from .env file if it exists
    if os.path.exists('.env'):
        with open('.env', 'r') as f:
            for line in f:
                if line.strip() and not line.startswith('#'):
                    key, value = line.strip().split('=', 1)
                    os.environ[key] = value
    
    TOKEN = os.getenv('GITHUB_TOKEN', 'your_github_token_here')
    USERNAME = os.getenv('GITHUB_USERNAME', 'your_username_here')
    
    if not args.json and TOKEN == "your_github_token_here":
        print("⚠️  Please set your GitHub token!")
        print("1. Go to https://github.com/settings/tokens")
        print("2. Click 'Generate new token (classic)'")
        print("3. Select 'repo' scope for private repository access")
        print("4. Copy the token and replace 'your_github_token_here' in the script")
        exit(1)
    
    # Initialize generator
    generator = GitHubReportGenerator(
        token=TOKEN if not args.json else None,
        username=USERNAME,
        use_cache=args.json
    )
    
    # Get user's choice for repository type (skip if using cache)
    if args.json:
        repo_type = 'all'  # Will be ignored when using cache
        print("Using cached data...")
    else:
        repo_type = get_repo_type_choice()
    
    # Generate report
    report_file = generator.generate_html_report(
        output_file='my_github_report.html',
        repo_type=repo_type
    )
    
    if report_file:
        print(f"✅ Report saved as: {report_file}")
        print("🎨 You can customize html_template.html to modify the output")
        if not args.json:
            print(f"💾 Data cached to github_data_cache.json - use --json flag for faster subsequent runs")
    else:
        print("❌ Failed to generate report")