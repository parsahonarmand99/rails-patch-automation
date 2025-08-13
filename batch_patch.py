#!/usr/bin/env python3
"""
Batch Rails Patch Automation
Process multiple repositories for patch updates
"""

import os
import sys
import json
import time
import logging
from pathlib import Path
from typing import List, Dict, Any
from dotenv import load_dotenv
import click
from concurrent.futures import ThreadPoolExecutor, as_completed

# Import our main automation class
from rails_patch_automation import RailsPatchAutomation
from utils import NotificationHelper, format_duration

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('batch_patch.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class BatchPatchProcessor:
    """Process multiple repositories for Rails patch updates"""
    
    def __init__(self, config_file: str = None, parallel: int = 1):
        """
        Initialize batch processor
        
        Args:
            config_file: Path to JSON config file with repository list
            parallel: Number of repositories to process in parallel
        """
        self.config_file = config_file
        self.parallel = max(1, parallel)
        self.results = []
        self.notification_helper = NotificationHelper()
    
    def load_repositories(self) -> List[Dict[str, str]]:
        """Load repository list from config file or stdin"""
        if self.config_file:
            logger.info(f"Loading repositories from {self.config_file}")
            with open(self.config_file, 'r') as f:
                config = json.load(f)
                return config.get('repositories', [])
        else:
            # Read from stdin
            logger.info("Reading repository URLs from stdin (one per line, Ctrl+D to finish)...")
            repos = []
            for line in sys.stdin:
                line = line.strip()
                if line and not line.startswith('#'):
                    # Support both simple URLs and JSON objects
                    if line.startswith('{'):
                        try:
                            repo_config = json.loads(line)
                            repos.append(repo_config)
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON: {line}")
                    else:
                        repos.append({'url': line})
            return repos
    
    def process_repository(self, repo_config: Dict[str, str]) -> Dict[str, Any]:
        """
        Process a single repository
        
        Args:
            repo_config: Dictionary with 'url' and optional 'name' keys
        
        Returns:
            Result dictionary with status and details
        """
        repo_url = repo_config.get('url')
        repo_name = repo_config.get('name')
        
        if not repo_url:
            return {
                'repository': 'unknown',
                'status': 'error',
                'message': 'No URL provided'
            }
        
        start_time = time.time()
        result = {
            'repository': repo_url,
            'status': 'pending',
            'message': '',
            'pr_url': None,
            'duration': 0
        }
        
        try:
            logger.info(f"Processing repository: {repo_url}")
            
            automation = RailsPatchAutomation(repo_url, repo_name)
            success = automation.run()
            
            duration = time.time() - start_time
            result['duration'] = duration
            
            if success:
                if automation.available_patch_version:
                    result['status'] = 'updated'
                    result['message'] = f"Updated to {automation.available_patch_version}"
                    result['old_version'] = automation.current_rails_version
                    result['new_version'] = automation.available_patch_version
                    
                    # Send success notification
                    if hasattr(automation, 'pr_url'):
                        result['pr_url'] = automation.pr_url
                        message = self.notification_helper.format_success_message(
                            repo_name or automation.repo_name,
                            automation.current_rails_version,
                            automation.available_patch_version,
                            automation.pr_url
                        )
                        self.notification_helper.send_slack_notification(message)
                else:
                    result['status'] = 'up-to-date'
                    result['message'] = f"Already at latest patch version {automation.current_rails_version}"
                    result['current_version'] = automation.current_rails_version
                    
                    # Send no-update notification
                    message = self.notification_helper.format_no_update_message(
                        repo_name or automation.repo_name,
                        automation.current_rails_version
                    )
                    self.notification_helper.send_slack_notification(message)
            else:
                result['status'] = 'failed'
                result['message'] = "Automation failed - check logs"
                
        except Exception as e:
            duration = time.time() - start_time
            result['duration'] = duration
            result['status'] = 'error'
            result['message'] = str(e)
            logger.error(f"Error processing {repo_url}: {e}")
        
        return result
    
    def run(self, repositories: List[Dict[str, str]]) -> None:
        """Run batch processing on all repositories"""
        total = len(repositories)
        logger.info(f"Starting batch processing of {total} repositories")
        
        if self.parallel > 1:
            logger.info(f"Processing in parallel with {self.parallel} workers")
            with ThreadPoolExecutor(max_workers=self.parallel) as executor:
                futures = {
                    executor.submit(self.process_repository, repo): repo 
                    for repo in repositories
                }
                
                for i, future in enumerate(as_completed(futures), 1):
                    repo = futures[future]
                    try:
                        result = future.result()
                        self.results.append(result)
                        logger.info(f"[{i}/{total}] Completed: {repo.get('url')} - {result['status']}")
                    except Exception as e:
                        logger.error(f"[{i}/{total}] Failed: {repo.get('url')} - {e}")
                        self.results.append({
                            'repository': repo.get('url'),
                            'status': 'error',
                            'message': str(e)
                        })
        else:
            for i, repo in enumerate(repositories, 1):
                logger.info(f"[{i}/{total}] Processing: {repo.get('url')}")
                result = self.process_repository(repo)
                self.results.append(result)
    
    def print_summary(self) -> None:
        """Print a summary of all results"""
        print("\n" + "=" * 80)
        print("BATCH PROCESSING SUMMARY")
        print("=" * 80)
        
        # Count statuses
        status_counts = {}
        for result in self.results:
            status = result['status']
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # Print statistics
        print(f"\nTotal repositories processed: {len(self.results)}")
        for status, count in sorted(status_counts.items()):
            emoji = {
                'updated': '✅',
                'up-to-date': 'ℹ️',
                'failed': '❌',
                'error': '⚠️'
            }.get(status, '•')
            print(f"  {emoji} {status}: {count}")
        
        # Print detailed results
        print("\nDetailed Results:")
        print("-" * 80)
        
        for result in self.results:
            repo = result['repository']
            status = result['status']
            message = result['message']
            duration = format_duration(result.get('duration', 0))
            
            status_icon = {
                'updated': '✅',
                'up-to-date': 'ℹ️',
                'failed': '❌',
                'error': '⚠️'
            }.get(status, '•')
            
            print(f"\n{status_icon} {repo}")
            print(f"   Status: {status}")
            print(f"   Message: {message}")
            print(f"   Duration: {duration}")
            
            if result.get('pr_url'):
                print(f"   PR: {result['pr_url']}")
    
    def save_results(self, output_file: str) -> None:
        """Save results to a JSON file"""
        with open(output_file, 'w') as f:
            json.dump({
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'total_processed': len(self.results),
                'results': self.results
            }, f, indent=2)
        
        logger.info(f"Results saved to {output_file}")


@click.command()
@click.option('--config', '-c', help='JSON config file with repository list')
@click.option('--parallel', '-p', default=1, help='Number of parallel workers')
@click.option('--output', '-o', help='Save results to JSON file')
def main(config: str, parallel: int, output: str):
    """
    Batch process multiple repositories for Rails patch updates.
    
    Without --config, reads repository URLs from stdin (one per line).
    
    Example config file:
    {
        "repositories": [
            {"url": "https://github.com/owner/repo1"},
            {"url": "https://github.com/owner/repo2", "name": "custom-name"}
        ]
    }
    
    Example stdin usage:
    echo "https://github.com/owner/repo" | python batch_patch.py
    
    Or with a file:
    python batch_patch.py < repos.txt
    """
    try:
        processor = BatchPatchProcessor(config, parallel)
        repositories = processor.load_repositories()
        
        if not repositories:
            print("No repositories to process")
            sys.exit(1)
        
        processor.run(repositories)
        processor.print_summary()
        
        if output:
            processor.save_results(output)
        
        # Exit with error if any failed
        failed_count = sum(1 for r in processor.results if r['status'] in ['failed', 'error'])
        sys.exit(1 if failed_count > 0 else 0)
        
    except Exception as e:
        logger.error(f"Batch processing failed: {e}")
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
