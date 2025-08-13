# Rails Patch Automation 🚄

Automated tool for applying Rails security patches and minor updates to Ruby on Rails applications. This tool streamlines the process of keeping Rails applications up-to-date with the latest patch releases, ensuring security compliance and reducing manual effort.

## Features ✨

- **Automatic Patch Detection**: Checks for available patch updates for your current Rails version
- **Smart Version Management**: Only applies patch updates (e.g., 7.0.4 → 7.0.4.1), never major or minor version changes
- **GitHub Integration**: Automatically creates pull requests with detailed descriptions
- **Repository Management**: Clones repositories if needed, or works with existing clones
- **Batch Processing**: Process multiple repositories in parallel
- **Notification Support**: Optional Slack notifications for update status
- **Safe Updates**: Uses `bundle update --conservative` to minimize dependency changes

## Quick Start 🚀

### Prerequisites

- Python 3.7+
- Ruby 2.5+ with Bundler
- Git
- GitHub Personal Access Token

### Installation

1. Clone this repository:
```bash
cd /Users/parsahonarmand/clio
git clone <this-repo-url> rails-patch-automation
cd rails-patch-automation
```

2. Copy the environment template and configure:
```bash
cp env.example .env
# Edit .env with your GitHub token and other settings
```

3. Install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Basic Usage

#### Single Repository

Using the shell script (recommended):
```bash
./run_patch.sh https://github.com/owner/repo
```

Or directly with Python:
```bash
python rails_patch_automation.py https://github.com/owner/repo
```

#### Batch Processing

Process multiple repositories:
```bash
# From a file
python batch_patch.py < repos.txt

# With parallel processing
python batch_patch.py --parallel 3 < repos.txt

# Using a config file
python batch_patch.py --config repos.json
```

## Configuration 🔧

### Environment Variables (.env)

```bash
# Required
GITHUB_TOKEN=your_github_token_here

# Optional
GEMINI_API_KEY=your_gemini_api_key  # For enhanced PR descriptions
CLONE_BASE_DIR=/Users/parsahonarmand/clio  # Where to clone repos
SLACK_WEBHOOK_URL=https://hooks.slack.com/...  # For notifications
BUNDLE_UPDATE_TIMEOUT=600  # Timeout in seconds
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR
```

### Batch Configuration (repos.json)

```json
{
  "repositories": [
    {
      "url": "https://github.com/owner/repo1"
    },
    {
      "url": "https://github.com/owner/repo2",
      "name": "custom-local-name"
    }
  ]
}
```

## How It Works 🔍

1. **Repository Setup**: Clones the repository or updates existing clone
2. **Version Check**: Reads current Rails version from Gemfile.lock
3. **Patch Detection**: Queries RubyGems API for available patch versions
4. **Update Process**: 
   - Updates Gemfile with new patch version
   - Runs `bundle update rails --conservative`
   - Commits changes to a new branch
5. **Pull Request**: Creates a PR with detailed description and checklist

## Example Output

```
Rails Patch Automation
========================
Starting Rails patch automation for: https://github.com/example/app

✅ Current Rails version: 7.0.4
🔄 Patch update available: 7.0.4 → 7.0.4.1
📦 Updating dependencies...
🔀 Creating pull request...

✅ Pull request created: https://github.com/example/app/pull/123
🎉 Rails patch automation completed successfully!
```

## Advanced Usage 🎯

### Custom Repository Names

Specify a custom local directory name:
```bash
python rails_patch_automation.py https://github.com/owner/repo --repo-name my-custom-name
```

### Parallel Batch Processing

Process multiple repositories simultaneously:
```bash
python batch_patch.py --parallel 5 --output results.json < repos.txt
```

### Slack Notifications

Set up Slack webhook in .env for automatic notifications:
```
✅ Rails Patch Update Successful
Repository: `my-app`
Version: 7.0.4 → 7.0.4.1
Pull Request: https://github.com/owner/repo/pull/123
```

## Comparison with rails-upgrade-automation

This tool is specifically designed for **patch updates** and is much simpler than the full upgrade automation:

| Feature | rails-patch-automation | rails-upgrade-automation |
|---------|------------------------|-------------------------|
| Purpose | Patch updates only | Major/minor upgrades |
| Complexity | Simple, focused | Complex, comprehensive |
| Test Running | No* | Yes, with LLM analysis |
| Breaking Changes | None expected | Handles migrations |
| PR Generation | Basic or LLM-enhanced | Advanced LLM generation |
| Time to Complete | ~2-5 minutes | ~15-30 minutes |

*Tests should be run in CI/CD pipeline after PR creation

## Troubleshooting 🔧

### Common Issues

1. **GitHub Token Issues**
   - Ensure token has `repo` scope
   - Check token hasn't expired

2. **Bundle Update Failures**
   - Tool will retry without `--conservative` flag
   - Check Ruby version compatibility
   - May need to update Bundler: `gem install bundler`

3. **Repository Access**
   - Ensure you have write access to the repository
   - Check SSH keys or HTTPS credentials

### Logs

Check logs for detailed information:
- `rails_patch.log` - Main automation log
- `batch_patch.log` - Batch processing log

## Best Practices 📚

1. **Test in CI/CD**: Always have comprehensive tests run in your CI/CD pipeline
2. **Review Changes**: Carefully review the Gemfile.lock changes in the PR
3. **Staged Rollout**: Test patches in development/staging before production
4. **Regular Schedule**: Run patch automation weekly or bi-weekly
5. **Monitor Deprecations**: Check for deprecation warnings after updates

## Security Considerations 🔒

- Patch updates are generally safe and backwards-compatible
- Focus on security fixes and bug corrections
- No new features or breaking changes in patch releases
- Always review [Rails security announcements](https://discuss.rubyonrails.org/c/rubyonrails-security-ann/9)

## Contributing 🤝

Contributions are welcome! Areas for improvement:

- Support for other version control systems
- Enhanced error recovery
- Additional notification channels
- Custom PR templates
- Integration with dependency scanning tools

## License 📄

This project is designed for internal use. Please check with your organization's policies before use.

## Support 💬

For issues or questions:
1. Check the logs for detailed error messages
2. Ensure all prerequisites are installed
3. Verify environment configuration
4. Check GitHub API rate limits

---

*Built to streamline Rails security maintenance and reduce manual toil in keeping applications secure and up-to-date.*
