"""Regression tests for the static-only release boundary; no AWS requests."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
class DeliveryTests(unittest.TestCase):
    def test_only_main_can_assume_oidc_role(self):
        workflow=(ROOT/'.github/workflows/check.yml').read_text()
        before,deploy=workflow.split('  deploy:',1)
        self.assertNotIn('id-token: write',before)
        for value in ("needs: [check, backend, browser, webkit]", "refs/heads/main",
                      "github.event_name != 'pull_request'", "PORTFOLIO_DEPLOY_ENABLED",
                      "id-token: write", "995122970269:role/ckcameron-portfolio-github-deploy"):
            self.assertIn(value,deploy)
    def test_scheduled_feed_is_main_only(self):
        workflow=(ROOT/'.github/workflows/check.yml').read_text()
        self.assertIn("cron: '17 */6 * * *'",workflow)
        step=workflow.split('name: Refresh validated public activity',1)[1].split('      - uses:',1)[0]
        self.assertIn("github.ref == 'refs/heads/main'",step)
        self.assertIn("github.event_name == 'schedule'",step)
        self.assertIn("python scripts/refresh_activity.py",step)
        self.assertIn("python -m unittest discover -s tests -v",step)
        self.assertLess(workflow.index('git diff --exit-code -- site/'),workflow.index('name: Refresh validated public activity'))
    def test_wrong_account_refused_without_write(self):
        with tempfile.TemporaryDirectory() as directory:
            aws=Path(directory)/'aws'
            aws.write_text('#!/bin/sh\nif [ "$1 $2" = "sts get-caller-identity" ]; then echo 000000000000; else exit 99; fi\n')
            aws.chmod(0o755)
            result=subprocess.run(['bash',str(ROOT/'infrastructure/ci-publish.sh')],
                                  env=dict(os.environ,PATH=directory+os.pathsep+os.environ['PATH']),
                                  capture_output=True)
            self.assertNotEqual(result.returncode,0)
    def test_protected_assets_and_source_gate(self):
        script=(ROOT/'infrastructure/ci-publish.sh').read_text()
        upload=script.split('aws s3 sync',1)[1].split('PORTFOLIO_ACCOUNT_ID=',1)[0]
        self.assertNotIn('--delete',upload)
        for item in ('assets/cats/*','assets/media/*','downloads/portfolio-zsh-corresponding-source*.tar','--no-follow-symlinks'):
            self.assertIn(item,upload)
        self.assertLess(script.index('verify_zsh_release.py'),script.index('aws s3 sync'))
        self.assertLess(script.index('verify-replica.sh'),script.index('create-invalidation'))
        self.assertIn('portfolio-zsh-corresponding-source-',script)
        self.assertIn('portfolio-zsh-corresponding-source*.tar',script)
if __name__=='__main__':unittest.main()
