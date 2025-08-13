#!/usr/bin/env python3
"""
Rails Patch Automation Script
Automates the process of applying patch updates to Rails applications
"""

import os
import sys
import re
import json
import subprocess
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List
from dotenv import load_dotenv
import git
from github import Github
import google.generativeai as genai
import requests
from bs4 import BeautifulSoup
import click

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('rails_patch.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class RailsPatchAutomation:
    """Main class for automating Rails patch updates"""
    
    def __init__(self, repo_url: str, repo_name: Optional[str] = None):
        """
        Initialize the Rails patch automation
        
        Args:
            repo_url: GitHub repository URL
            repo_name: Optional custom repo name for local directory
        """
        self.repo_url = repo_url
        self.base_dir = Path(os.getenv("CLONE_BASE_DIR", "/Users/parsahonarmand/clio"))
        self.repo_name = repo_name or self._extract_repo_name(repo_url)
        self.repo_path = self.base_dir / self.repo_name
        
        # API clients
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        
        if not self.github_token:
            raise ValueError("GITHUB_TOKEN not found in environment variables")
        
        self.github_client = Github(self.github_token)
        
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
        
        # Rails version info
        self.current_rails_version = None
        self.available_patch_version = None
        self.branch_name = None
    
    def _extract_repo_name(self, repo_url: str) -> str:
        """Extract repository name from URL"""
        if repo_url.endswith('.git'):
            repo_url = repo_url[:-4]
        
        if 'github.com' in repo_url:
            parts = repo_url.split('/')
            return parts[-1]
        
        return repo_url.split('/')[-1]
    
    def _extract_repo_owner_and_name(self, repo_url: str) -> Tuple[str, str]:
        """Extract repository owner and name from URL"""
        if repo_url.endswith('.git'):
            repo_url = repo_url[:-4]
        
        if 'github.com' in repo_url:
            parts = repo_url.replace('https://github.com/', '').replace('git@github.com:', '').split('/')
            return parts[0], parts[1]
        
        raise ValueError(f"Cannot extract owner and name from URL: {repo_url}")
    
    def setup_repository(self) -> bool:
        """Clone or update the repository"""
        try:
            # Create base directory if it doesn't exist
            self.base_dir.mkdir(parents=True, exist_ok=True)
            
            if self.repo_path.exists():
                logger.info(f"Repository already exists at {self.repo_path}")
                # Pull latest changes
                repo = git.Repo(self.repo_path)
                origin = repo.remote('origin')
                
                # Stash any local changes
                if repo.is_dirty():
                    logger.warning("Repository has uncommitted changes, stashing...")
                    repo.git.stash('save', 'Automated stash before pull')
                
                # Checkout main/master and pull
                try:
                    repo.heads.main.checkout()
                    default_branch = 'main'
                except:
                    try:
                        repo.heads.master.checkout()
                        default_branch = 'master'
                    except:
                        logger.error("Could not find main or master branch")
                        return False
                
                logger.info(f"Pulling latest changes from {default_branch}")
                origin.pull(default_branch)
            else:
                logger.info(f"Cloning repository {self.repo_url} to {self.repo_path}")
                repo = git.Repo.clone_from(self.repo_url, self.repo_path)
            
            logger.info("Repository setup completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to setup repository: {e}")
            return False
    
    def get_current_rails_version(self) -> Optional[str]:
        """Extract current Rails version from Gemfile.lock"""
        try:
            gemfile_lock_path = self.repo_path / "Gemfile.lock"
            
            if not gemfile_lock_path.exists():
                logger.error("Gemfile.lock not found")
                return None
            
            with open(gemfile_lock_path, 'r') as f:
                content = f.read()
            
            # Look for rails version in specs section
            match = re.search(r'^\s*rails\s+\(([^\)]+)\)', content, re.MULTILINE)
            if match:
                version = match.group(1)
                logger.info(f"Current Rails version: {version}")
                self.current_rails_version = version
                return version
            
            logger.error("Could not find Rails version in Gemfile.lock")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get current Rails version: {e}")
            return None
    
    def fetch_available_rails_versions(self) -> List[str]:
        """Fetch available Rails versions from RubyGems"""
        try:
            logger.info("Fetching available Rails versions from RubyGems...")
            
            response = requests.get("https://rubygems.org/gems/rails/versions")
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find all version links
            versions = []
            for link in soup.find_all('a', class_='t-list__item'):
                version_text = link.get_text(strip=True)
                # Filter out pre-release versions (rc, beta, alpha)
                if not any(x in version_text.lower() for x in ['rc', 'beta', 'alpha']):
                    versions.append(version_text)
            
            # If that doesn't work, try another pattern
            if not versions:
                # Look for version patterns in the HTML
                version_pattern = re.compile(r'\b(\d+\.\d+\.\d+(?:\.\d+)?)\b')
                for match in version_pattern.finditer(response.text):
                    version = match.group(1)
                    if version not in versions:
                        versions.append(version)
            
            # Sort versions properly
            def version_key(v):
                parts = v.split('.')
                return tuple(int(p) if p.isdigit() else 0 for p in parts)
            
            versions.sort(key=version_key, reverse=True)
            
            logger.info(f"Found {len(versions)} Rails versions")
            return versions[:50]  # Return top 50 versions for consideration
            
        except Exception as e:
            logger.error(f"Failed to fetch Rails versions: {e}")
            return []
    
    def find_latest_patch_version(self, current_version: str, available_versions: List[str]) -> Optional[str]:
        """Find the latest patch version for the current major.minor version"""
        try:
            # Parse current version
            current_parts = current_version.split('.')
            if len(current_parts) < 3:
                logger.error(f"Invalid version format: {current_version}")
                return None
            
            current_major = int(current_parts[0])
            current_minor = int(current_parts[1])
            current_patch = int(current_parts[2].split('-')[0])  # Handle versions like 7.0.4-rc1
            
            logger.info(f"Looking for patch updates for Rails {current_major}.{current_minor}.{current_patch}")
            
            # Find all versions with same major.minor
            matching_versions = []
            for version in available_versions:
                try:
                    parts = version.split('.')
                    if len(parts) >= 3:
                        major = int(parts[0])
                        minor = int(parts[1])
                        patch_str = parts[2].split('-')[0]  # Remove any pre-release tags
                        patch = int(patch_str) if patch_str.isdigit() else 0
                        
                        if major == current_major and minor == current_minor and patch > current_patch:
                            matching_versions.append((version, patch))
                except:
                    continue
            
            if not matching_versions:
                logger.info("No patch updates available")
                return None
            
            # Sort by patch version and get the latest
            matching_versions.sort(key=lambda x: x[1], reverse=True)
            latest_patch = matching_versions[0][0]
            
            logger.info(f"Found patch update: {latest_patch}")
            self.available_patch_version = latest_patch
            return latest_patch
            
        except Exception as e:
            logger.error(f"Failed to find patch version: {e}")
            return None
    
    def update_gemfile(self, new_version: str) -> bool:
        """Update the Rails version in the Gemfile"""
        try:
            gemfile_path = self.repo_path / "Gemfile"
            
            if not gemfile_path.exists():
                logger.error("Gemfile not found in repository root")
                return False
            
            logger.info(f"Updating Rails version to {new_version} in Gemfile")
            
            with open(gemfile_path, 'r') as f:
                content = f.read()
            
            # Pattern to match Rails gem declaration
            patterns = [
                (r"gem\s+['\"]rails['\"]\s*,\s*['\"][^'\"]+['\"]", f'gem "rails", "~> {new_version}"'),
                (r"gem\s+['\"]rails['\"]\s*,\s*['\"]~>\s*[^'\"]+['\"]", f'gem "rails", "~> {new_version}"'),
                (r"gem\s+['\"]rails['\"]\s*,\s*['\"]=\s*[^'\"]+['\"]", f'gem "rails", "= {new_version}"'),
            ]
            
            updated = False
            for pattern, replacement in patterns:
                if re.search(pattern, content):
                    content = re.sub(pattern, replacement, content)
                    updated = True
                    break
            
            if not updated:
                # If no version specified, look for gem 'rails' without version
                pattern = r"gem\s+['\"]rails['\"]"
                if re.search(pattern, content):
                    content = re.sub(pattern, f'gem "rails", "~> {new_version}"', content)
                    updated = True
            
            if updated:
                with open(gemfile_path, 'w') as f:
                    f.write(content)
                logger.info("Gemfile updated successfully")
                return True
            else:
                logger.warning("Could not find Rails gem declaration in Gemfile, might be using exact version")
                # Try to handle exact version specifications
                exact_pattern = r"gem\s+['\"]rails['\"]\s*,\s*['\"](\d+\.\d+\.\d+)['\"]"
                if re.search(exact_pattern, content):
                    content = re.sub(exact_pattern, f'gem "rails", "{new_version}"', content)
                    with open(gemfile_path, 'w') as f:
                        f.write(content)
                    logger.info("Gemfile updated successfully (exact version)")
                    return True
                
                logger.error("Could not update Rails version in Gemfile")
                return False
                
        except Exception as e:
            logger.error(f"Failed to update Gemfile: {e}")
            return False
    
    def run_bundle_update(self) -> bool:
        """Run bundle update rails command"""
        try:
            logger.info("Running bundle update rails...")
            
            # First, ensure bundler is installed
            subprocess.run(
                ["gem", "install", "bundler"],
                cwd=self.repo_path,
                capture_output=True,
                text=True
            )
            
            # Run bundle update rails
            result = subprocess.run(
                ["bundle", "update", "rails", "--conservative"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=600  # 10 minute timeout
            )
            
            if result.returncode == 0:
                logger.info("Bundle update completed successfully")
                return True
            else:
                logger.warning(f"Bundle update had issues: {result.stderr}")
                # Try without --conservative flag
                logger.info("Retrying bundle update without --conservative flag...")
                result = subprocess.run(
                    ["bundle", "update", "rails"],
                    cwd=self.repo_path,
                    capture_output=True,
                    text=True,
                    timeout=600
                )
                
                if result.returncode == 0:
                    logger.info("Bundle update completed successfully (without --conservative)")
                    return True
                else:
                    logger.error(f"Bundle update failed: {result.stderr}")
                    return False
                
        except subprocess.TimeoutExpired:
            logger.error("Bundle update timed out")
            return False
        except Exception as e:
            logger.error(f"Failed to run bundle update: {e}")
            return False
    
    def _generate_pr_description(self) -> str:
        """Generate a PR description for the patch update"""
        try:
            if self.gemini_api_key:
                # Try to use Gemini for a better description
                return self._generate_pr_description_with_llm()
            else:
                return self._get_default_pr_description()
        except:
            return self._get_default_pr_description()
    
    def _generate_pr_description_with_llm(self) -> str:
        """Generate PR description using Google Gemini"""
        try:
            # Get the Gemfile.lock diff
            repo = git.Repo(self.repo_path)
            diff_output = repo.git.diff("HEAD", "Gemfile.lock")
            
            prompt = f"""
            Generate a concise pull request description for a Rails patch update from {self.current_rails_version} to {self.available_patch_version}.
            
            This is a PATCH update, so it should only contain bug fixes and security updates, no breaking changes.
            
            Gemfile.lock changes (excerpt):
            {diff_output[:1500]}
            
            The PR description should include:
            1. A clear title
            2. Brief summary emphasizing this is a patch/security update
            3. Note about backwards compatibility
            4. Standard checklist items
            
            Keep it concise and professional. Format in Markdown.
            """
            
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    candidate_count=1,
                    max_output_tokens=500,
                    temperature=0.7,
                )
            )
            
            return response.text
            
        except Exception as e:
            logger.warning(f"Failed to generate PR description with Gemini: {e}")
            return self._get_default_pr_description()
    
    def _get_default_pr_description(self) -> str:
        """Get a default PR description"""
        return f"""# Rails Patch Update: {self.current_rails_version} → {self.available_patch_version}

## Summary
This PR applies a patch update to Rails from version {self.current_rails_version} to {self.available_patch_version}.

Patch updates include bug fixes and security patches only, with no breaking changes or new features.

## Changes
- Updated Rails from {self.current_rails_version} to {self.available_patch_version}
- Updated related Rails dependencies via `bundle update rails --conservative`

## Compatibility
✅ This is a patch update - fully backwards compatible
✅ No breaking changes expected
✅ No configuration changes required

## Testing Checklist
- [ ] Bundle install completes successfully
- [ ] Application starts without errors
- [ ] Run test suite
- [ ] Verify no deprecation warnings
- [ ] Test critical user flows

## Notes
This is an automated patch update. Please review the dependency changes and test the application before merging.

---
*Generated by Rails Patch Automation*"""
    
    def create_pull_request(self) -> bool:
        """Create a pull request with the changes"""
        try:
            logger.info("Creating pull request...")
            
            # Create a new branch
            repo = git.Repo(self.repo_path)
            self.branch_name = f"rails-patch-{self.available_patch_version}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            
            # Create and checkout new branch
            new_branch = repo.create_head(self.branch_name)
            new_branch.checkout()
            
            # Add all changes
            repo.git.add(A=True)
            
            # Commit changes
            commit_message = f"Update Rails from {self.current_rails_version} to {self.available_patch_version} (patch update)"
            repo.index.commit(commit_message)
            
            # Push to remote
            origin = repo.remote('origin')
            origin.push(self.branch_name)
            
            # Create PR using GitHub API
            owner, repo_name = self._extract_repo_owner_and_name(self.repo_url)
            github_repo = self.github_client.get_repo(f"{owner}/{repo_name}")
            
            # Generate PR description
            pr_description = self._generate_pr_description()
            
            # Determine base branch
            try:
                # Try main first
                github_repo.get_branch("main")
                base_branch = "main"
            except:
                try:
                    # Try master
                    github_repo.get_branch("master")
                    base_branch = "master"
                except:
                    # Default to main
                    base_branch = "main"
            
            # Create the pull request
            pr = github_repo.create_pull(
                title=f"[Security] Update Rails to {self.available_patch_version}",
                body=pr_description,
                head=self.branch_name,
                base=base_branch
            )
            
            logger.info(f"Pull request created successfully: {pr.html_url}")
            print(f"\n✅ Pull request created: {pr.html_url}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create pull request: {e}")
            return False
    
    def run(self) -> bool:
        """Run the entire Rails patch automation workflow"""
        logger.info(f"Starting Rails patch automation for {self.repo_url}")
        
        # Setup repository
        if not self.setup_repository():
            logger.error("Failed to setup repository")
            return False
        
        # Get current Rails version
        current_version = self.get_current_rails_version()
        if not current_version:
            logger.error("Could not determine current Rails version")
            return False
        
        # Fetch available versions
        available_versions = self.fetch_available_rails_versions()
        if not available_versions:
            logger.error("Could not fetch available Rails versions")
            return False
        
        # Check for patch updates
        patch_version = self.find_latest_patch_version(current_version, available_versions)
        if not patch_version:
            logger.info(f"✅ Rails {current_version} is already at the latest patch version!")
            print(f"\n✅ Rails {current_version} is already at the latest patch version for this minor release.")
            print("No updates needed.")
            return True
        
        print(f"\n🔄 Patch update available: {current_version} → {patch_version}")
        
        # Update Gemfile
        if not self.update_gemfile(patch_version):
            logger.error("Failed to update Gemfile")
            return False
        
        # Run bundle update
        if not self.run_bundle_update():
            logger.error("Failed to run bundle update")
            return False
        
        # Create PR
        if not self.create_pull_request():
            logger.error("Failed to create pull request")
            return False
        
        logger.info("Rails patch automation completed successfully!")
        print(f"\n🎉 Rails patch automation completed successfully!")
        return True


@click.command()
@click.argument('repo_url')
@click.option('--repo-name', help='Custom name for the local repository directory')
def main(repo_url: str, repo_name: Optional[str] = None):
    """
    Automate Rails patch updates for a repository.
    
    REPO_URL: GitHub repository URL (e.g., https://github.com/owner/repo)
    """
    try:
        automation = RailsPatchAutomation(repo_url, repo_name)
        success = automation.run()
        sys.exit(0 if success else 1)
        
    except Exception as e:
        logger.error(f"Automation failed with error: {e}")
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
