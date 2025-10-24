# GitLab Tools v2

GitLab management tools with hybrid architecture (CrewAI + MCP).

## Installation

```bash
pip install -e .
```

## Configuration

```bash
# .env
GITLAB_URL=https://gitlab.com
GITLAB_TOKEN=your-gitlab-token
GITLAB_PROJECT_ID=your-project-id
```

## Quick Usage

```python
from gitlab_tools_v2.core import list_projects, get_repository_tree
from gitlab_tools_v2.client import get_gitlab_client

client = get_gitlab_client()

# List projects
projects = list_projects(client, search="my-project")
print(f"Found {len(projects['projects'])} projects")

# View file structure
tree = get_repository_tree(client, project_id=123, path="src")
```

## Available Operations

- `list_projects` - List projects
- `get_project_detail` - Project details
- `get_repository_tree` - File structure
- `get_repository_file` - File content
- `list_branches` - List branches
- `list_commits` - Commit history
- `get_commit_detail` - Commit details
- `list_wikis` - List wikis
- `get_wiki_page` - Wiki content
- `get_languages` - Language statistics
- `get_readme` - Read README
- `list_contributors` - List contributors
- `list_groups` - List groups

## Documentation

- [../ARCHITECTURE.md](../ARCHITECTURE.md) - Technical design
- [../USAGE.md](../USAGE.md) - Usage guide
- [../INSTALL.md](../INSTALL.md) - Detailed installation
