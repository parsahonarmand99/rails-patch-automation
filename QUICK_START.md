# Quick Start Guide 🚀

## 1. Initial Setup (One-time)

```bash
# Run the setup script
./setup.sh

# Edit the .env file with your GitHub token
nano .env
# Add your token: GITHUB_TOKEN=ghp_yourtoken123...
```

## 2. Run Patch Update

### Single Repository

```bash
# Using the wrapper script (recommended)
./run_patch.sh https://github.com/your-org/your-rails-app

# Or directly with Python
source venv/bin/activate
python rails_patch_automation.py https://github.com/your-org/your-rails-app
```

### Multiple Repositories

Create a file `repos.txt` with one repository URL per line:
```
https://github.com/your-org/app1
https://github.com/your-org/app2
https://github.com/your-org/app3
```

Then run:
```bash
source venv/bin/activate
python batch_patch.py < repos.txt
```

## 3. What Happens

The tool will:
1. ✅ Check if the repository exists locally (clone if needed)
2. ✅ Detect the current Rails version
3. ✅ Check for available patch updates
4. ✅ If a patch is available:
   - Update the Gemfile
   - Run `bundle update rails`
   - Create a new branch
   - Push changes
   - Create a pull request
5. ℹ️ If no patch available, report that you're up to date

## Example Output

```
Rails Patch Automation
========================
Starting Rails patch automation for: https://github.com/example/myapp

✅ Current Rails version: 7.0.4
🔄 Patch update available: 7.0.4 → 7.0.4.1
📦 Updating dependencies...
🔀 Creating pull request...

✅ Pull request created: https://github.com/example/myapp/pull/123
🎉 Rails patch automation completed successfully!
```

## Troubleshooting

### GitHub Token Issues
```bash
# Test your token
curl -H "Authorization: token YOUR_TOKEN" https://api.github.com/user
```

### Bundle Issues
```bash
# Update bundler
gem install bundler

# Clear bundle cache
rm -rf ~/.bundle/cache
```

### Python Dependencies
```bash
# Recreate virtual environment
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Pro Tips 💡

1. **Test First**: Try with a test repository first
2. **Check Logs**: Review `rails_patch.log` for details
3. **Batch Processing**: Use `--parallel 3` for faster batch processing
4. **Notifications**: Set up Slack webhook for team notifications
5. **Schedule It**: Add to cron for weekly automated checks

## Need Help?

- Check `README.md` for detailed documentation
- Review logs: `rails_patch.log` and `batch_patch.log`
- Verify setup: `python utils.py` (runs self-tests)
