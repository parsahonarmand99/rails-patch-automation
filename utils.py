#!/usr/bin/env python3
"""
Utility functions for Rails patch automation
"""

import os
import re
import subprocess
import logging
from pathlib import Path
from typing import Tuple, Optional, List
import requests
from datetime import datetime

logger = logging.getLogger(__name__)


class VersionParser:
    """Parse and compare semantic versions"""
    
    @staticmethod
    def parse_version(version_string: str) -> Tuple[int, int, int, str]:
        """
        Parse a version string into major, minor, patch components and pre-release
        Returns: (major, minor, patch, prerelease)
        """
        # Remove any operators like ~>, >=, etc.
        clean_version = re.sub(r'^[~><=\s]+', '', version_string)
        
        # Handle pre-release versions (e.g., 7.0.4.1, 7.0.4-rc1)
        prerelease = ""
        if '-' in clean_version:
            clean_version, prerelease = clean_version.split('-', 1)
        
        parts = clean_version.split('.')
        
        try:
            major = int(parts[0]) if len(parts) > 0 else 0
            minor = int(parts[1]) if len(parts) > 1 else 0
            
            # Handle patch with potential fourth number (e.g., 7.0.4.1)
            if len(parts) > 2:
                patch_part = parts[2]
                if len(parts) > 3:
                    patch = int(patch_part)
                    # Include the fourth part in patch for comparison
                    patch = patch * 100 + int(parts[3])
                else:
                    patch = int(patch_part) * 100  # Multiply by 100 to handle comparison with x.y.z.w versions
            else:
                patch = 0
            
            return (major, minor, patch, prerelease)
        except (ValueError, IndexError) as e:
            logger.warning(f"Could not parse version: {version_string} - {e}")
            return (0, 0, 0, "")
    
    @staticmethod
    def is_patch_update(old_version: str, new_version: str) -> bool:
        """Check if new_version is a patch update of old_version"""
        old = VersionParser.parse_version(old_version)
        new = VersionParser.parse_version(new_version)
        
        # Same major and minor, higher patch, no pre-release
        return (old[0] == new[0] and 
                old[1] == new[1] and 
                new[2] > old[2] and 
                new[3] == "")  # No pre-release tags
    
    @staticmethod
    def format_version(major: int, minor: int, patch: int) -> str:
        """Format version components into a string"""
        # Handle patch versions that were multiplied by 100
        if patch >= 100:
            main_patch = patch // 100
            sub_patch = patch % 100
            if sub_patch > 0:
                return f"{major}.{minor}.{main_patch}.{sub_patch}"
        return f"{major}.{minor}.{patch // 100 if patch >= 100 else patch}"


class GitHelper:
    """Helper functions for Git operations"""
    
    @staticmethod
    def get_default_branch(repo_path: Path) -> Optional[str]:
        """Determine the default branch (main or master)"""
        try:
            result = subprocess.run(
                ["git", "symbolic-ref", "refs/remotes/origin/HEAD"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                # Output is like "refs/remotes/origin/main"
                branch = result.stdout.strip().split('/')[-1]
                return branch
            
            # Fallback: check if main or master exists
            result = subprocess.run(
                ["git", "branch", "-r"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if "origin/main" in result.stdout:
                return "main"
            elif "origin/master" in result.stdout:
                return "master"
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to determine default branch: {e}")
            return None
    
    @staticmethod
    def has_uncommitted_changes(repo_path: Path) -> bool:
        """Check if repository has uncommitted changes"""
        try:
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            return len(result.stdout.strip()) > 0
            
        except Exception as e:
            logger.warning(f"Failed to check git status: {e}")
            return False


class RubyGemsAPI:
    """Interface to RubyGems API"""
    
    @staticmethod
    def get_gem_versions(gem_name: str = "rails") -> List[str]:
        """Fetch all versions of a gem from RubyGems API"""
        try:
            # Use the RubyGems API
            url = f"https://rubygems.org/api/v1/versions/{gem_name}.json"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            versions_data = response.json()
            versions = []
            
            for version_info in versions_data:
                version = version_info.get('number', '')
                # Skip pre-release versions
                prerelease = version_info.get('prerelease', False)
                if not prerelease and version:
                    versions.append(version)
            
            return versions
            
        except Exception as e:
            logger.error(f"Failed to fetch gem versions from API: {e}")
            return []
    
    @staticmethod
    def get_latest_patch(gem_name: str, major: int, minor: int) -> Optional[str]:
        """Get the latest patch version for a specific major.minor version"""
        versions = RubyGemsAPI.get_gem_versions(gem_name)
        
        if not versions:
            return None
        
        matching_versions = []
        for version in versions:
            parsed = VersionParser.parse_version(version)
            if parsed[0] == major and parsed[1] == minor:
                matching_versions.append((version, parsed[2]))
        
        if not matching_versions:
            return None
        
        # Sort by patch version and get the latest
        matching_versions.sort(key=lambda x: x[1], reverse=True)
        return matching_versions[0][0]


class NotificationHelper:
    """Send notifications about patch update status"""
    
    @staticmethod
    def send_slack_notification(message: str, webhook_url: Optional[str] = None):
        """Send a notification to Slack"""
        webhook_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")
        
        if not webhook_url:
            return
        
        try:
            payload = {
                "text": message,
                "username": "Rails Patch Bot",
                "icon_emoji": ":railway_track:"
            }
            
            response = requests.post(webhook_url, json=payload, timeout=5)
            response.raise_for_status()
            
        except Exception as e:
            logger.warning(f"Failed to send Slack notification: {e}")
    
    @staticmethod
    def format_success_message(repo_name: str, old_version: str, new_version: str, pr_url: str) -> str:
        """Format a success notification message"""
        return (
            f"✅ *Rails Patch Update Successful*\n"
            f"Repository: `{repo_name}`\n"
            f"Version: {old_version} → {new_version}\n"
            f"Pull Request: {pr_url}"
        )
    
    @staticmethod
    def format_no_update_message(repo_name: str, current_version: str) -> str:
        """Format a message when no update is needed"""
        return (
            f"ℹ️ *No Rails Patch Update Needed*\n"
            f"Repository: `{repo_name}`\n"
            f"Current version {current_version} is already at the latest patch"
        )


class BundlerHelper:
    """Helper functions for Bundler operations"""
    
    @staticmethod
    def check_bundler_version(repo_path: Path) -> Optional[str]:
        """Check the installed bundler version"""
        try:
            result = subprocess.run(
                ["bundle", "--version"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                # Parse version from output like "Bundler version 2.3.7"
                match = re.search(r"Bundler version (\d+\.\d+\.\d+)", result.stdout)
                if match:
                    return match.group(1)
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to check bundler version: {e}")
            return None
    
    @staticmethod
    def update_bundler(repo_path: Path) -> bool:
        """Update bundler to the latest version"""
        try:
            result = subprocess.run(
                ["gem", "install", "bundler"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            return result.returncode == 0
            
        except Exception as e:
            logger.warning(f"Failed to update bundler: {e}")
            return False
    
    @staticmethod
    def run_bundle_audit(repo_path: Path) -> Tuple[bool, str]:
        """Run bundle audit to check for security vulnerabilities"""
        try:
            # First ensure bundle-audit is installed
            subprocess.run(
                ["gem", "install", "bundle-audit"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            # Update the audit database
            subprocess.run(
                ["bundle-audit", "update"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            # Run the audit
            result = subprocess.run(
                ["bundle-audit", "check"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            return result.returncode == 0, result.stdout
            
        except Exception as e:
            logger.warning(f"Failed to run bundle audit: {e}")
            return False, str(e)


class ConfigValidator:
    """Validate configuration and environment"""
    
    @staticmethod
    def validate_environment() -> Tuple[bool, List[str]]:
        """Validate that required environment variables and tools are available"""
        issues = []
        
        # Check required environment variables
        if not os.getenv("GITHUB_TOKEN"):
            issues.append("GITHUB_TOKEN environment variable not set")
        
        # Check required tools
        required_tools = ["git", "ruby", "bundle", "gem"]
        for tool in required_tools:
            if not ConfigValidator._command_exists(tool):
                issues.append(f"{tool} command not found in PATH")
        
        # Check Ruby version
        ruby_version = ConfigValidator._get_ruby_version()
        if ruby_version:
            major, minor, _ = ruby_version.split('.')[:3]
            if int(major) < 2 or (int(major) == 2 and int(minor) < 5):
                issues.append(f"Ruby version {ruby_version} is too old (minimum 2.5 required)")
        
        return len(issues) == 0, issues
    
    @staticmethod
    def _command_exists(command: str) -> bool:
        """Check if a command exists in PATH"""
        try:
            result = subprocess.run(
                ["which", command],
                capture_output=True,
                text=True
            )
            return result.returncode == 0
        except:
            return False
    
    @staticmethod
    def _get_ruby_version() -> Optional[str]:
        """Get the Ruby version"""
        try:
            result = subprocess.run(
                ["ruby", "--version"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                match = re.search(r"ruby (\d+\.\d+\.\d+)", result.stdout)
                if match:
                    return match.group(1)
            
            return None
        except:
            return None


def format_duration(seconds: float) -> str:
    """Format a duration in seconds to a human-readable string"""
    if seconds < 60:
        return f"{seconds:.1f} seconds"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f} minutes"
    else:
        hours = seconds / 3600
        return f"{hours:.1f} hours"


def create_backup(repo_path: Path) -> Optional[Path]:
    """Create a backup of Gemfile and Gemfile.lock"""
    try:
        backup_dir = repo_path / ".rails_patch_backup"
        backup_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        for file in ["Gemfile", "Gemfile.lock"]:
            src = repo_path / file
            if src.exists():
                dst = backup_dir / f"{file}.{timestamp}"
                import shutil
                shutil.copy2(src, dst)
        
        logger.info(f"Created backup in {backup_dir}")
        return backup_dir
        
    except Exception as e:
        logger.warning(f"Failed to create backup: {e}")
        return None


if __name__ == "__main__":
    # Quick test of utilities
    print("Rails Patch Automation Utilities")
    print("=" * 50)
    
    # Test version parser
    test_versions = [
        "7.0.4",
        "7.0.4.1",
        "7.1.0",
        "7.1.0-rc1",
        "~> 6.1.7"
    ]
    
    print("\nVersion Parsing Tests:")
    for v in test_versions:
        parsed = VersionParser.parse_version(v)
        print(f"  {v:20} -> {parsed}")
    
    # Test patch detection
    print("\nPatch Update Detection:")
    test_pairs = [
        ("7.0.4", "7.0.4.1"),
        ("7.0.4", "7.0.5"),
        ("7.0.4", "7.1.0"),
        ("7.0.4", "7.0.4-rc1"),
    ]
    
    for old, new in test_pairs:
        is_patch = VersionParser.is_patch_update(old, new)
        print(f"  {old} -> {new}: {'✓ Patch' if is_patch else '✗ Not a patch'}")
    
    # Test environment validation
    print("\nEnvironment Validation:")
    valid, issues = ConfigValidator.validate_environment()
    if valid:
        print("  ✓ Environment is properly configured")
    else:
        print("  ✗ Environment issues found:")
        for issue in issues:
            print(f"    - {issue}")
